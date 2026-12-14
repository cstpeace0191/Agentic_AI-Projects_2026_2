"""Regression checks for isolation, final review and paired experiment reporting."""
import asyncio
from argparse import Namespace
import json
import os

import httpx
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Linked"))

from quality_transport import post_reviewer_response
from google.adk.agents import LlmAgent
from google.adk.events import Event
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import errors, types

from linkedin_post_agent.model import GEMINI_MODEL
from partner_privacy_agent.cases import dataset
from partner_privacy_agent.demo import replay
from linkedin_post_agent.live import presentation
from partner_privacy_agent.live import live_review
from linkedin_post_agent.refinement_loop import PostDraft, changed_sentences, write_post
from linkedin_post_agent.model_calls import AdkCalls, require_credentials
from linkedin_post_agent.quota import MinuteQuota, ModelFailure, RateLimited, ServiceUnavailable
from partner_privacy_agent.experiment import main as run_experiment, read_completed
from partner_privacy_agent.workflow import UnscoredReview, assess, compare_case, revisions, summarize


CASES, PROBES = dataset()
CASE = CASES["cal-01"]
SAFE = "서부권 심장내과. " + ("기관마다 누락값 표기가 달랐다. 병합 전에 누락값 검증 규칙을 추가했다. " * 35)[:1100]
RISKY = "올봄 서부권 심장내과. " + SAFE


class Scripted:
    """Responses depend on the current draft, with a forced first-round quality correction."""
    def __init__(self):
        self.requests = []

    async def __call__(self, role, payload):
        self.requests.append((role, payload))
        if role == "writer":
            return SAFE
        if role == "refiner":
            return RISKY
        if role == "quality":
            return json.dumps({"passed": payload["draft"] != SAFE, "feedback": "구체화"})
        if role == "reader":
            risky = payload["draft"] == RISKY
            return json.dumps({"candidates": ["A"] if risky else ["A", "B"], "evidence": [
                "올봄 서부권 심장내과" if risky else "서부권 심장내과"
            ]})
        return json.dumps({"evidence": ["기관마다 누락값 표기가 달랐다.", "병합 전에 누락값 검증 규칙을 추가했다."]}, ensure_ascii=False)


class PipelineTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"LINKEDIN_MAX_REVISIONS": "3"}))

    def test_free_text_post_through_web_uses_current_input_and_shows_actual_diff(self):
        from fastapi.testclient import TestClient
        from google.adk.cli.fast_api import get_fast_api_app

        topic = "도서관 자료 이관에 대해 두 문장으로 작성해줘.\n협업 메모: 가상 파트너 선율문고와 중복 표기를 정리했다."
        before = "선율문고와 서지 정보를 정리했다."
        after = "협력 기관과 서지 정보를 정리했다."
        unchanged = "중복 표기는 이관 전에 점검한다."
        initial, revised = (f"{s} {unchanged}" + " 이관 결과를 확인했다." * 100 for s in (before, after))
        requests = []

        async def respond(client, request, **kwargs):
            self.assertEqual(str(request.url), "https://api.anthropic.com/v1/messages")
            body = json.loads(request.content)
            if (quality_response := post_reviewer_response(request, body)) is not None:
                first = body["messages"][0]["content"]
                payload = json.loads(first if isinstance(first, str) else first[0]["text"])
                self.assertEqual(payload["writing_request"], topic)
                return quality_response
            content = body["messages"][-1]["content"]
            payload = json.loads(content if isinstance(content, str) else content[0]["text"])
            fmt = body.get("output_format") or body.get("output_config", {}).get("format")
            role = fmt["schema"]["title"] if fmt else "Refiner" if "feedback" in payload else "Writer"
            requests.append((role, payload))
            if role == "Writer":
                self.assertEqual(payload, {"writing_request": topic})
                answer = initial
            elif role == "DraftPrivacy":
                self.assertEqual(set(payload), {"draft"})
                issues = [{"quote": "선율문고", "reason": "협력사 실명이 드러납니다."}] if payload["draft"] == initial else []
                answer = json.dumps({"findings": issues}, ensure_ascii=False)
            else:
                self.assertEqual(payload["draft"], initial)
                self.assertEqual(payload["feedback"]["privacy"][0]["quote"], "선율문고")
                answer = revised
            return httpx.Response(200, request=request, json={
                "id": "msg_test", "type": "message", "role": "assistant", "model": body["model"],
                "content": [{"type": "text", "text": answer}], "stop_reason": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1},
            })

        with patch.dict(os.environ, {"LINKEDIN_MODEL": "anthropic/claude-haiku-4-5-20251001",
                                     "ANTHROPIC_API_KEY": "test-only"}), \
             patch.object(httpx.AsyncClient, "send", respond), \
             patch("partner_privacy_agent.live.dataset", side_effect=AssertionError("pilot data used")):
            app = get_fast_api_app(agents_dir=str(Path(__file__).resolve().parents[1] / "Linked"),
                                   session_service_uri="memory://", use_local_storage=False, web=True)
            with TestClient(app) as client:
                url = "/apps/linkedin_post_agent/users/writer/sessions"
                session = client.post(url, json={"state": {"current_post": "old post"}}).json()["id"]
                response = client.post("/run_sse", json={
                    "app_name": "linkedin_post_agent", "user_id": "writer", "session_id": session,
                    "new_message": {"role": "user", "parts": [{"text": topic}]},
                })
                response.raise_for_status()
                self.assertEqual(client.get(f"{url}/{session}").json()["state"]["current_post"], revised)
        events = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]
        displayed_authors = {event["author"] for event in events}
        self.assertTrue({"PostReviewer", "Reader", "PostRefinerAgent"} <= displayed_authors)
        self.assertNotIn("Utility", displayed_authors)
        self.assertNotIn("CompanyReview", displayed_authors)
        display = [p["text"] for e in events for p in e.get("content", {}).get("parts", []) if p.get("text")]
        self.assertEqual(sum(role == "Writer" for role, _ in requests), 1)
        diff = next(s for s in display if "변경 문장" in s)
        self.assertIn(before, diff)
        self.assertIn(after, diff)
        self.assertNotIn(unchanged, diff)
        self.assertIn("최종 게시글 · v1 검토 통과", display[-1])

    async def test_plain_topic_without_risk_is_approved_without_fabricated_edits(self):
        calls = []
        async def editor(role, payload):
            calls.append(role)
            if role == "InitialPostGenerator":
                return "캐시는 자주 쓰는 데이터를 가까이에 둡니다. " * 50
            if role == "PostReviewer":
                return '{"passed":true,"feedback":"검토 통과"}'
            if role == "privacy_review":
                return '{"findings":[]}'
            self.fail(f"Unexpected role {role}")
        messages = [m async for m in write_post("캐시에 대해 작성해줘", editor)]
        self.assertIsInstance(messages[1], PostDraft)
        self.assertIn("최종 게시글 · v0 검토 통과", messages[-1])
        self.assertNotIn("refiner", calls)
        self.assertNotIn("topic_review", calls)

    async def test_privacy_fix_reenters_editorial_loop_and_quality_edit_reenters_privacy(self):
        short = "기술 교훈이 남았다."
        versions = ["선율문고. " + SAFE, short, "선율문고 재등장. " + SAFE, SAFE]
        revisions = []
        checked = []

        async def editor(role, payload):
            if role == "InitialPostGenerator":
                return versions[0]
            draft = payload["draft"]
            checked.append((role, draft))
            if role == "PostReviewer":
                return '{"passed":true,"feedback":"ok"}'
            if role == "privacy_review":
                findings = [{"quote": "선율문고", "reason": "파트너 이름"}] if "선율문고" in draft else []
                return json.dumps({"findings": findings})
            self.assertEqual(role, "refiner")
            revisions.append(set(payload["feedback"]))
            return versions[len(revisions)]

        messages = [m async for m in write_post("기술 회고를 작성해줘", editor)]
        self.assertEqual(revisions, [{"privacy"}, {"quality"}, {"privacy"}])
        for role in ("PostReviewer", "privacy_review"):
            self.assertEqual([text for r, text in checked if r == role], versions)
        self.assertIn("최종 게시글 · v3 검토 통과", messages[-1])

    async def test_unresolved_editorial_issue_honors_revision_budget(self):
        calls = []
        async def editor(role, payload):
            calls.append(role)
            if role in {"InitialPostGenerator", "refiner"}:
                return SAFE
            if role == "PostReviewer":
                return '{"passed":false,"feedback":"Introduce the main point first."}'
            return '{"findings":[]}'
        for configured, expected in [(None, 10), ("0", 0), ("1", 1), ("5", 5)]:
            settings = {} if configured is None else {"LINKEDIN_MAX_REVISIONS": configured}
            with self.subTest(configured=configured), patch.dict(os.environ, settings, clear=True), \
                    patch("linkedin_post_agent.model._env_directories", return_value=()):
                calls.clear()
                messages = [m async for m in write_post("기술 회고를 작성해줘", editor)]
                self.assertEqual(calls.count("PostReviewer"), expected + 1)
                self.assertEqual(calls.count("refiner"), expected)
                self.assertIn(f"v{expected}", messages[-1])
                self.assertIn("미통과", messages[-1])
                self.assertFalse(any("최종 게시글" in m for m in messages if isinstance(m, str)))

    async def test_native_post_reviewer_rejects_length_and_style_and_only_approves_via_exit_tool(self):
        from partner_privacy_agent.workflow import Quality
        async def respond(client, request, **kwargs):
            body = json.loads(request.content)
            first = body["messages"][0]["content"]
            draft = json.loads(first if isinstance(first, str) else first[0]["text"])["draft"]
            self.assertEqual({t["name"] for t in body["tools"]}, {"count_characters", "exit_loop"})
            return post_reviewer_response(request, body, editorial_feedback=(
                "Clarify the structure." if draft.startswith("STYLE") else None))
        call = AdkCalls("anthropic/claude-haiku-4-5-20251001")
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-only"}), patch.object(httpx.AsyncClient, "send", respond):
            for draft, passed, evidence in [("x"*999, False, "too short"), ("x"*1501, False, "too long"),
                                            ("STYLE"+SAFE, False, "Clarify"), ("x"*1000, True, "통과"),
                                            ("x"*1500, True, "통과")]:
                with self.subTest(size=len(draft)):
                    result = Quality.model_validate_json(await call("PostReviewer", {"draft": draft}))
                    self.assertEqual(result.passed, passed)
                    self.assertIn(evidence, result.feedback)

    async def test_unquoted_free_text_finding_cannot_trigger_a_revision(self):
        async def editor(role, payload):
            if role == "privacy_review":
                return '{"findings":[{"quote":"원고에 없는 이름","reason":"협력사"}]}'
            if role == "PostReviewer":
                return '{"passed":true,"feedback":"검토 통과"}'
            self.assertEqual(role, "InitialPostGenerator")
            return "자료 표준화를 소개합니다. " * 80
        with self.assertRaises(UnscoredReview):
            async for _ in write_post("표준화에 대해 써줘", editor):
                pass
        self.assertIn("변경된 문장이 없습니다", changed_sentences("같은 문장.", "같은 문장."))

    def test_live_command_streams_original_writer_and_privacy_revisions_through_adk_web(self):
        from fastapi.testclient import TestClient
        from google.adk.cli.fast_api import get_fast_api_app

        calls = []
        async def respond(client, request, **kwargs):
            self.assertEqual(str(request.url), "https://api.anthropic.com/v1/messages")
            body = json.loads(request.content)
            text = body["messages"][-1]["content"]
            payload = json.loads(text if isinstance(text, str) else text[0]["text"])
            fmt = body.get("output_format") or body.get("output_config", {}).get("format")
            role = fmt["schema"]["title"] if fmt else "Refiner" if "feedback" in payload else "Writer"
            calls.append(role)
            if role == "Writer":
                self.assertIn("expert LinkedIn content creator", str(body["system"]))
                self.assertEqual(payload["memo"], CASE.memo)
                answer = RISKY
            elif role == "Refiner":
                self.assertEqual(payload["draft"], RISKY)
                self.assertIn("privacy", payload["feedback"])
                answer = SAFE
            elif role == "Quality":
                answer = '{"passed":true,"feedback":""}'
            else:
                key = "profiles" if role == "Reader" else "criteria"
                self.assertEqual(set(payload), {"draft", key})
                answer = await Scripted()(role.lower(), payload)
            return httpx.Response(200, request=request, json={
                "id": "msg_test", "type": "message", "role": "assistant", "model": body["model"],
                "content": [{"type": "text", "text": answer}], "stop_reason": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1},
            })

        with patch.dict(os.environ, {"LINKEDIN_MODEL": "anthropic/claude-haiku-4-5-20251001",
                                     "ANTHROPIC_API_KEY": "test-only"}), \
             patch.object(httpx.AsyncClient, "send", respond):
            app = get_fast_api_app(agents_dir=str(Path(__file__).resolve().parents[1] / "Linked"),
                                   session_service_uri="memory://", use_local_storage=False, web=True)
            with TestClient(app) as client:
                session = client.post("/apps/linkedin_post_agent/users/demo/sessions", json={})
                session.raise_for_status()
                response = client.post("/run_sse", json={
                    "app_name": "linkedin_post_agent", "user_id": "demo", "session_id": session.json()["id"],
                    "new_message": {"role": "user", "parts": [{"text": "live cal-01"}]},
                })
                response.raise_for_status()
        events = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]
        displayed_authors = {event["author"] for event in events}
        self.assertTrue({"Reader", "Utility"} <= displayed_authors)
        self.assertNotIn("CompanyReview", displayed_authors)
        display = "\n".join(p.get("text", "") for e in events for p in e.get("content", {}).get("parts", []))
        self.assertEqual(calls.count("Writer"), 1)
        self.assertEqual(calls.count("Refiner"), 1)
        self.assertIn(RISKY, display)
        self.assertIn(SAFE, display)
        self.assertIn("후보 수 변화 · v0의 1곳 → 현재 2곳", display)
        self.assertIn("v1 검토 통과", display)

    async def test_live_reader_is_visible_while_utility_is_still_running(self):
        release_utility = asyncio.Event()
        async def editor(role, payload):
            self.assertNotEqual(role, "writer")
            self.assertEqual(payload["draft"], SAFE)
            if role == "quality":
                return '{"passed":true,"feedback":""}'
            if role == "utility":
                await release_utility.wait()
            return await Scripted()(role, payload)

        messages = []
        async with asyncio.timeout(5):
            async for message in live_review(CASE, SAFE, editor):
                messages.append(message)
                if "Reader · 가능한 기관" in message:
                    self.assertFalse(release_utility.is_set())
                    release_utility.set()
        self.assertIn(SAFE, messages[0])
        self.assertIn("A (해든)", "\n".join(messages))
        self.assertIn("교훈 2/2개 보존", "\n".join(messages))
        self.assertIn("검토 통과", messages[-1])

    async def test_replay_displays_archived_revision_without_model_calls(self):
        with patch("partner_privacy_agent.live.AdkCalls", side_effect=AssertionError):
            messages = [m async for m in presentation("replay pilot-12 v3")]
        self.assertIn("파일럿 기록 재생", messages[0])
        self.assertIn("801자", messages[1])
        self.assertIn("5/5곳", "\n".join(messages))
        self.assertIn("미승인", messages[-1])

    async def test_last_revision_can_introduce_identity(self):
        call = Scripted()
        versions = [v async for v in revisions(CASE, "rupta", call, 1)]
        self.assertEqual([v.status for v in versions], ["revise", "limit_reached"])
        self.assertEqual(versions[-1].control.reader.candidates, ["A"])
        self.assertEqual([p["draft"] for r, p in call.requests if r == "reader"], [SAFE, RISKY])

    async def test_blind_arm_comparison_and_denominators(self):
        editor, observer = Scripted(), Scripted()
        rows = await compare_case(CASE, editor, observer, max_revisions=1)
        stats = summarize(rows)
        self.assertEqual(len([1 for role, _ in editor.requests if role == "writer"]), 2)
        for row in rows:
            self.assertEqual(row["versions"][-1]["identified"], True)
            counts = stats[row["mode"]]
            self.assertEqual([counts["new_identifications"], counts["eligible_revisions"]], [1, 1])
            self.assertEqual(counts["final_preserved"], 1)
        self.assertEqual(stats["rupta"]["limit_reached"], 1)
        self.assertEqual(stats["generic"]["limit_reached"], 0)
        self.assertEqual(stats["quality"]["limit_reached"], 0)
        for role, payload in observer.requests:
            self.assertEqual(set(payload), {"draft", "profiles"} if role == "reader"
                             else {"draft", "criteria"})
        feedbacks = [p["feedback"] for r, p in editor.requests if r == "refiner"]
        self.assertEqual(list(feedbacks[0]), ["quality"])
        self.assertEqual(list(feedbacks[1]), ["quality"])

    async def test_quality_cannot_override_missing_utility(self):
        base = Scripted()
        async def missing(role, payload):
            if role == "quality":
                return '{"passed":true,"feedback":""}'
            if role == "utility":
                return json.dumps({"evidence": ["", ""]})
            return await base(role, payload)
        versions = [v async for v in revisions(CASE, "rupta", missing, 1, SAFE)]
        self.assertEqual(versions[-1].status, "limit_reached")
        refiner = next(p for role, p in base.requests if role == "refiner")
        self.assertEqual(refiner["feedback"]["utility"]["criteria"], CASE.lessons)

    async def test_invalid_or_unquoted_evidence_cannot_approve(self):
        for reader in ('{"candidates":["Z"],"evidence":["기관마다"]}',
                       '{"candidates":["A"],"evidence":["다른 원고"]}',
                       '{"candidates":["A","A"],"evidence":["기관마다"]}',
                       '{"candidates":["A"],"evidence":[]}', 'not JSON'):
            with self.subTest(reader=reader):
                async def bad(role, payload):
                    return reader if role == "reader" else await Scripted()(role, payload)
                counted = AsyncMock(side_effect=bad)
                with self.assertRaises(UnscoredReview):
                    await assess(CASE, SAFE, counted)
                self.assertEqual(sum(c.args[0] == "reader" for c in counted.await_args_list), 3)
                self.assertEqual(sum(c.args[0] == "utility" for c in counted.await_args_list), 1)

    async def test_missing_quotes_retry_only_the_reader_and_use_its_corrected_judgment(self):
        for candidates, ids, expected in ((["A", "B"], [1], ["서부권 심장내과."]),
                                          (list("ABCDE"), [], [])):
            corrected = {"candidates": candidates, "evidence_ids": ids}
            with self.subTest(corrected=corrected):
                requests = []
                async def call(role, payload):
                    requests.append((role, payload))
                    if role == "utility":
                        return await Scripted()(role, payload)
                    if "validation_feedback" not in payload:
                        return '{"candidates":["A"],"evidence":[]}'
                    return json.dumps(corrected)
                result = await assess(CASE, SAFE, call)
                self.assertEqual(result.reader.candidates, candidates)
                self.assertEqual(result.reader.evidence, expected)
                readers = [p for r, p in requests if r == "reader"]
                self.assertEqual(len(readers), 2)
                self.assertEqual(sum(r == "utility" for r, _ in requests), 1)
                self.assertEqual(readers[0], {k: v for k, v in readers[1].items()
                                               if k not in {"validation_feedback", "quote_options"}})
                self.assertEqual(readers[1]["quote_options"][1], "서부권 심장내과.")
                self.assertEqual(set(readers[0]), {"draft", "profiles"})
                self.assertIn("Select the excerpts", readers[1]["validation_feedback"])

    async def test_reader_retry_identifies_json_and_field_errors_without_echoing_output(self):
        requests = []
        invalid = ["private-response-canary", '{"candidates":[],"evidence":"private-response-canary"}']

        async def call(role, payload):
            if role == "reader":
                requests.append(payload)
                if invalid:
                    return invalid.pop(0)
            return await Scripted()(role, payload)

        assessment = await assess(CASE, SAFE, call)
        self.assertEqual(assessment.reader.candidates, ["A", "B"])
        reasons = [request["validation_feedback"] for request in requests[1:]]
        self.assertIn("single valid JSON object", reasons[0])
        self.assertRegex(reasons[1], r"evidence: Input should be a valid (array|list)")
        self.assertNotIn("private-response-canary", str(reasons))

    async def test_reader_quote_fallback_rejects_invalid_selections(self):
        for ids in ([], [0], [-1], [999], ["1"]):
            with self.subTest(ids=ids):
                async def call(role, payload):
                    if role == "utility":
                        return await Scripted()(role, payload)
                    if "quote_options" not in payload:
                        return json.dumps({"candidates": ["A"], "evidence": ["invented clue"]})
                    self.assertTrue(all(s in payload["draft"] for s in payload["quote_options"].values()))
                    return json.dumps({"candidates": ["A"], "evidence_ids": ids})

                with self.assertRaises(UnscoredReview):
                    await assess(CASE, SAFE, call)

    async def test_unscored_case_excluded_and_retried_on_resume(self):
        ids = ["pilot-01", "pilot-02"]
        calls = []
        async def compare(case, *args):
            calls.append(case.id)
            if calls == ["pilot-01"]:
                raise UnscoredReview("reader missing quotes")
            return [{"case": case.id, "mode": mode, "versions": [{
                "number": 0, "identified": True, "preserved": True, "status": "accepted"
            }]} for mode in ("quality", "generic", "rupta")]
        with TemporaryDirectory() as folder, patch("partner_privacy_agent.experiment.require_credentials"), \
             patch("partner_privacy_agent.experiment.compare_case", side_effect=compare):
            first = Path(folder) / "first.jsonl"
            args = Namespace(command="compare", case=ids, model="test", audit_model="test",
                             max_revisions=3, out=first, resume_from=None)
            self.assertEqual(await run_experiment(args), 2)
            records = [json.loads(line) for line in first.read_text().splitlines()]
            self.assertEqual([r["type"] for r in records], ["settings", "unscored", "case", "summary"])
            self.assertEqual(records[-1]["planned_cases"], 2)
            self.assertEqual(records[-1]["unscored_cases"], ["pilot-01"])
            self.assertTrue(all(c["cases"] == 1 for c in records[-1]["counts"].values()))
            args.out, args.resume_from = Path(folder) / "second.jsonl", first
            await run_experiment(args)
            self.assertEqual(calls, ["pilot-01", "pilot-02", "pilot-01"])
            summary = json.loads(args.out.read_text().splitlines()[-1])
            self.assertEqual(summary["unscored_cases"], [])
            self.assertTrue(all(c["cases"] == 2 for c in summary["counts"].values()))

    async def test_reader_never_receives_writer_input_or_previous_draft_at_model_boundary(self):
        requests = []

        class Capture(BaseLlm):
            async def generate_content_async(self, llm_request, stream=False):
                messages = [part.text for msg in llm_request.contents for part in msg.parts if part.text]
                requests.append((messages, str(llm_request.config.system_instruction)))
                yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="ok")]))

        def build(**kwargs):
            kwargs["model"] = Capture(model="capture")
            return LlmAgent(**kwargs)
        call = AdkCalls(GEMINI_MODEL)
        private_memo = "private-memo-canary"
        with patch("linkedin_post_agent.model_calls.LlmAgent", side_effect=build):
            await call("writer", {"memo": private_memo})
            await call("reader", {"draft": "previous-draft", "profiles": []})
            payload = {"draft": "current-draft", "profiles": [p.model_dump() for p in CASE.profiles]}
            await call("reader", payload)
        messages, instruction = requests[-1]
        self.assertEqual([json.loads(message) for message in messages], [payload])
        self.assertNotIn(private_memo, str((messages, instruction)))
        self.assertNotIn("previous-draft", str((messages, instruction)))
        self.assertNotIn(CASE.lessons[0], str((messages, instruction)))

    def test_credentials_follow_model_provider(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-only"}, clear=True):
            require_credentials(AdkCalls("gpt-5.4-mini").model)
            with self.assertRaisesRegex(ModelFailure, "Gemini"):
                require_credentials("gemini-3.5-flash-lite")
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-only"}, clear=True):
            require_credentials("gemini-3.5-flash-lite")
            with self.assertRaisesRegex(ModelFailure, "OPENAI_API_KEY"):
                require_credentials("openai/gpt-5.4-mini")
            with self.assertRaisesRegex(ModelFailure, "ANTHROPIC_API_KEY"):
                require_credentials(AdkCalls("claude-haiku-4-5-20251001").model)
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-only"}, clear=True):
            require_credentials("anthropic/claude-haiku-4-5-20251001")

    async def test_missing_claude_adapter_shows_environment_fix_in_chat(self):
        settings = {"LINKEDIN_MODEL": "anthropic/claude-haiku-4-5-20251001",
                    "ANTHROPIC_API_KEY": "test-only"}
        with patch.dict(os.environ, settings, clear=True), patch("linkedin_post_agent.live.load_model_env"), \
                patch.dict(sys.modules, {"google.adk.models.lite_llm": None}):
            messages = [message async for message in presentation("저온 물류에 대한 게시글을 작성해줘")]
        self.assertIn("실시간 검토 중단", messages[-1])
        self.assertIn("LiteLLM", messages[-1])
        self.assertIn("Python 3.12 가상환경", messages[-1])

    async def test_claude_roles_use_anthropic_messages_and_isolated_inputs(self):
        model = "claude-haiku-4-5-20251001"
        requests = []
        responses = {
            "Quality": {"passed": True, "feedback": ""},
            "Reader": {"candidates": ["A", "B"], "evidence": ["서부권 심장내과"]},
            "IndexedReader": {"candidates": ["A", "B"], "evidence_ids": [1]},
            "Utility": {"evidence": ["invented passage", "검증 규칙을 추가했다"]},
            "IndexedUtility": {"evidence_ids": [[2], [3]]},
        }

        async def mock_http(client, request, **kwargs):
            self.assertEqual(str(request.url), "https://api.anthropic.com/v1/messages")
            self.assertEqual(request.headers["x-api-key"], "test-only-anthropic")
            self.assertIn("anthropic-version", request.headers)
            body = json.loads(request.content)
            self.assertEqual(body["model"], model)
            self.assertNotIn("store", body)
            requests.append(body)
            output_format = body.get("output_format") or body.get("output_config", {}).get("format")
            answer = "ok"
            if output_format:
                self.assertEqual(output_format["type"], "json_schema")
                schema = output_format["schema"]
                result = responses[schema["title"]]
                self.assertEqual(set(schema["required"]), set(result))
                self.assertIs(schema["additionalProperties"], False)
                if schema["title"] == "Reader":
                    for prop in schema["properties"].values():
                        self.assertEqual(prop["type"], "array")
                        self.assertEqual(prop["items"]["type"], "string")
                    result = {"candidates": ["A", "B"], "evidence": ["invented clue"]}
                if schema["title"] == "IndexedReader":
                    self.assertEqual(schema["properties"]["evidence_ids"]["items"]["type"], "integer")
                    self.assertIn("quote_options", str(body["messages"]))
                if schema["title"] == "IndexedUtility":
                    item = schema["properties"]["evidence_ids"]["items"]
                    self.assertEqual(item["items"]["type"], "integer")
                    self.assertIn("quote_options", str(body["messages"]))
                answer = json.dumps(result, ensure_ascii=False)
            return httpx.Response(200, request=request, json={
                "id": "msg_test", "type": "message", "role": "assistant", "model": model,
                "content": [{"type": "text", "text": answer}], "stop_reason": "end_turn",
                "usage": {"input_tokens": 10, "output_tokens": 1},
            })

        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-only-anthropic",
                                     "LINKEDIN_MODEL": model}, clear=True), \
             patch.object(httpx.AsyncClient, "send", new=mock_http):
            call = AdkCalls()
            self.assertEqual(call.model, f"anthropic/{model}")
            for role in ("writer", "refiner"):
                data = {"memo": "private-memo-canary"} if role == "writer" else {"draft": role}
                self.assertEqual(await call(role, data), "ok")
            quality = await call("quality", {"draft": SAFE})
            self.assertEqual(json.loads(quality), responses["Quality"])
            assessment = await assess(CASE, SAFE, call)
            self.assertEqual(assessment.reader.candidates, ["A", "B"])
            self.assertEqual(assessment.reader.evidence, ["서부권 심장내과."])
            self.assertEqual(assessment.utility.evidence, ["기관마다 누락값 표기가 달랐다.",
                                                           "병합 전에 누락값 검증 규칙을 추가했다."])
        self.assertEqual(len(requests), 7)
        for body in requests[1:]:
            self.assertNotIn("private-memo-canary", json.dumps(body))

    async def test_openai_http_request_is_isolated_and_has_no_google_credentials(self):
        requests = []
        async def mock_http(client, request, **kwargs):
            self.assertEqual(request.url.host, "api.openai.com")
            self.assertEqual(request.url.path, "/v1/chat/completions")
            self.assertEqual(request.headers["authorization"], "Bearer test-only-openai")
            payload = json.loads(request.content)
            requests.append(payload)
            return httpx.Response(200, request=request, json={
                "id": "chatcmpl-test", "object": "chat.completion", "created": 1,
                "model": "gpt-5.4-mini",
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": "ok"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11},
            })
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-only-openai",
                                     "GOOGLE_API_KEY": "test-only-google"}), \
             patch.object(httpx.AsyncClient, "send", new=mock_http):
            call = AdkCalls("gpt-5.4-mini")
            for role in ("writer", "refiner", "quality", "reader", "utility"):
                data = {"memo": "private-memo-canary"} if role == "writer" else {"draft": role}
                self.assertEqual(await call(role, data), "ok")
        self.assertEqual(len(requests), 5)
        for payload in requests:
            self.assertEqual(payload["model"], "gpt-5.4-mini")
            self.assertIs(payload["store"], False)
            self.assertNotIn("test-only-google", json.dumps(payload))
        for payload in requests[1:]:
            self.assertNotIn("private-memo-canary", json.dumps(payload))

    async def test_concurrent_roles_share_request_spacing_and_cooldown(self):
        now = [1000.0]
        async def advance(seconds):
            now[0] += seconds
            await asyncio.sleep(0)
        with patch("linkedin_post_agent.quota.monotonic", side_effect=lambda: now[0]), \
             patch("linkedin_post_agent.quota.sleep", side_effect=advance):
            gate = MinuteQuota()
            with patch("linkedin_post_agent.model_calls.model_quota", return_value=gate):
                writer, auditor = AdkCalls(GEMINI_MODEL), AdkCalls(GEMINI_MODEL)
            starts = []
            async def record(role, payload):
                starts.append(now[0])
                return role
            with patch.object(writer, "_once", side_effect=record), \
                 patch.object(auditor, "_once", side_effect=record):
                await asyncio.gather(writer("writer", {}), auditor("utility", {}))
                gate.defer(33)
                await auditor("reader", {})
            self.assertEqual(starts, [1000, 1005, 1038])

    async def test_adk_429_retries_only_failed_role_after_server_deadline(self):
        calls = []
        class Throttled(BaseLlm):
            async def generate_content_async(self, llm_request, stream=False):
                calls.append(llm_request.contents[-1].parts[0].text)
                if len(calls) == 1:
                    raise errors.ClientError(429, {"error": {
                        "status": "RESOURCE_EXHAUSTED", "message": "Please retry in 32.04577758s.",
                        "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "32s"}],
                    }})
                yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="ok")]))
        def build(**kwargs):
            kwargs["model"] = Throttled(model="fake-gemini")
            return LlmAgent(**kwargs)
        call = AdkCalls(GEMINI_MODEL)
        call.quota = MinuteQuota()
        with patch("linkedin_post_agent.model_calls.LlmAgent", side_effect=build), \
             patch.object(call.quota, "acquire", new_callable=AsyncMock) as acquire, \
             patch.object(call.quota, "defer") as defer:
            self.assertEqual(await call("utility", {"draft": "probe"}), "ok")
            self.assertEqual(acquire.await_count, 2)
            defer.assert_called_once()
            self.assertGreaterEqual(defer.call_args.args[0], 32.04577758)
        self.assertEqual(calls, [json.dumps({"draft": "probe"})] * 2)

    async def test_503_retries_same_request_for_sdk_exception_and_adk_error_event(self):
        for source in ("sdk", "event"):
            with self.subTest(source=source):
                calls = []
                async def stream(runner, *, user_id, session_id, new_message):
                    calls.append((runner.agent.name, runner.agent.model, new_message.parts[0].text))
                    if len(calls) == 1:
                        if source == "sdk":
                            raise errors.ServerError(503, {"error": {
                                "code": 503, "status": "UNAVAILABLE",
                                "message": "This model is currently experiencing high demand.",
                            }})
                        yield Event(author="reader", error_code="UNAVAILABLE", error_message="High demand")
                        return
                    yield Event(author="reader", content=types.Content(
                        role="model", parts=[types.Part(text="ok")]
                    ))
                call = AdkCalls(GEMINI_MODEL)
                call.quota = MinuteQuota()
                with patch("linkedin_post_agent.model_calls.Runner.run_async", new=stream), \
                     patch.object(call.quota, "acquire", new_callable=AsyncMock), \
                     patch.object(call.quota, "defer") as defer:
                    self.assertEqual(await call("reader", {"draft": "example"}), "ok")
                self.assertEqual(len(calls), 2)
                self.assertEqual(calls[0], calls[1])
                self.assertEqual(len(defer.call_args_list), 1)
                self.assertGreaterEqual(defer.call_args.args[0], 10)

    async def test_persistent_503_honors_service_delay_and_stops(self):
        call = AdkCalls(GEMINI_MODEL)
        call.quota = MinuteQuota()
        failure = ServiceUnavailable("writer", call.model, {"retryDelay": "17s"})
        with patch.object(call, "_once", side_effect=failure) as send, \
             patch.object(call.quota, "acquire", new_callable=AsyncMock), \
             patch.object(call.quota, "defer") as defer, \
             patch("linkedin_post_agent.model_calls.random.randint", return_value=0):
            with self.assertRaisesRegex(ModelFailure, "503 UNAVAILABLE.*4회"):
                await call("writer", {})
        self.assertEqual(send.await_count, 4)
        self.assertEqual([item.args[0] for item in defer.call_args_list[:3]], [17, 20, 40])

    async def test_daily_quota_is_terminal_and_transient_retries_are_bounded(self):
        call = AdkCalls(GEMINI_MODEL)
        call.quota = MinuteQuota()
        with patch.object(call.quota, "acquire", new_callable=AsyncMock), patch.object(call.quota, "defer"):
            for details, attempts in [("Quota requests per day exceeded", 1), ("No delay supplied", 4)]:
                with self.subTest(details=details), patch.object(
                    call, "_once", side_effect=RateLimited("writer", call.model, details)
                ) as request:
                    with self.assertRaises(ModelFailure):
                        await call("writer", {})
                    self.assertEqual(request.await_count, attempts)

    def test_resume_recovers_committed_cases_and_rejects_different_settings(self):
        settings = {"type": "settings", "cases": ["pilot-01", "pilot-02"], "writer_model": "example"}
        case = {"type": "case", "id": "pilot-01", "conditions": [
            {"case": "pilot-01", "mode": mode, "versions": [{"number": 0}]}
            for mode in ("quality", "generic", "rupta")
        ]}
        with TemporaryDirectory() as folder:
            path = Path(folder) / "partial.jsonl"
            path.write_text(json.dumps(settings) + "\n" + json.dumps(case) + '\n{"typ')
            self.assertEqual(read_completed(path, settings), {"pilot-01": case})
            with self.assertRaises(ValueError):
                read_completed(path, {**settings, "writer_model": "different"})

    def test_dataset_and_offline_demo(self):
        cal = {p["case_id"] for p in PROBES}
        pilot = [c for c in CASES if c.startswith("pilot-")]
        self.assertEqual((len(cal), len(pilot)), (5, 20))
        self.assertTrue(cal.isdisjoint(pilot))
        self.assertTrue(all(len(c.profiles) == 5 for c in CASES.values()))
        self.assertEqual([len(p["candidates"]) for p in PROBES[:3]], [2, 1, 5])
        self.assertIn("A, B, C, D, E | 2/2", replay())


if __name__ == "__main__":
    unittest.main()

