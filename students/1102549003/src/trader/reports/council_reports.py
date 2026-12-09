"""Company report jobs with durable status and an independent, read-only workflow."""
from __future__ import annotations

import asyncio
import inspect
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from trader.agents.council import write_report
from .council_pdf import render_pdf
from .council_research import english_report_notice, gather_sources


def _utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _error(exc):
    if isinstance(exc, RuntimeError) and str(exc).startswith(("OpenAI 호출에 실패했습니다 (","OpenAI API 크레딧 또는 결제 한도")):
        return str(exc)
    if isinstance(exc, ValueError) and str(exc).startswith(('TICKLAB_KOREAN_FONT', '자료 목록', '리포트 자료', '정보분석가', '기업 리포트', '에이전트 스킬')):
        return str(exc)
    status = getattr(exc, 'status_code', None)
    if status in (401,403,404):
        return 'OpenAI API 키와 모델 접근 권한을 확인해 주세요.'
    if status == 429:
        return 'OpenAI 사용량 한도에 도달했습니다.'
    return '리포트 작성에 실패했습니다. API 연결, 모델 응답 또는 PDF 글꼴을 확인해 주세요.'


class ReportService:
    def __init__(self, db_path, output_dir, *, role_callback=None, data_source="toss"):
        if data_source not in ("toss", "sample"):
            raise ValueError("지원하지 않는 리포트 자료 소스입니다.")
        self.data_source = data_source
        self.role_callback = role_callback
        self.directory = Path(output_dir)
        self.directory.mkdir(parents=True,exist_ok=True)
        self.db = sqlite3.connect(db_path)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA busy_timeout=5000')
        self.db.execute('''CREATE TABLE IF NOT EXISTS company_report_jobs (
            id TEXT PRIMARY KEY, market TEXT, symbol TEXT, name TEXT, source TEXT,
            status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            error TEXT, warnings TEXT NOT NULL DEFAULT '[]', result TEXT,
            language TEXT NOT NULL DEFAULT 'ko', data_source TEXT NOT NULL DEFAULT 'toss')''')
        columns = {row["name"] for row in self.db.execute("PRAGMA table_info(company_report_jobs)")}
        if "language" not in columns:
            self.db.execute("ALTER TABLE company_report_jobs ADD COLUMN language TEXT NOT NULL DEFAULT 'ko'")
        if "data_source" not in columns:
            self.db.execute("ALTER TABLE company_report_jobs ADD COLUMN data_source TEXT NOT NULL DEFAULT 'toss'")
        self.db.execute("""UPDATE company_report_jobs SET status='failed',updated_at=?,error=?
            WHERE status IN ('running','queued') AND data_source=?""",
            (_utc(),'서버가 재시작되어 이전 작업이 종료되었습니다.', self.data_source))
        self.db.commit()
        self.tasks = {}
        self.throttle = asyncio.Semaphore(2)

    @staticmethod
    def _decode(row):
        if row is None:
            return None
        job = dict(row)
        job['warnings'] = json.loads(job['warnings'])
        if 'result' in job:
            job['result'] = json.loads(job['result']) if job['result'] else None
        return job

    def get(self, job_id):
        return self._decode(self.db.execute('SELECT * FROM company_report_jobs WHERE id=? AND data_source=?',
                                            (job_id, self.data_source)).fetchone())

    def list(self, limit=20):
        cols = 'id,market,symbol,name,source,status,created_at,updated_at,error,warnings,language,data_source'
        return [self._decode(row) for row in self.db.execute(
            f"SELECT {cols} FROM company_report_jobs WHERE source='toss' AND data_source=? ORDER BY created_at DESC,rowid DESC LIMIT ?",
            (self.data_source, min(100,max(1,limit))))]

    def pdf_path(self, job_id):
        record = self.db.execute("SELECT id FROM company_report_jobs WHERE id=? AND status='completed' AND data_source=?",
                                 (job_id,self.data_source)).fetchone()
        if not record:
            return None
        path = self.directory / f'{record["id"]}.pdf'
        return path if path.is_file() else None

    def start(self, market, symbol, name, source, snapshot=None, *, language="ko"):
        if source != "toss" or market not in ('KR','US'):
            raise ValueError('지원하는 시장과 시세를 선택해 주세요.')
        pattern = r'[A-Z0-9]{6}' if market=='KR' else r'[A-Z][A-Z0-9.\-]{0,14}'
        if not re.fullmatch(pattern,symbol):
            raise ValueError('시장과 종목 코드를 확인해 주세요.')
        if language not in ("ko", "en"):
            raise ValueError("Unsupported report language")
        existing = self.db.execute("""SELECT id FROM company_report_jobs WHERE market=? AND symbol=?
            AND source=? AND language=? AND data_source=? AND status IN ('queued','running')""",
            (market,symbol,source,language,self.data_source)).fetchone()
        if existing:
            return self.get(existing['id'])
        if not os.getenv('OPENAI_API_KEY', '').strip():
            raise ValueError('OpenAI API 키를 먼저 설정해 주세요.')
        job_id, now = uuid4().hex, _utc()
        self.db.execute("""INSERT INTO company_report_jobs(id,market,symbol,name,source,status,created_at,updated_at,language,data_source)
            VALUES(?,?,?,?,?,'queued',?,?,?,?)""",(job_id,market,symbol,str(name or symbol)[:140],source,now,now,language,self.data_source))
        self.db.commit()
        task = asyncio.create_task(self._run(job_id,snapshot))
        self.tasks[job_id] = task
        task.add_done_callback(lambda _: self.tasks.pop(job_id,None))
        return self.get(job_id)

    async def _run(self, job_id, snapshot):
        warnings = []
        try:
            async with self.throttle:
                job = self.get(job_id)
                self.db.execute("UPDATE company_report_jobs SET status='running',updated_at=? WHERE id=?",(_utc(),job_id))
                self.db.commit()
                try:
                    value = snapshot() if callable(snapshot) else snapshot
                    if inspect.isawaitable(value):
                        value = await value
                    snapshot = value if isinstance(value, dict) else {}
                except Exception:
                    snapshot = {}
                if not snapshot.get('close'):
                    warnings.append('가격 기준값을 확보하지 못해 시세 분석 범위가 제한됩니다.')
                evidence, notices = await gather_sources(job['market'],job['symbol'],job['name'],
                    data_source=job['data_source'], as_of=snapshot.get('session_date'))
                warnings.extend(notices)
                if job['language'] == 'en':
                    warnings = [english_report_notice(notice) for notice in warnings]
                for i,item in enumerate(evidence,1):
                    item['id'] = f'S{i}'
                fields = ('time','session_date','price','close','rsi','rvol','change_pct','support','resistance',
                          'bid','ask','bid_size','ask_size','volume','currency','status')
                metrics = {key:snapshot[key] for key in fields if key in snapshot}
                metrics['data_source'] = job['data_source']
                context = dict(market=job['market'],name=job['name'],symbol=job['symbol'],snapshot=metrics,
                               data_source=job['data_source'],warnings=warnings)
                callback = self.role_callback(job['market'],job['symbol']) if self.role_callback else None
                result = await write_report(context,evidence,mode='debate',on_role=callback,language=job['language'])
                result['data_source'] = job['data_source']
                result['sources'] = evidence
                result['snapshot'] = metrics
                path = self.directory / f'{job_id}.pdf'
                temporary = path.with_suffix('.partial')
                await asyncio.to_thread(render_pdf,temporary,job,result,evidence,warnings,snapshot)
                temporary.replace(path)
                self.db.execute("""UPDATE company_report_jobs SET status='completed',updated_at=?,result=?,warnings=?
                    WHERE id=?""",(_utc(),json.dumps(result,ensure_ascii=False),json.dumps(warnings,ensure_ascii=False),job_id))
                self.db.commit()
        except (Exception,asyncio.CancelledError) as exc:
            error = '서버 종료로 작업이 중단되었습니다.' if isinstance(exc,asyncio.CancelledError) else _error(exc)
            self.db.execute("UPDATE company_report_jobs SET status='failed',updated_at=?,error=?,warnings=? WHERE id=?",
                           (_utc(),error,json.dumps(warnings,ensure_ascii=False),job_id))
            self.db.commit()

    async def wait(self, job_id):
        task = self.tasks.get(job_id)
        if task:
            await asyncio.shield(task)

    async def close(self):
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        self.db.close()
