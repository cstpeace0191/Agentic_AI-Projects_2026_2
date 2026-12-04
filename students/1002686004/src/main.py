"""WorkMem entry point.

Loads src/.env (if present) into the environment, then starts one of:

    python main.py          Streamlit web app (default)
    python main.py cli      interactive terminal client
    python main.py bench    benchmark: uniform v0 policy vs learned policies
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_env(path: Path) -> None:
    """Minimal .env reader (KEY=VALUE per line); real environment variables win."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> None:
    load_env(HERE / ".env")
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "app"
    sys.path.insert(0, str(HERE))

    if mode == "cli":
        import cli
        cli.main()
    elif mode == "bench":
        import eval_bench
        eval_bench.main()
    elif mode == "app":
        raise SystemExit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(HERE / "app.py")], cwd=HERE))
    else:
        raise SystemExit(f"Unknown mode '{mode}'. Use: python main.py [app|cli|bench]")


if __name__ == "__main__":
    main()
