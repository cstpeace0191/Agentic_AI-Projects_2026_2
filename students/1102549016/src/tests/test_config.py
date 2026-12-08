from gorilla_adk.config import load_settings, model_name


def test_model_name_explicit():
    s = load_settings()
    assert model_name(False) == s["model"] and model_name(True) == s["backup_model"]


def test_model_name_from_env(monkeypatch):
    s = load_settings()
    monkeypatch.delenv("GORILLA_BACKUP", raising=False)
    assert model_name() == s["model"]
    monkeypatch.setenv("GORILLA_BACKUP", "1")
    assert model_name() == s["backup_model"]
    assert model_name(False) == s["model"]   # an explicit value wins over the environment
    monkeypatch.setenv("GORILLA_BACKUP", "0")
    assert model_name() == s["model"]
