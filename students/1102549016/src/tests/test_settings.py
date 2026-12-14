from gorilla_adk.config import load_settings
from gorilla_adk.rules import rules_sha256


def test_settings_pin_the_rules_text():
    # If this fails, a prompt changed after the settings were frozen: put the old text back.
    assert load_settings()["rules_sha256"] == rules_sha256()


def test_settings_values():
    s = load_settings()
    assert s["model"] == "gemini-3.1-flash-lite" and s["backup_model"] == "hosted_vllm/qwen3-8b" and s["temperature"] == 0.0
    assert (s["top_k"], s["max_searches"], s["max_retries"], s["repeats"]) == (3, 5, 1, 3)
