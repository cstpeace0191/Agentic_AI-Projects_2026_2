import pytest

from gorilla_adk.models import _read_key

FAKE = "not-a-real-key-0123456789"   # must not look like a real key (the class repo scans for key patterns)


def test_one_line_with_just_the_key(tmp_path):
    f = tmp_path / "k"
    f.write_text(FAKE + "\n")
    assert _read_key(f) == FAKE


def test_export_line(tmp_path):
    f = tmp_path / "k"
    f.write_text(f'export GOOGLE_API_KEY="{FAKE}"\n')
    assert _read_key(f) == FAKE


def test_label_line_then_key(tmp_path):
    f = tmp_path / "k"
    f.write_text(f"gemini key\n{FAKE}\n")
    assert _read_key(f) == FAKE


def test_three_lines_raise_without_leaking_the_key(tmp_path):
    f = tmp_path / "k"
    f.write_text(f"one\n{FAKE}\nthree\n")
    with pytest.raises(RuntimeError) as e:
        _read_key(f)
    assert FAKE not in str(e.value)


def test_backup_model_uses_the_gemini_structured_answer_route(monkeypatch):
    pytest.importorskip("litellm")
    from gorilla_adk.models import make_model
    monkeypatch.delenv("VLLM_API_BASE", raising=False)
    m = make_model("hosted_vllm/qwen3-8b")
    assert m.capabilities.output_schema_and_tools is False
    assert m._additional_args["api_base"] == "http://127.0.0.1:8001/v1"
    assert m._additional_args["max_tokens"] == 2048
