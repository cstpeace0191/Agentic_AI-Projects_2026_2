#!/usr/bin/env python3
"""Install Ticklab's dependencies in a private environment and start the dashboard."""
import os
from pathlib import Path
import subprocess
import sys


def main():
    if sys.version_info < (3, 11):
        raise SystemExit("Ticklab requires Python 3.11 or newer. Python 3.12 is recommended.")

    source = Path(__file__).resolve().parents[1] / "src"
    os.chdir(source)
    environment = source / ".venv"
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)
    subprocess.run([str(python), "-m", "pip", "--disable-pip-version-check",
                    "install", "-r", "requirements.txt"], check=True)
    print("Open the local URL printed by the server. Select Sample data to try Ticklab without Toss keys.", flush=True)
    os.execv(str(python), [str(python), "main.py"])


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
