"""Launch the stock ADK Web chat and the project's live review chart together."""
import argparse
from pathlib import Path

import uvicorn
from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from google.adk.cli.fast_api import get_fast_api_app
from starlette.routing import Route


async def review_home(request: Request):
    query = request.url.query
    return RedirectResponse("/review/" + (f"?{query}" if query else ""))


def create_app(port=8000):
    package = Path(__file__).resolve().parent
    app = get_fast_api_app(agents_dir=str(package.parent), web=True, bind_host="127.0.0.1", port=port)
    # Match the presentation landing page before ADK's built-in "/" redirect.
    app.router.routes.insert(0, Route("/", review_home, name="review_home"))
    app.mount("/review", StaticFiles(directory=package / "review_ui", html=True), name="review")
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    port = parser.parse_args().port
    print(f"실시간 검토 차트  http://127.0.0.1:{port}/review/", flush=True)
    uvicorn.run(create_app(port), host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
