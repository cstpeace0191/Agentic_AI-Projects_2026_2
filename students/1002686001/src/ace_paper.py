"""논문의 ACE를 최대한 그대로 옮긴 B와, 거기에 RRSI식 제한을 더한 C.

공식 코드를 가져다 쓰지는 않았다. 논문(arXiv 2510.04618v3) 3절, 4.2절, 부록 그림 9~14의 프롬프트를 보고
ADK 에이전트에 맞게 다시 썼다. 논문에 적혀 있지 않은 동작은 공식 저장소(ace-agent/ace)의 동작을 따랐다.

논문과 같게 한 것
  - 세 역할에 같은 LLM을 쓴다 (4.2절)
  - 한 문제마다 delta 하나 (batch size 1), 학습 최대 5번, Reflector 다시 분석 최대 5번 (4.2절)
  - Generator는 쓴 항목 번호를 답에 적는다 (그림 12의 bullet_ids)
  - Reflector는 풀이 과정 전체, 정답, 채점 결과, 쓰인 항목을 보고 helpful/harmful/neutral을 붙인다 (그림 10, 13)
  - 맞은 풀이도 Reflector가 본다 (3절 successes and errors)
  - Curator는 문제마다 새 항목(ADD)만 낸다 (그림 11, 14)
  - 항목은 번호와 helpful/harmful 횟수를 갖고, 합치는 것은 코드가 한다 (3절, 3.1절)
  - 뜻이 비슷한 항목은 임베딩으로 찾아 변경할 때마다 정리한다 (3.2절 proactive, 부록 A.6의 90%)
논문에 없어서 공식 코드의 동작을 따른 것
  - 틀리면 분석 -> 횟수 반영 -> 분석을 읽고 다시 풀기. 맞으면 멈춘다. Curator는 마지막 분석을 받는다
다르게 둔 것
  - 프롬프트는 한국어이고 이 과제에 맞췄다. 문제를 푸는 기본 지시문은 A와 같다
  - 플레이북이 비어 있을 때는 A와 똑같은 프롬프트로 푼다
  - 비슷한 항목을 합칠 때 LLM을 쓰지 않고, 도움이 더 된 쪽을 남기고 횟수를 더한다
"""
import json
import math
import re
import time

from google import genai
from google.genai import types

from academic_agent.agent import MODEL, STATS, throttle
from core import check_budget, is_retryable, solve

SIM_THRESHOLD = 0.90
EMBED_MODEL = "gemini-embedding-001"
TOKEN_BUDGET = 80000  # Curator 프롬프트에 적는 값 (공식 코드 기본값)
NOTE = ("(사용법) 먼저 플레이북을 읽고, 이 문제와 관련 있는 항목만 활용하세요. 나머지는 스스로 판단하세요. "
        "'정답: <값>' 바로 앞줄에 이 문제에 관련 있고 도움이 된 항목의 번호를 "
        "'사용한 항목: [번호], [번호]' 형식으로 적으세요. 없으면 '사용한 항목: 없음'이라고 쓰세요.")

REFLECT = """당신은 전문 분석가이자 교육자입니다. 모델의 풀이가 왜 틀렸는지(또는 무엇을 더 잘할 수 있었는지) 예측한 답과 정답의 차이를 분석해 진단하세요.

지시:
- 모델의 풀이 과정을 자세히 분석해 어디서 잘못됐는지 찾으세요.
- 환경의 피드백을 고려하고, 예측한 답과 정답을 비교해 차이를 이해하세요.
- 개념 오류, 계산 실수, 잘못 적용한 방법을 구체적으로 찾으세요.
- 앞으로 같은 실수를 피하는 데 도움이 되는, 실행할 수 있는 통찰을 주세요.
- 겉으로 드러난 오류가 아니라 근본 원인에 집중하세요.
- 모델이 무엇을 다르게 했어야 하는지 구체적인 단계로 쓰세요.
- 풀이에 쓰인 플레이북 항목을 받습니다. 정답을 내는 데 어땠는지 항목마다 'helpful', 'harmful', 'neutral' 중 하나를 붙이세요.

[질문]
{question}

[모델의 풀이 과정: 도구 호출과 도구가 돌려준 결과]
{trace}

[모델의 최종 답변]
{final}

[모델이 예측한 답]
{pred}

[정답]
{gold}

[환경의 피드백]
{feedback}

[풀이에 쓰인 플레이북 항목]
{used}

다음 필드를 가진 JSON 객체 하나만 답하세요:
{{"reasoning": "[자세한 분석과 계산]",
 "error_identification": "[풀이에서 구체적으로 무엇이 잘못됐는가]",
 "root_cause_analysis": "[왜 그런 오류가 생겼는가, 어떤 개념을 잘못 이해했는가]",
 "correct_approach": "[모델이 어떻게 했어야 하는가]",
 "key_insight": "[이 오류를 피하려면 어떤 전략, 공식, 원칙을 기억해야 하는가]",
 "bullet_tags": [{{"id": "cal-00001", "tag": "helpful"}}]}}"""

CURATE = """당신은 지식을 정리하는 Curator입니다. 이전 시도에 대한 분석(reflection)을 보고, 기존 플레이북에 새로 더할 통찰을 찾으세요.

상황:
- 당신이 만든 플레이북은 비슷한 질문에 답하는 데 쓰입니다.
- 분석은 정답을 보고 만들어졌지만, 플레이북을 쓸 때는 정답을 볼 수 없습니다. 그러니 정답에 맞는 예측을 하도록 돕는 내용을 쓰세요.

지시:
- 기존 플레이북과 분석을 검토하세요.
- 플레이북에 없는 새로운 통찰, 전략, 실수만 찾으세요.
- 중복을 피하세요. 비슷한 조언이 이미 있으면, 그것을 완벽하게 보완하는 새 내용만 더하세요.
- 플레이북 전체를 다시 쓰지 마세요. 더할 것만 내세요.
- 양보다 질에 집중하세요. 많은 것보다 잘 정리된 플레이북이 낫습니다.
- 더할 것이 없으면 operations를 빈 목록으로 두세요.
- 간결하고 구체적으로, 바로 실행할 수 있게 쓰세요.
{limit}
[학습 상황]
- 전체 토큰 예산: {budget}
- 진행: 전체 {total} 중 {step}

[현재 플레이북 통계]
{stats}

[최근 분석]
{reflection}

[현재 플레이북]
{playbook}

[질문]
{question}

할 수 있는 작업:
1. ADD: 새 번호로 새 항목을 만든다
   - section: {sections} 중 하나
   - content: 새 항목의 내용. 번호와 횟수는 시스템이 붙이므로 쓰지 않는다

JSON 객체 하나만 답하세요:
{{"reasoning": "[자세한 생각]",
 "operations": [{{"type": "ADD", "section": "formulas_and_calculations", "content": "[새 계산 방법]"}}]}}"""


# ---------------- 플레이북 ----------------

_client = None


def client():
    global _client
    if _client is None:
        _client = genai.Client()
    return _client


class Playbook:
    PREFIX = {"strategies_and_insights": "str", "formulas_and_calculations": "cal", "common_mistakes_to_avoid": "mis",
              "problem_solving_heuristics": "heu", "context_clues_and_indicators": "clu", "others": "oth"}

    def __init__(self, items=None, next_id=1):
        self.items = items or []  # {"id", "section", "content", "helpful", "harmful", "emb"}
        self.next_id = next_id

    def copy(self):
        return Playbook([dict(it) for it in self.items], self.next_id)

    def dump(self):
        return {"items": [{k: v for k, v in it.items() if k != "emb"} for it in self.items],
                "next_id": self.next_id}

    @classmethod
    def load(cls, d):
        return cls([dict(it) for it in d["items"]], d["next_id"])

    def key(self):
        return tuple((it["id"], it["content"]) for it in self.items)

    @staticmethod
    def line(it):
        return f"[{it['id']}] helpful={it['helpful']} harmful={it['harmful']} :: {it['content']}"

    def text(self):
        out = []
        for sec in self.PREFIX:
            its = [it for it in self.items if it["section"] == sec]
            if its:
                out += [f"## {sec}"] + [self.line(it) for it in its]
        return "\n".join(out) or "(비어 있음)"

    def lines(self):
        """solve()에 넣는 문자열 목록. 비어 있으면 A와 같은 프롬프트가 된다."""
        return [NOTE] + [self.line(it) for it in self.items] if self.items else []

    def find(self, id_):
        return next((it for it in self.items if it["id"] == id_), None)

    def cited(self, final):
        """답의 '사용한 항목' 줄에서 번호를 읽어, 실제로 있는 항목만 돌려준다."""
        m = re.findall(r"사용한 항목\s*[:：]\s*(.+)", final or "")
        ids = re.findall(r"[a-z]{3}-\d{5}", m[-1]) if m else []
        return [it for it in (self.find(i) for i in dict.fromkeys(ids)) if it]

    def tag(self, tags, allowed):
        """Reflector가 붙인 표시로 횟수를 올린다. 쓰인 항목(allowed)만 센다."""
        n = 0
        for t in tags if isinstance(tags, list) else []:
            it = self.find(t.get("id")) if isinstance(t, dict) else None
            if it and it["id"] in allowed and t.get("tag") in ("helpful", "harmful"):
                it[t["tag"]] += 1
                n += 1
        return n

    def stats(self):
        by = {}
        for it in self.items:
            s = by.setdefault(it["section"], {"count": 0, "helpful": 0, "harmful": 0})
            s["count"] += 1
            s["helpful"] += it["helpful"]
            s["harmful"] += it["harmful"]
        return json.dumps({
            "total_bullets": len(self.items),
            "high_performing": sum(it["helpful"] > 5 and it["harmful"] < 2 for it in self.items),
            "problematic": sum(it["harmful"] >= it["helpful"] and it["harmful"] > 0 for it in self.items),
            "unused": sum(it["helpful"] + it["harmful"] == 0 for it in self.items),
            "by_section": by}, ensure_ascii=False)

    def apply(self, ops, limit=None):
        """delta를 코드로 합친다 (ADD만). 실제로 더한 항목을 돌려준다."""
        done = []
        for op in ops if isinstance(ops, list) else []:
            if limit is not None and len(done) >= limit:
                break
            if not isinstance(op, dict) or str(op.get("type", "")).upper() != "ADD":
                continue
            content = str(op.get("content") or "").strip()
            if not content:
                continue
            sec = op.get("section") if op.get("section") in self.PREFIX else "others"
            it = {"id": f"{self.PREFIX[sec]}-{self.next_id:05d}", "section": sec, "content": content,
                  "helpful": 0, "harmful": 0}
            self.next_id += 1
            self.items.append(it)
            done.append({"id": it["id"], "content": content})
        return done

    def refine(self):
        """grow-and-refine: 뜻이 비슷한 항목을 하나로 합친다. 합친 짝을 돌려준다."""
        merged = []
        _embed(self.items)
        i = 0
        while i < len(self.items):
            j = i + 1
            while j < len(self.items):
                a, b = self.items[i], self.items[j]
                sim = _similar(a, b)
                if sim >= SIM_THRESHOLD:
                    keep, drop = (a, b) if a["helpful"] - a["harmful"] >= b["helpful"] - b["harmful"] else (b, a)
                    keep["helpful"] += drop["helpful"]
                    keep["harmful"] += drop["harmful"]
                    merged.append({"keep": keep["id"], "drop": drop["id"], "sim": round(sim, 3),
                                   "dropped_text": drop["content"]})
                    self.items[i] = keep
                    self.items.pop(j)
                else:
                    j += 1
            i += 1
        return merged

    def cap(self, n):
        """n개를 넘으면 (도움 - 해로움)이 가장 낮은 항목부터, 같으면 오래된 것부터 뺀다 (C에서만 쓴다)."""
        out = []
        while len(self.items) > n:
            k = min(range(len(self.items)), key=lambda i: (self.items[i]["helpful"] - self.items[i]["harmful"], i))
            out.append(self.items.pop(k)["id"])
        return out


EMBED_FAIL = []  # 임베딩이 안 된 기록 (비어 있어야 정상)


def _embed(items):
    for it in items:
        if it.get("emb"):
            continue
        for attempt in range(3):
            try:
                r = client().models.embed_content(model=EMBED_MODEL, contents=it["content"])
                it["emb"] = list(r.embeddings[0].values)
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 2:
                    EMBED_FAIL.append(f"{it['id']}: {str(e)[:150]}")
                    print("    임베딩 실패:", str(e)[:100], flush=True)
                else:
                    time.sleep(20)


def _similar(a, b):
    if not (a.get("emb") and b.get("emb")):
        return 1.0 if re.sub(r"\s", "", a["content"]) == re.sub(r"\s", "", b["content"]) else 0.0
    dot = sum(x * y for x, y in zip(a["emb"], b["emb"]))
    na, nb = (math.sqrt(sum(x * x for x in v["emb"])) for v in (a, b))
    return dot / (na * nb) if na and nb else 0.0


# ---------------- 역할 ----------------

PARSE_FAIL = []  # 세 번 다시 물어도 JSON을 못 읽은 기록


def llm_json(prompt):
    """JSON으로 답하게 한다. 답 뒤에 다른 글이 붙어 있으면 첫 JSON만 읽고, 못 읽으면 최대 3번 다시 묻는다."""
    calls = 0
    for attempt in range(8):
        check_budget()
        throttle()
        try:
            r = client().models.generate_content(
                model=MODEL, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2))
        except Exception as e:  # noqa: BLE001
            if not is_retryable(e) or attempt == 7:
                print("    LLM 오류:", str(e)[:150], flush=True)
                PARSE_FAIL.append("LLM 오류: " + str(e)[:150])
                return {}
            time.sleep(20 * (attempt + 1))
            continue
        if r.usage_metadata and r.usage_metadata.total_token_count:
            STATS["tokens"] = STATS.get("tokens", 0) + r.usage_metadata.total_token_count
        txt = (r.text or "").strip()
        txt = re.sub(r"^```(?:json)?\s*", "", txt)
        try:
            return json.JSONDecoder(strict=False).raw_decode(txt)[0]
        except ValueError as e:
            calls += 1
            if calls >= 3:
                print("    JSON을 읽지 못함:", str(e)[:100], flush=True)
                PARSE_FAIL.append(str(e)[:100] + " | " + txt[:200])
                return {}
    return {}


def _trace(r: dict, limit: int = 15000) -> str:
    lines = []
    outs = r.get("outputs", [])
    for i, c in enumerate(r["calls"]):
        resp = outs[i]["response"] if i < len(outs) else "(결과 없음)"
        txt = json.dumps(resp, ensure_ascii=False)
        lines.append(f"[{i + 1}] {c['tool']}({json.dumps(c['args'], ensure_ascii=False)})\n  → {txt[:limit]}")
    return "\n".join(lines) or "(도구 호출 없음)"


def _as_dict(x):
    if isinstance(x, list) and x:  # [{...}]처럼 한 번 더 감싸서 낼 때
        x = x[0]
    return x if isinstance(x, dict) else {}


def reflect(q, r, used):
    return _as_dict(llm_json(REFLECT.format(
        question=q["question"], trace=_trace(r), final=r["final"][-3000:], pred=r["pred"] or "(답 없음)", gold=r["gold"],
        feedback="예측한 답이 정답과 같다" if r["correct"] else "예측한 답이 정답과 다르다",
        used="\n".join(Playbook.line(it) for it in used) or "(쓰인 항목 없음)")))


def reflect_sample(q, r, pb, max_rounds=5):
    """맞았으면 한 번 분석한다. 틀렸으면 분석 -> 다시 풀기를 최대 max_rounds번, 맞을 때까지 한다.

    돌려주는 것: 마지막 분석, 다시 푼 결과 목록, 반영한 표시 수
    """
    last, retried, tagged = {}, [], 0
    cur = r
    for _ in range(max_rounds):
        used = pb.cited(cur["final"])
        ref = reflect(q, cur, used)
        if ref:
            last = ref
            tagged += pb.tag(ref.get("bullet_tags"), {it["id"] for it in used})
        if cur["correct"]:
            break
        note = json.dumps({k: v for k, v in ref.items() if k != "bullet_tags"}, ensure_ascii=False)
        cur = solve(q, pb.lines() + [f"(이 문제를 풀다가 틀린 이전 풀이에 대한 분석) {note}"])
        retried.append(cur["correct"])
        if cur["correct"]:
            break
    return last, retried, tagged


def curate(pb, question, reflection, step, total, limit=None):
    """reflection: 분석 하나(dict) 또는 여러 개(list)"""
    lim = f"- 이번에는 항목을 최대 {limit}개까지만 더할 수 있습니다. 가장 많은 실수를 막을 것부터 고르세요.\n" if limit else ""
    out = llm_json(CURATE.format(
        limit=lim, budget=f"{TOKEN_BUDGET} tokens", step=step, total=total, stats=pb.stats(),
        reflection=json.dumps(reflection, ensure_ascii=False, indent=1)[:40000], playbook=pb.text(),
        question=question, sections=", ".join(Playbook.PREFIX)))
    # 보통은 {"operations": [...]}. 가끔 [{"operations": [...]}]나 변경 목록만 낼 때가 있다
    if isinstance(out, list) and not (out and isinstance(out[0], dict) and "operations" in out[0]):
        return out
    return _as_dict(out).get("operations", [])


def _over(stop_tokens):
    return bool(stop_tokens) and STATS.get("tokens", 0) >= stop_tokens


# ---------------- B: 논문의 ACE ----------------

def build_b(train, log, epochs=5, max_rounds=5, resume=None, checkpoint=None, stop_tokens=0):
    """한 문제씩: 풀기 -> Reflector(다시 풀기 포함) -> 횟수 -> Curator -> 코드로 합치기 -> 비슷한 항목 정리."""
    pb = Playbook.load(resume["pb"]) if resume else Playbook()
    N = len(train)
    for n in range(resume["step"] if resume else 0, epochs * N):
        if _over(stop_tokens):
            log.append({"step": n, "decision": "토큰 한도로 학습을 일찍 끝냄"})
            break
        q = train[n % N]
        r = solve(q, pb.lines())
        ref, retried, tagged = reflect_sample(q, r, pb, max_rounds)
        applied = pb.apply(curate(pb, q["question"], ref, n % N + 1, N)) if ref else []
        merged = pb.refine() if applied else []
        log.append({"step": n + 1, "epoch": n // N + 1, "qid": q["id"], "type": q["type"], "correct": r["correct"],
                    "retried": retried, "tagged": tagged, "insight": ref.get("key_insight", ""),
                    "applied": applied, "merged": merged, "size": len(pb.items)})
        print(f"  [B 학습 {n + 1}/{epochs * N}] {q['id']} {q['type']:<11} {'O' if r['correct'] else 'X'}  "
              f"다시 풀기 {''.join('O' if x else 'X' for x in retried) or '-'}  추가 {len(applied)}  합침 {len(merged)}  "
              f"표시 {tagged}  플레이북 {len(pb.items)}개  토큰 {STATS.get('tokens', 0):,}", flush=True)
        if checkpoint:
            checkpoint({"step": n + 1, "pb": pb.dump(), "epoch_end": (n + 1) // N if (n + 1) % N == 0 else 0})
    return pb


# ---------------- C: B + RRSI식 제한 ----------------

def build_c(train, log, epochs=5, max_rounds=5, batch=10, budgets=(3, 2, 1), max_size=8, resume=None, checkpoint=None,
            stop_tokens=0):
    """B와 같은 Generator, Reflector, Curator를 쓰고 제한 세 가지를 더한다.

    10문제씩 모아 한 번에 더할 수 있는 수를 3 -> 2 -> 1개로 줄이고, 지금까지 본 학습 문제의 정답률이 떨어지면 버리고,
    최대 8개로 제한한다. 한 epoch 동안 받아들인 변경이 없으면 일찍 끝낸다.
    """
    pb = Playbook.load(resume["pb"]) if resume else Playbook()
    cache = {}

    def score(qs, book, label):
        res = []
        for i, q in enumerate(qs, 1):
            k = (book.key(), q["id"])
            if k not in cache:
                cache[k] = solve(q, book.lines())
                print(f"  [{label} {i}/{len(qs)}] {q['id']} {q['type']:<11} "
                      f"{'O' if cache[k]['correct'] else 'X'}  플레이북 {len(book.items)}개", flush=True)
            res.append(cache[k])
        return res

    acc = lambda rs: sum(r["correct"] for r in rs) / len(rs)
    batches = [train[t:t + batch] for t in range(0, len(train), batch)]
    M = len(batches)
    for n in range(resume["step"] if resume else 0, epochs * M):
        if n >= M and not any(e.get("accepted") for e in log[-M:]):
            log.append({"step": n, "decision": "한 바퀴 동안 받아들인 변경이 없어 끝냄"})
            break
        if _over(stop_tokens):
            log.append({"step": n, "decision": "토큰 한도로 학습을 일찍 끝냄"})
            break
        qs = batches[n % M]
        seen = train[:min(len(train), (n + 1) * batch)]
        k = budgets[min(n, len(budgets) - 1)]
        base_list = score(seen, pb, f"C 단계{n + 1} 현재")
        base, by_id = acc(base_list), {r["id"]: r for r in base_list}
        reflections = []
        for q in qs:
            ref, retried, _ = reflect_sample(q, by_id[q["id"]], pb, max_rounds)
            if ref:
                reflections.append({"question": q["question"], "first_try_correct": by_id[q["id"]]["correct"],
                                    **{x: v for x, v in ref.items() if x != "bullet_tags"}})
        cand = pb.copy()
        ops = curate(cand, "\n".join(q["question"] for q in qs), reflections, n % M + 1, M, limit=k) if reflections else []
        applied = cand.apply(ops, limit=k)
        merged = cand.refine() if applied else []
        dropped = cand.cap(max_size)
        entry = {"step": n + 1, "epoch": n // M + 1, "val_size": len(seen), "budget": k, "base": base,
                 "insights": [x.get("key_insight", "") for x in reflections],
                 "applied": applied, "merged": merged, "dropped": dropped}
        if cand.key() == pb.key():
            entry["decision"] = "바뀐 것 없음"
        else:
            new = acc(score(seen, cand, f"C 단계{n + 1} 후보"))
            entry.update(new=new, accepted=new >= base - 1e-9)
            if entry["accepted"]:
                pb = cand
        log.append(entry)
        print(f"  C 단계{n + 1}/{epochs * M}: 검증 {len(seen)}문제  현재 {base:.2f} -> 후보 {entry.get('new', base):.2f}  "
              f"예산 {k}  {'채택' if entry.get('accepted') else entry.get('decision', '기각')}  "
              f"플레이북 {len(pb.items)}개  토큰 {STATS.get('tokens', 0):,}", flush=True)
        if checkpoint:
            checkpoint({"step": n + 1, "pb": pb.dump(), "epoch_end": (n + 1) // M if (n + 1) % M == 0 else 0})
    return pb
