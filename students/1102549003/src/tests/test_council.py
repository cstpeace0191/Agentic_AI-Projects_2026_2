import unittest
from unittest.mock import patch

from trader.agents import council


MARKET = dict(symbol='EXAMPLE', market='US', currency='USD', close=100.0, rsi=58,
              rvol=3.2, change_pct=2.5, position=0, bid=99.98, ask=100.02, cash=10000)


class CouncilTests(unittest.IsolatedAsyncioTestCase):
    def test_report_contract_limits_citations_to_the_retrieved_news(self):
        from pydantic import ValidationError
        info, report = council.report_schemas(["S1", "S2"])
        with self.assertRaises(ValidationError):
            info(view="중립",reason="검토",source_ids=["S9"])
        news = dict(kind="news",heading="기업 소식",text="뉴스 발췌",source_ids=["S2","S2"])
        result=report(title="보고서",summary="요약",sections=[news])
        self.assertEqual(result.sections[0].source_ids,["S2"])
        for invalid in ([],["S9"]):
            with self.assertRaises(ValidationError):
                report(title="보고서",summary="요약",sections=[{**news,"source_ids":invalid}])
        _,no_sources=council.report_schemas([])
        missing={**news,"kind":"unavailable","source_ids":[]}
        self.assertEqual(no_sources(title="보고서",summary="요약",sections=[missing]).sections[0].source_ids,[])
    async def test_reject_unsafe_or_incompatible_model_decisions(self):
        decision = dict(action="BUY", reason="거래량", condition="가격 재점검", counterargument="하락 위험", valid_sessions=1,
                        legs=[dict(kind="entry",trigger="now",price=None,percent=100),
                              dict(kind="stop",trigger="lte",price=95,percent=100)])
        for legs in ([leg for leg in decision['legs'] if leg['kind'] != 'stop'],
                     [*decision['legs'], dict(kind='exit',trigger='now',price=None,percent=100)],
                     [*decision['legs'], dict(kind='add',trigger='lte',price=98,percent=100)]):
            with self.subTest(legs=legs), self.assertRaises(ValueError):
                council.validate_decision({**decision, 'legs':legs}, MARKET)
        with self.assertRaises(ValueError):
            council.validate_decision({**decision, 'action':'SELL'}, MARKET)

    async def test_real_debate_gives_both_sides_each_others_first_position(self):
        calls = []
        async def offline_model(model, role, instruction, context, schema, usage, **kwargs):
            calls.append((role,context))
            usage.append(None)
            if role == 'strategist':
                return dict(action="WAIT", reason="거래량 확인", condition="재평가", counterargument="매수 의견",valid_sessions=1,legs=[])
            if 'opponent' in context:
                return dict(revision="유지",reason="반론 검토",stance="관망")
            if role in ("buyer","seller"):
                return dict(stance="관망",reason="가격 확인",invalidation="변동")
            return dict(view="중립",reason="거래량 확인")
        with patch.dict('os.environ',OPENAI_API_KEY='test'), patch('trader.agents.llm._turn',offline_model):
            result = await council.decide(MARKET,'debate')
        self.assertEqual(result['usage']['calls'],7)
        for role in ('buyer','seller'):
            first, second = [ctx for r,ctx in calls if r == role]
            self.assertNotIn('opponent',first)
            self.assertNotEqual(second['opponent']['role'],role)
        self.assertEqual(calls[-1][0], 'strategist')
        self.assertEqual(len(calls[-1][1]['rebuttals']),2)

    async def test_adk_openai_adapter_sends_strict_schemas_and_expected_models(self):
        import json
        import httpx
        from openai import AsyncOpenAI

        responses = []
        read_limits = []
        def handler(request):
            wire = json.loads(request.content)
            responses.append(wire)
            read_limits.append(request.extensions["timeout"]["read"])
            fmt = wire["text"]["format"]
            self.assertTrue(fmt["strict"])
            schema = fmt["schema"]
            self.assertEqual(set(schema["required"]), set(schema["properties"]))
            for variant in schema.get("$defs", {}).values():
                self.assertEqual(set(variant["required"]), set(variant["properties"]))
                self.assertIs(variant["additionalProperties"],False)
            keys = set(schema["properties"])
            if "valid_sessions" in keys:
                result = dict(action="WAIT", reason="조건 미충족", condition="재평가", counterargument="역추세 위험", valid_sessions=1, legs=[])
            elif "invalidation" in keys:
                result = dict(stance="관망", reason="거래량 확인", invalidation="지지선 이탈")
            elif "revision" in keys:
                result = dict(revision="유지", reason="상대방 의견 검토", stance="관망")
            elif "sections" in keys:
                result = dict(title="리포트",summary="요약",sections=[dict(kind="company",heading="실적",text="공시 확인",source_ids=["S1"])])
            else:
                result = dict(view="중립",reason="제공된 수치 확인")
                if "source_ids" in keys:
                    result["source_ids"] = ["S1"] if "정보분석가" in wire.get("instructions","") else []
            return httpx.Response(200,json={"id":"resp_mock","created_at":12345678,"object":"response",
                "model":wire["model"],"status":"completed","output":[{"id":"msg","type":"message",
                "role":"assistant","status":"completed","content":[{"type":"output_text","text":json.dumps(result,ensure_ascii=False),"annotations":[]}]}],
                "usage":{"input_tokens":12,"output_tokens":8,"total_tokens":20,"output_tokens_details":{"reasoning_tokens":3}}})
        def client():
            return AsyncOpenAI(api_key="test", http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        with patch.dict('os.environ',OPENAI_API_KEY='test',COUNCIL_ANALYST_MODEL='gpt-5-mini',COUNCIL_STRATEGIST_MODEL='gpt-5'), patch('trader.agents.llm.openai_client',client):
            trade = await council.decide(MARKET,"debate")
            report = await council.write_report(MARKET,[dict(id="S1",title="실적",text="분기 실적 공시",url="https://example.com")],"debate",language="en")
        self.assertEqual((trade["usage"]["calls"],report["usage"]["calls"]), (7,4))
        self.assertEqual(read_limits, [60]*6+[90]+[120]*4)
        self.assertTrue(all("in English" in r["instructions"] for r in responses[7:]))
        self.assertTrue(all("한국어" in r["instructions"] for r in responses[:7]))
        self.assertEqual(trade["usage"]["input_tokens"],84)
        self.assertEqual(trade["usage"]["reasoning_tokens"],21)
        self.assertAlmostEqual(trade["usage"]["estimated_usd"],0.000209)
        self.assertAlmostEqual(report["usage"]["estimated_usd"],0.000152)
        self.assertEqual([r["model"] for r in responses].count("gpt-5"),2)
        self.assertFalse(any(r.get("tools") for r in responses))

    async def test_timeout_records_the_role_and_model(self):
        import httpx
        from openai import APITimeoutError
        error = APITimeoutError(request=httpx.Request("POST","https://api.openai.com/v1/responses"))
        with patch.dict("os.environ", OPENAI_API_KEY="fixture",COUNCIL_STRATEGIST_MODEL="gpt-5"), patch("trader.agents.llm._turn",side_effect=error):
            with self.assertRaisesRegex(RuntimeError,"투자전략가.*gpt-5.*시간 초과"):
                await council.decide(MARKET,"single")

    async def test_chair_has_five_real_adk_children(self):
        from google.adk.agents import LlmAgent
        tree = council.build_agent_tree("gpt-5-mini", "gpt-5")
        self.assertIsInstance(tree,LlmAgent)
        self.assertEqual(tree.name,"strategist")
        self.assertEqual({s.name for s in tree.sub_agents},{"technical","flow","information","buyer","seller"})
        self.assertTrue(all(s.parent_agent is tree for s in tree.sub_agents))

    async def test_retired_modes_are_rejected_before_model_calls(self):
        for retired in ("single_demo", "demo", "rules"):
            with self.assertRaises(ValueError):
                await council.decide(MARKET, retired)

    async def test_one_cited_article_cannot_cover_a_separate_uncited_company_claim(self):
        sections = [
            dict(kind="news",heading="뉴스",text="기사에서 확인",source_ids=["S1"]),
            dict(kind="company",heading="재무",text="매출 두 배 증가",source_ids=[]),
        ]
        with self.assertRaisesRegex(ValueError,"출처"):
            council.validate_report_sources(sections, {"S1"})
