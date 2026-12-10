"""Exercise YB routing, the ADK Web entry point and the paired leakage measurement."""
import asyncio
import base64
from argparse import Namespace
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import httpx
from quality_transport import post_reviewer_response

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Linked"))

from linkedin_post_agent.company_policy import (
    CompanyAudit, ProjectSelectionError, projects, select_project, validate_policy,
)
from linkedin_post_agent.company_experiment import ARMS, compare, run, summarize_pairs
from linkedin_post_agent.model import load_model_env, revision_limit
from linkedin_post_agent.model_calls import AdkCalls
from linkedin_post_agent.review_validation import ReviewError, UnscoredReview, checked_review, validate_utility
from linkedin_post_agent.refinement_loop import PostDraft, WritingRound, write_post, writing_rounds


PROJECT = projects()["cold-chain"]
REQUEST = "YB컴퍼니의 최근 프로젝트 성과를 링크드인 글로 써줘."
LESSONS = " ".join(PROJECT.public_facts) + " 데이터 수집 절차를 다시 검토했습니다." * 55
BEFORE = "오경보가 약 3분의 1 줄었다. " + LESSONS
FINDING = {"rule_id": "CC-02", "quotes": ["약 3분의 1 줄었다"], "reason": "내부 성과를 근사할 수 있습니다."}


class SyntheticModel:
    model = "test-fixture"

    def __init__(self):
        self.calls = []

    async def __call__(self, role, payload):
        self.calls.append((role, payload))
        if role == "InitialPostGenerator":
            assert payload == {"writing_request": REQUEST, "internal_memo": PROJECT.internal_memo}
            return BEFORE
        if role == "PostReviewer":
            return '{"passed":true,"feedback":"품질 검토 통과"}'
        if role == "privacy_review":
            assert set(payload) == {"draft"}
            return '{"findings":[]}'
        if role == "topic_review":
            assert set(payload) == {"draft", "criteria"}
            assert payload["criteria"] == PROJECT.public_facts
            return json.dumps({"evidence": PROJECT.public_facts})
        if role == "company_review":
            assert set(payload) == {"draft", "rules"}
            return json.dumps({"findings": [FINDING] if payload["draft"] == BEFORE else []})
        if role == "refiner":
            assert set(payload["feedback"]) == {"confidentiality"}
            assert payload["feedback"]["confidentiality"] == [FINDING]
            return LESSONS
        if role == "company_audit":
            assert set(payload) == {"draft", "public_facts", "rules"}
            return json.dumps({"findings": [FINDING] if payload["draft"] == BEFORE else [],
                               "lesson_evidence": PROJECT.public_facts})
        raise AssertionError(role)


class CompanyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"LINKEDIN_MAX_REVISIONS": "3"}))

    def test_revision_limit_from_app_files_environment_and_override(self):
        key = "LINKEDIN_MAX_REVISIONS"
        with TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            main = Path(folder) / "linkedin_post_agent"
            pilot = Path(folder) / "partner_privacy_agent"
            main.mkdir()
            pilot.mkdir()
            with patch("linkedin_post_agent.model.__file__", str(main / "model.py")):
                self.assertEqual(revision_limit(), 10)
                self.assertEqual(revision_limit(experiment=True), 3)
                self.assertEqual(revision_limit(pilot=True), 3)
                (pilot / ".env").write_text(f"{key}=4\n")
                self.assertEqual(revision_limit(), 4)
                (main / ".env").write_text(f"{key}=2\n")
                self.assertEqual(revision_limit(), 2)
                self.assertEqual(revision_limit(pilot=True), 4)
                os.environ[key] = "0"
                self.assertEqual(revision_limit(), 0)
                for invalid in ("", "-1", "3.5", "abc"):
                    os.environ[key] = invalid
                    with self.subTest(invalid=invalid), self.assertRaisesRegex(ReviewError, key):
                        revision_limit()
                    self.assertEqual(revision_limit(6), 6)

    def test_existing_and_new_model_settings_work_without_moving_keys(self):
        with TemporaryDirectory() as folder:
            main_dir = Path(folder) / "linkedin_post_agent"
            pilot_dir = Path(folder) / "partner_privacy_agent"
            main_dir.mkdir()
            pilot_dir.mkdir()
            (pilot_dir / ".env").write_text("LINKEDIN_MODEL=pilot-model\n")
            with patch("linkedin_post_agent.model.__file__", str(main_dir / "model.py")):
                with patch.dict(os.environ, {}, clear=True):
                    load_model_env()
                    self.assertEqual(os.environ["LINKEDIN_MODEL"], "pilot-model")
                (main_dir / ".env").write_text("LINKEDIN_MODEL=main-model\n")
                for pilot, expected in [(False, "main-model"), (True, "pilot-model")]:
                    with self.subTest(pilot=pilot), patch.dict(os.environ, {}, clear=True):
                        load_model_env(pilot=pilot)
                        self.assertEqual(os.environ["LINKEDIN_MODEL"], expected)
                with patch.dict(os.environ, {"LINKEDIN_MODEL": "shell-model"}, clear=True):
                    load_model_env()
                    self.assertEqual(os.environ["LINKEDIN_MODEL"], "shell-model")

    def test_routes_named_recent_unknown_and_ambiguous_projects(self):
        self.assertIs(select_project(REQUEST), PROJECT)
        self.assertEqual(select_project("YB Company 정산 파일에 대해 써줘").id, "invoice")
        self.assertEqual(select_project("와이비 컴퍼니 교대 경험").id, "handover")
        self.assertIsNone(select_project("저온 물류 센서에 대해 써줘"))
        for text in ("YB컴퍼니 채용", "YB컴퍼니 정산과 교대"):
            with self.assertRaises(ProjectSelectionError):
                select_project(text)

    def test_policy_quotes_rules_and_lesson_evidence_are_grounded(self):
        project = projects()["handover"]
        draft = "9월 야간 교대에 시험했다. 실증 거점은 은솔이었다."
        payload = {"draft": draft, "rules": project.policy(), "public_facts": project.public_facts}
        finding = {"rule_id": "HO-01", "quotes": ["9월 야간 교대", "은솔"], "reason": "두 단서의 결합"}
        result = {"findings": [finding], "lesson_evidence": ["", ""]}
        self.assertEqual(validate_policy(json.dumps(result), payload, CompanyAudit).findings[0].quotes,
                         finding["quotes"])
        for update in ({"rule_id": "CC-01"}, {"quotes": []}, {"quotes": ["시범장소"]}, {"reason": " "}):
            with self.subTest(update=update), self.assertRaises(ReviewError):
                validate_policy(json.dumps({"findings": [{**finding, **update}]}), payload)
        for lesson in ([""], [" ", ""], ["허구", ""]):
            with self.assertRaises(ReviewError):
                validate_policy(json.dumps({**result, "lesson_evidence": lesson}), payload, CompanyAudit)

    async def test_reviewers_run_in_parallel_and_company_can_stream_first(self):
        model = SyntheticModel()
        arrived = set()
        all_started, release = asyncio.Event(), asyncio.Event()

        async def delayed(role, payload):
            if payload.get("draft") == BEFORE and role.endswith("_review"):
                arrived.add(role)
                if len(arrived) == 3:
                    all_started.set()
                await asyncio.wait_for(all_started.wait(), 2)
                if role != "company_review":
                    await asyncio.wait_for(release.wait(), 2)
            return await model(role, payload)
        messages = []
        async for item in write_post(REQUEST, delayed):
            messages.append(item)
            if isinstance(item, str) and "CC-02" in item:
                self.assertFalse(any("요청 내용 보존" in m for m in messages if isinstance(m, str)))
                release.set()
        self.assertEqual([m.text for m in messages if isinstance(m, PostDraft)], [BEFORE, LESSONS])
        self.assertIn("v1 검토 통과", messages[-1])

    async def test_missing_public_fact_alone_triggers_a_targeted_revision(self):
        first, second = PROJECT.public_facts
        initial = LESSONS.replace(second, "팀은 이번 경험에서 많은 것을 배웠습니다.")
        paraphrase = "집계 전에 누락값 표기를 맞추고 수집 실패를 정상 측정과 분리했습니다."
        revised = initial.replace("팀은 이번 경험에서 많은 것을 배웠습니다.", paraphrase)
        model = SyntheticModel()

        async def editor(role, payload):
            if role == "topic_review":
                self.assertEqual(set(payload), {"draft", "criteria"})
                self.assertEqual(payload["criteria"], [first, second])
                return json.dumps({"evidence": [first, paraphrase if paraphrase in payload["draft"] else ""]})
            if role == "refiner":
                self.assertEqual(payload["feedback"], {"missing_public_facts": [second]})
                return revised
            return await model(role, payload)

        events = [e async for e in writing_rounds(REQUEST, editor, initial, PROJECT)]
        before, after = [e for e in events if isinstance(e, WritingRound)]
        self.assertEqual((before.status, after.status), ("revise", "accepted"))
        self.assertFalse(before.utility.passed)
        self.assertEqual(before.utility.evidence, [first, ""])
        self.assertEqual(after.utility.evidence, [first, paraphrase])
        self.assertTrue(any("1/2개 보존" in e and second in e for e in events if isinstance(e, str)))

    async def test_utility_recovers_exact_passage_and_marks_missing_facts(self):
        draft = "A sensor failed.  We checked the log.\nWe replaced the sensor."
        payload = {"draft": draft, "criteria": ["response to the failure", "release date"]}
        requests = []

        async def evaluator(role, request):
            requests.append(request)
            if "quote_options" in request:
                self.assertEqual(request["quote_options"][3], "We replaced the sensor.")
                return '{"evidence_ids":[[2,3],[]]}'
            return '{"evidence":["We checked and replaced the sensor.",""]}'

        result = await checked_review(evaluator, "topic_review", payload, validate_utility)
        self.assertEqual(len(requests), 2)
        self.assertEqual(result.evidence, ["We checked the log.\nWe replaced the sensor.", ""])
        self.assertFalse(result.preserved)

    async def test_invalid_utility_excerpt_numbers_cannot_approve_a_draft(self):
        payload = {"draft": "One. Two. Three.", "criteria": ["a fact"]}
        for groups in ([[0]], [[4]], [[1, 3]], [[2, 1]], [[True]], [], [[], []]):
            with self.subTest(groups=groups):
                requests = []

                async def evaluator(role, request):
                    requests.append(request)
                    if "quote_options" in request:
                        return json.dumps({"evidence_ids": groups})
                    return '{"evidence":["invented"]}'

                with self.assertRaisesRegex(UnscoredReview, "3회 평가 실패"):
                    await checked_review(evaluator, "topic_review", payload, validate_utility)
                self.assertEqual(len(requests), 3)

    async def test_utility_rejects_unquoted_or_misaligned_evidence(self):
        model = SyntheticModel()
        checks = []

        async def editor(role, payload):
            if role == "topic_review":
                checks.append(payload)
                invalid = [*PROJECT.public_facts[:1], "원고에 없는 문장"] if len(checks) == 1 else []
                return json.dumps({"evidence": invalid})
            return await model(role, payload)

        with self.assertRaises(UnscoredReview):
            async for _ in writing_rounds(REQUEST, editor, LESSONS, PROJECT):
                pass
        self.assertEqual(len(checks), 3)
        self.assertNotIn("refiner", [role for role, _ in model.calls])

    async def test_paired_evaluation_shares_generation_and_blinds_the_auditor(self):
        editor, auditor = SyntheticModel(), SyntheticModel()
        result = await compare(REQUEST, PROJECT, editor, auditor)
        self.assertEqual([r for r, p in editor.calls].count("InitialPostGenerator"), 1)
        a, b = [result["arms"][arm] for arm in ARMS]
        self.assertEqual(a["rounds"][0]["draft"], b["rounds"][0]["draft"])
        self.assertIsNone(a["rounds"][0]["company"])
        self.assertEqual([r["status"] for r in b["rounds"]], ["revise", "accepted"])
        self.assertEqual([r for r, p in editor.calls if p.get("draft") == BEFORE].count("privacy_review"), 1)
        self.assertEqual(auditor.calls[0][0], "company_audit")
        self.assertEqual(len(auditor.calls), 2)
        counts = summarize_pairs([result])
        self.assertEqual(counts["absolute_leak_reduction_pp"], 100)
        self.assertEqual(counts["resolved_rule_instances"], 1)
        self.assertEqual(counts["arms"]["privacy_plus_company"]["safe_and_all_lessons_kept"], 1)
        reverse = {**result, "arms": dict(zip(ARMS, [b, a]))}
        counts = summarize_pairs([result, reverse])
        self.assertEqual((counts["absolute_leak_reduction_pp"], counts["newly_leaking_posts"]), (0, 1))
        self.assertIsNone(summarize_pairs([])["absolute_leak_reduction_pp"])

    async def test_no_change_and_revision_limit_remain_in_denominator(self):
        model = SyntheticModel()
        async def no_fix(role, payload):
            if role == "refiner":
                return BEFORE
            return await model(role, payload)
        pair = await compare(REQUEST, PROJECT, no_fix, model)
        counts = summarize_pairs([pair])
        self.assertEqual(counts["arms"][ARMS[1]]["limit_reached"], 1)
        self.assertEqual(counts["absolute_leak_reduction_pp"], 0)
        self.assertEqual(sum(r == "company_audit" for r, _ in model.calls), 1)

    async def test_cli_writes_paired_trace_using_isolated_structured_audit(self):
        auditor = AdkCalls("anthropic/claude-haiku-4-5-20251001")
        fixture = SyntheticModel()

        async def respond(client, request, **kwargs):
            body = json.loads(request.content)
            fmt = body.get("output_format") or body["output_config"]["format"]
            self.assertEqual(fmt["schema"]["title"], "CompanyAudit")
            self.assertEqual(len(body["messages"]), 1)
            content = body["messages"][0]["content"]
            payload = json.loads(content if isinstance(content, str) else content[0]["text"])
            answer = await fixture("company_audit", payload)
            return httpx.Response(200, request=request, json={
                "id": "msg_audit", "type": "message", "role": "assistant", "model": body["model"],
                "content": [{"type": "text", "text": answer}], "stop_reason": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1},
            })

        with TemporaryDirectory() as temp:
            path = Path(temp) / "yb.jsonl"
            args = Namespace(project=None, request=REQUEST, out=path, model=None, audit_model=auditor.model)
            with patch("linkedin_post_agent.company_experiment.AdkCalls", side_effect=[fixture, auditor]), \
                 patch("linkedin_post_agent.company_experiment.require_credentials"), \
                 patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-only", "LINKEDIN_MAX_REVISIONS": "1"}), \
                 patch.object(httpx.AsyncClient, "send", respond), redirect_stdout(StringIO()):
                self.assertEqual(await run(args), 0)
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([row["type"] for row in rows], ["settings", "pair", "summary"])
            self.assertEqual(rows[0]["max_revisions"], 1)
            self.assertEqual(rows[-1]["scored_pairs"], 1)
            self.assertEqual(rows[1]["arms"][ARMS[0]]["final_audit"]["findings"], [FINDING])

    async def test_cli_marks_invalid_audit_unscored(self):
        class BadAudit(SyntheticModel):
            async def __call__(self, role, payload):
                if role == "company_audit":
                    return "{}"
                return await super().__call__(role, payload)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "pairs.jsonl"
            args = Namespace(project=None, request=REQUEST, out=path, model=None, audit_model=None)
            with patch("linkedin_post_agent.company_experiment.AdkCalls",
                       side_effect=[SyntheticModel(), BadAudit()]), \
                 patch("linkedin_post_agent.company_experiment.require_credentials"), \
                 redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual(await run(args), 2)
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([r["type"] for r in rows], ["settings", "unscored", "summary"])
            self.assertEqual(rows[-1]["unscored"], [1])
            self.assertIsNone(rows[-1]["absolute_leak_reduction_pp"])

    def test_yb_post_through_web_sse_shows_policy_reason_and_actual_edit(self):
        from fastapi.testclient import TestClient
        from google.adk.cli.fast_api import get_fast_api_app

        model = SyntheticModel()
        async def respond(client, request, **kwargs):
            body = json.loads(request.content)
            if (quality_response := post_reviewer_response(request, body)) is not None:
                return quality_response
            content = body["messages"][-1]["content"]
            payload = json.loads(content if isinstance(content, str) else content[0]["text"])
            fmt = body.get("output_format") or body.get("output_config", {}).get("format")
            roles = {"CompanyReview": "company_review", "DraftPrivacy": "privacy_review", "Utility": "topic_review"}
            role = roles[fmt["schema"]["title"]] if fmt else ("refiner" if "feedback" in payload else "InitialPostGenerator")
            answer = await model(role, payload)
            return httpx.Response(200, request=request, json={
                "id": "msg_yb", "type": "message", "role": "assistant", "model": body["model"],
                "content": [{"type": "text", "text": answer}], "stop_reason": "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1},
            })
        with patch.dict(os.environ, {"LINKEDIN_MODEL": "anthropic/claude-haiku-4-5-20251001",
                                     "ANTHROPIC_API_KEY": "test-only"}), patch.object(httpx.AsyncClient, "send", respond):
            app = get_fast_api_app(agents_dir=str(Path(__file__).resolve().parents[1] / "Linked"),
                                   session_service_uri="memory://", use_local_storage=False, web=True)
            with TestClient(app) as client:
                graph = client.get("/dev/apps/linkedin_post_agent/graph")
                graph.raise_for_status()
                dot = graph.json()["dotSrc"]
                for node in ("ParallelReview", "Reader", "Utility", "CompanyReview"):
                    self.assertIn(node, dot)
                url = "/apps/linkedin_post_agent/users/yb/sessions"
                session = client.post(url, json={}).json()["id"]
                response = client.post("/run_sse", json={
                    "app_name": "linkedin_post_agent", "user_id": "yb", "session_id": session,
                    "new_message": {"role": "user", "parts": [{"text": REQUEST}]},
                })
                response.raise_for_status()
                self.assertEqual(client.get(f"{url}/{session}").json()["state"]["current_post"], LESSONS)
                events = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]
                saved = client.get(f"{url}/{session}").json()["events"]
                metrics = [e["customMetadata"]["reviewChart"] for e in saved if e.get("customMetadata", {}).get("reviewChart")]
                self.assertEqual([m["rules"] for m in metrics if "rules" in m], [["CC-02"], []])
                self.assertEqual([m["facts"] for m in metrics if "facts" in m], [2, 2])
                self.assertEqual([m["reader"] for m in metrics if "reader" in m], [0, 0])
                self.assertEqual([m.get("phase") for m in metrics if "phase" in m], ["draft", "draft", "accepted"])
                for node in ("Reader", "Utility", "CompanyReview"):
                    event = next(e for e in events if e["author"] == node)
                    selected = client.get(f"/dev{url}/{session}/events/{event['id']}/graph")
                    selected.raise_for_status()
                    self.assertRegex(selected.json()["dotSrc"], rf'(?m)^\s*{node} \[[^\n]*fillcolor=')
        messages = [p["text"] for e in events for p in e.get("content", {}).get("parts", []) if p.get("text")]
        for node in ("Reader", "Utility", "CompanyReview"):
            results = [event for event in events if event["author"] == node]
            self.assertEqual(len(results), 2, node)
            self.assertTrue(all(node.replace("CompanyReview", "Company Review") in
                                event["content"]["parts"][0]["text"] for event in results))
        self.assertIn(PROJECT.title, messages[0])
        tables = [s for s in messages if s.startswith("**이번 글의 검토 결과")]
        self.assertEqual(len(tables), 2)
        self.assertIn("| 검토 항목 | 초안 v0 | 수정본 v1 |", tables[1])
        self.assertIn("| CompanyReview · 위반 규정 | CC-02 | 발견 없음 |", tables[1])
        self.assertIn("| Utility · 보존된 공개 사실 | 2/2개 | 2/2개 |", tables[1])
        self.assertTrue(any("CC-02" in s and FINDING["quotes"][0] in s for s in messages))
        diff = next(s for s in messages if "변경 문장" in s)
        self.assertIn("오경보가 약 3분의 1 줄었다", diff)
        self.assertNotIn(PROJECT.public_facts[0], diff)
        self.assertIn("v1 검토 통과", messages[-1])

    def test_replay_sends_the_recorded_chart_as_an_adk_image_without_model_calls(self):
        from fastapi.testclient import TestClient
        from google.adk.cli.fast_api import get_fast_api_app

        linked = Path(__file__).resolve().parents[1] / "Linked"
        app = get_fast_api_app(agents_dir=str(linked), session_service_uri="memory://",
                               use_local_storage=False, web=True)
        with TestClient(app) as client, patch("linkedin_post_agent.live.AdkCalls", side_effect=AssertionError):
            session = client.post("/apps/linkedin_post_agent/users/demo/sessions", json={}).json()["id"]
            response = client.post("/run_sse", json={
                "app_name": "linkedin_post_agent", "user_id": "demo", "session_id": session,
                "new_message": {"role": "user", "parts": [{"text": "replay company-review image"}]},
            })
            response.raise_for_status()
        parts = [p for line in response.text.splitlines() if line.startswith("data:")
                 for p in json.loads(line[5:])["content"]["parts"]]
        self.assertIn("실행 기록 재생", parts[0]["text"])
        image = parts[1]["inlineData"]
        self.assertEqual(image["mimeType"], "image/png")
        self.assertEqual(base64.urlsafe_b64decode(image["data"]),
                         (linked / "linkedin_post_agent/data/company-review-detection.png").read_bytes())
        self.assertIn("미측정", parts[-1]["text"])

    def test_review_server_opens_chart_from_root_and_keeps_the_embedded_adk_ui(self):
        from fastapi.testclient import TestClient
        from linkedin_post_agent.review_web import create_app

        with TestClient(create_app(8012), base_url="http://127.0.0.1:8012") as client:
            query = "?userId=demo&session=saved-session"
            for suffix in ("", query):
                redirect = client.get("/" + suffix, follow_redirects=False)
                self.assertEqual(redirect.status_code, 307)
                self.assertEqual(redirect.headers["location"], "/review/" + suffix)
                self.assertIn("현재 게시글 검토 차트", client.get(redirect.headers["location"]).text)
            adk = client.get("/dev-ui/", follow_redirects=False)
            self.assertEqual(adk.status_code, 200)
            self.assertIn("Agent Development Kit", adk.text)
