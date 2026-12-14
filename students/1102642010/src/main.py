"""LitePersonal entry point.

    python main.py                       start the web app at http://localhost:8000
    python main.py evaluate --cases 10   or any other command of the CLI (evaluate, report, check, chat, serve)
"""

import sys

from litepersonal.cli import main

if __name__ == "__main__":
    main(sys.argv[1:] or ["serve", "--host", "127.0.0.1", "--port", "8000"])
