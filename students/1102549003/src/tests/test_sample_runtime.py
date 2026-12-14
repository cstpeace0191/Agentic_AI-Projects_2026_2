import asyncio
import json
import os
import time
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

import httpx

from main import app, sample_app
from trader.marketdata.sample_feed import SampleFeed


class SampleRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.root = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {
            "TICKLAB_DATA_DIR": self.root, "TOSS_CLIENT_ID": "", "TOSS_CLIENT_SECRET": "", "OPENAI_API_KEY": "",
        }))
        # Sunday in New York, outside regular sessions in both markets.
        stamp = datetime.fromisoformat("2026-12-06T12:22:10-05:00").timestamp()
        start = time.monotonic()
        clock = lambda: stamp + (time.monotonic() - start)
        self.enterContext(patch("time.time", new=clock))
        self.enterContext(patch("main.SampleFeed", new=lambda: SampleFeed(clock=clock)))
        await self.enterAsyncContext(app.router.lifespan_context(app))
        sample_app.state.council.intraday.clock = clock
        self.client = await self.enterAsyncContext(httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://localhost"))

    async def test_same_dashboard_with_separate_sample_prices_and_manual_accounts(self):
        shell = await self.client.get("/home")
        self.assertIn('data-default-feed="sample"',shell.text)
        live = (await self.client.get("/api/state")).json()
        sample = (await self.client.get("/sample/api/state")).json()
        self.assertEqual((live["data_source"], sample["data_source"]), ("toss","sample"))
        self.assertTrue(sample["config"]["market_data"])
        self.assertFalse(live["config"]["market_data"])
        for market in ("KR","US"):
            home = (await self.client.get("/sample/api/home",params={"market":market})).json()
            self.assertTrue(home["ranking"])
            self.assertTrue(all(i["source"] == "시연용 데이터" for i in home["indicators"]))
        for symbol in ("NVDA","AAPL"):
            details = (await self.client.get("/sample/api/us/stocks/"+symbol,params={"interval":"5m"})).json()
            self.assertTrue(details["bars"])
            self.assertTrue(details["ask"] > details["bid"] > 0)
        us_buy = {"symbol":"NVDA","side":"BUY","quantity":1,"request_id":"lecture"}
        post = await self.client.post("/sample/api/council/manual/us/orders",json=us_buy)
        self.assertEqual(post.status_code,200, post.text)
        self.assertEqual(post.json()["order"]["quantity"],1)
        sample_desk = (await self.client.get("/sample/api/council/state")).json()
        live_desk = (await self.client.get("/api/council/state")).json()
        self.assertEqual(len(sample_desk["manual_us_account"]["holdings"]),1)
        self.assertEqual(live_desk["manual_us_account"]["holdings"],[])
        self.assertEqual(sample_desk["accounts"]["US"]["holdings"],[])
        self.assertEqual(sample_desk["intraday_accounts"]["US"]["holdings"],[])
        self.assertEqual((await self.client.post("/sample/api/council/manual/us/orders",json=us_buy,
                         headers={"Origin":"https://other.example"})).status_code,403)

    async def test_target_orders_use_sample_quotes_with_no_model_key(self):
        path = "/sample/api/council"
        saved = await self.client.post(path+"/instruments",json={"market":"KR","symbol":"005930","enabled":True,
                                                                "buy_below":1_000_000,"quantity":1})
        self.assertEqual(saved.status_code,200,saved.text)
        started = await self.client.post(path+"/delegation",json={"mode":"selected"})
        self.assertEqual(started.status_code,200,started.text)
        async with asyncio.timeout(10):
            while not (state:=(await self.client.get(path+"/state")).json())["accounts"]["KR"]["holdings"]:
                await asyncio.sleep(.2)
        self.assertEqual(state["accounts"]["KR"]["holdings"][0]["qty"],1)
        self.assertEqual(state["intraday_accounts"]["KR"]["holdings"],[])
        self.assertEqual((await self.client.get("/api/council/state")).json()["delegation"],"off")
        self.assertEqual((await self.client.post(path+"/reports",json={"market":"US","query":"NVDA"})).status_code,409)
        self.assertTrue((Path(self.root)/"sample"/"paper.sqlite3").is_file())

    async def test_full_delegation_discovers_candidates_from_the_sample_market(self):
        self.enterContext(patch.dict(os.environ,OPENAI_API_KEY="local-test"))
        decision = self.enterContext(patch("trader.agents.council.decide",new_callable=AsyncMock))
        decision.return_value = {"action":"WAIT", "legs":[], "valid_sessions":1}
        path = "/sample/api/council"
        started = await self.client.post(path+"/delegation",json={"mode":"full"})
        self.assertEqual(started.status_code,200,started.text)
        async with asyncio.timeout(10):
            while {c.args[0]["market"] for c in decision.await_args_list} != {"KR","US"}:
                await asyncio.sleep(.05)
        self.assertTrue(all(c.args[0]["data_source"]=="sample" and c.args[0]["fresh"]
                            for c in decision.await_args_list))
        self.assertEqual((await self.client.get("/api/council/state")).json()["delegation"],"off")

    async def test_debate_minute_trading_and_pdf_use_the_normal_workflows(self):
        from openai import AsyncOpenAI

        calls, prompts = [], []
        def respond(request):
            payload = json.loads(request.content)
            props = payload["text"]["format"]["schema"]["properties"]
            calls.append(set(props))
            prompts.append(payload["instructions"])
            if "valid_sessions" in props:
                out = dict(action="BUY",reason="시연 관측값",counterargument="호가 변동",condition="손절",
                           valid_sessions=1,legs=[dict(kind="entry",trigger="now",price=None,percent=100),
                                                   dict(kind="stop",trigger="lte",price=1,percent=100)])
            elif "percent" in props:
                out = dict(action="BUY",percent=70,reason="세션 예산 확인")
            elif "invalidation" in props:
                out = dict(stance="검토",reason="호가 확인",invalidation="가격 변동")
            elif "revision" in props:
                out = dict(revision="유지",reason="반론 확인",stance="검토")
            elif "sections" in props:
                out = dict(title="시연 기업 리포트",summary="기준 시세",
                           sections=[dict(kind="company",heading="기업 자료",text="첨부된 표본 참조",source_ids=["S1"])])
            else:
                out = dict(view="중립",reason="시연용 자료")
                if "source_ids" in props:
                    out["source_ids"] = ["S1"]
            return httpx.Response(200,json={"id":"resp_fixture","created_at":1234567890,"object":"response",
                "model":payload["model"],"status":"completed","output":[{"id":"message","type":"message",
                "role":"assistant","status":"completed","content":[{"type":"output_text","text":json.dumps(out),"annotations":[]}]}],
                "usage":{"input_tokens":8,"output_tokens":6,"total_tokens":14}})

        self.enterContext(patch.dict(os.environ, OPENAI_API_KEY="local-test", TICKLAB_KOREAN_FONT=""))
        self.enterContext(patch("trader.reports.council_pdf._SYSTEM_FONT_PATHS", ()))
        # ReportLab caches registrations by name across tests in the same process.
        self.enterContext(patch("trader.reports.council_pdf._FONT_NAME", "TicklabBundledFontTest"))
        self.enterContext(patch("trader.agents.llm.openai_client",new=lambda: AsyncOpenAI(api_key="local-test",
                               http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))))
        live_research = [self.enterContext(patch(f"trader.reports.council_research.{name}",new_callable=AsyncMock))
                         for name in ("research_news", "sec_financials", "dart_financials")]
        path = "/sample/api/council"
        req = await self.client.post(path+"/instruments", json={"market":"US","symbol":"INTC","enabled":True})
        self.assertEqual(req.status_code,200,req.text)
        req = await self.client.post(path+"/delegation", json={"mode":"selected"})
        self.assertEqual(req.status_code,200,req.text)
        req = await self.client.post(path+"/intraday",json={"market":"US","symbol":"NVDA","duration_minutes":10,
                                                           "budget":1000,"request_id":"minute-demo"})
        self.assertEqual(req.status_code,200,req.text)
        req = await self.client.post(path+"/reports",json={"market":"US","query":"AAPL"})
        self.assertEqual(req.status_code,202,req.text)
        job = req.json()["id"]
        await asyncio.wait_for(sample_app.state.reports.wait(job),timeout=20)
        pdf = await self.client.get(path+"/reports/"+job+"/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"),(await self.client.get(path+"/reports/"+job)).json())
        self.assertTrue(b"+NanumGothic" in pdf.content, "Expected the bundled Korean font in the downloaded report")
        self.assertTrue(b"/FontFile2" in pdf.content, "Expected an embedded TrueType font in the downloaded report")
        async with asyncio.timeout(20):
            while True:
                state = (await self.client.get(path+"/state")).json()
                if state["accounts"]["US"]["holdings"] and state["intraday_accounts"]["US"]["holdings"]:
                    break
                await asyncio.sleep(.2)
        self.assertEqual(state["accounts"]["US"]["holdings"][0]["symbol"],"INTC")
        self.assertEqual(state["intraday_accounts"]["US"]["holdings"][0]["symbol"],"NVDA")
        self.assertTrue(any("percent" in props for props in calls))
        self.assertEqual(sum("revision" in p for p in calls),2)
        self.assertGreaterEqual(len(calls),12)  # 7 debate + 1 minute + 4 report
        skills = {
            "technical":"read-price-structure", "flow":"assess-order-flow", "information":"review-company-evidence",
            "buyer":"argue-entry", "seller":"challenge-exposure", "strategist":"chair-investment-debate",
            "intraday":"manage-intraday-position",
        }
        root = Path(__file__).resolve().parents[1] / "skills"
        bodies = {name:(root/name/"SKILL.md").read_text(encoding="utf-8").split("---",2)[2].strip()
                  for name in skills.values()}
        for role, name in skills.items():
            agent_name = "intraday_strategist" if role == "intraday" else role
            turns = [p for p in prompts if f'Your internal name is "{agent_name}".' in p]
            with self.subTest(role=role):
                self.assertTrue(turns, f"No model request for {role}")
                for prompt in turns:
                    self.assertEqual([s for s, body in bodies.items() if body in prompt], [name])
        self.assertEqual({a["role"]:a.get("skill") for a in state["agents"]}, skills)
        self.assertEqual((await self.client.get("/api/council/reports/"+job+"/pdf")).status_code,404)
        for fetch in live_research:
            fetch.assert_not_awaited()
