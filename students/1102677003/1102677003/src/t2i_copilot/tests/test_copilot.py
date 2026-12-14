import json

import pytest

from t2i_copilot.analyze import paired_gain, summarise
from t2i_copilot.config import Config
from t2i_copilot.copilot import CONDITIONS, T2ICopilot
from t2i_copilot.data import load_prompts, stratified_sample

from .fakes import FakeLLM


def cfg(**kw):
    c = Config()
    c.score_threshold, c.max_rounds = 8.0, 3
    for k, v in kw.items():
        setattr(c, k, v)
    return c


def test_direct_makes_exactly_one_image_and_no_llm_calls():
    llm = FakeLLM()
    res = T2ICopilot(llm, cfg()).run("a mustang", "direct")
    assert llm.calls == ["generate_image"]
    assert res.usage["image_calls"] == 1 and res.report is None


def test_full_loop_stops_when_threshold_passes_and_uses_edit():
    llm = FakeLLM(scores=(6.0, 9.0))
    res = T2ICopilot(llm, cfg()).run("a mustang", "full")
    assert res.stop_reason == "threshold_passed"
    assert [r.action for r in res.rounds] == ["generate", "edit"]
    assert res.final_round == 2


def test_round_cap_is_enforced():
    llm = FakeLLM(scores=(5.0, 5.5, 6.0, 9.9))
    res = T2ICopilot(llm, cfg(max_rounds=3)).run("p", "full")
    assert len(res.rounds) == 3 and res.stop_reason == "max_rounds"


def test_best_image_is_returned_not_last():
    llm = FakeLLM(scores=(7.0, 5.0, 6.0))
    res = T2ICopilot(llm, cfg()).run("p", "full")
    assert res.final_round == 1


def test_no_interp_skips_interpreter():
    llm = FakeLLM(scores=(9.0,))
    T2ICopilot(llm, cfg()).run("p", "no_interp")
    assert "interpreter" not in llm.calls


def test_no_loop_has_one_round_and_no_evaluator():
    llm = FakeLLM()
    res = T2ICopilot(llm, cfg()).run("p", "no_loop")
    assert len(res.rounds) == 1 and "evaluator" not in llm.calls


def test_no_edit_forces_regeneration():
    llm = FakeLLM(scores=(6.0, 9.0), engine_action="edit")
    res = T2ICopilot(llm, cfg()).run("p", "no_edit")
    assert "edit_image" not in llm.calls
    assert [r.action for r in res.rounds] == ["generate", "generate"]


def test_hitl_answer_goes_into_prompt():
    llm = FakeLLM(scores=(9.0,), ambiguous=True)
    asked = {}

    def human(report):
        asked["q"] = report.ambiguities[0].question
        return {"Horse or car?": "car"}

    res = T2ICopilot(llm, cfg(), human_fn=human).run("Mustang", "hitl")
    assert asked["q"] == "Horse or car?"
    assert "car" in res.report["refined_prompt"]


def test_cost_aware_stops_when_gain_is_within_noise():
    llm = FakeLLM(scores=(7.0, 7.1, 9.5))
    res = T2ICopilot(llm, cfg(noise_delta=0.3)).run("p", "cost_aware")
    assert res.stop_reason == "gain_not_worth_cost"
    assert res.final_round == 1 and len(res.rounds) == 2 and res.rounds[1].accepted is False


def test_cost_aware_keeps_a_large_gain():
    llm = FakeLLM(scores=(5.0, 9.0), tokens=10)
    res = T2ICopilot(llm, cfg(noise_delta=0.3, beta0=5.0)).run("p", "cost_aware")
    assert res.stop_reason == "threshold_passed" and res.final_round == 2


def test_unknown_condition_rejected():
    with pytest.raises(ValueError):
        T2ICopilot(FakeLLM(), cfg()).run("p", "bogus")


def test_records_are_json_serialisable():
    for cond in CONDITIONS:
        res = T2ICopilot(FakeLLM(), cfg(), human_fn=lambda r: {}).run("p", cond)
        json.dumps(res.to_record())


def test_load_prompts_csv_and_sampling(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("id,prompt,category\n1,a cat,basic\n2,two dogs,basic\n3,a red cube left of a ball,advanced\n"
                 "4,three birds,advanced\n", encoding="utf-8")
    items = load_prompts(f)
    assert [i.id for i in items] == ["1", "2", "3", "4"]
    s = stratified_sample(items, 2, seed=1)
    assert sorted(i.category for i in s) == ["advanced", "basic"]


def test_paired_gain_and_summary():
    g, lo, hi, n = paired_gain({"a": 0.5, "b": 0.5}, {"a": 0.6, "b": 0.55})
    assert n == 2 and abs(g - 15.0) < 1e-9 and lo <= g <= hi
    recs = [
        {"id": "a", "condition": "direct", "vqascore": 0.5, "n_rounds": 1, "usage": {"total_tokens": 1, "image_calls": 1, "seconds": 1}},
        {"id": "a", "condition": "full", "vqascore": 0.6, "n_rounds": 2, "usage": {"total_tokens": 9, "image_calls": 2, "seconds": 3}},
        {"id": "b", "condition": "full", "error": "x"},
    ]
    rows = summarise(recs)
    full = [r for r in rows if r["condition"] == "full"][0]
    assert full["errors"] == 1 and full["gain_vs_C0_%"] == 20.0
