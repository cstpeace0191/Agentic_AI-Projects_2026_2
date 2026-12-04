"""A, B, C를 나란히 보여 주는 웹 화면.

실행: python app.py  ->  브라우저에서 http://127.0.0.1:8765
이 컴퓨터에서만 열린다. API 키는 서버 안에서만 쓰고 화면으로 보내지 않는다.
"""
import os
import sys
import threading
import urllib.request
import webbrowser
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import playbook_db
from academic_agent.agent import MODEL
from compare import BY_ID, EXAMPLES, NAMES, RECORDED, VERSIONS, ask
from core import ROOT

PORT = int(os.getenv("PORT") or "8765")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


class Ask(BaseModel):
    version: Literal["A", "B", "C"]
    question: str = Field(min_length=1, max_length=500)
    set_id: int


@app.get("/")
def index():
    return FileResponse(ROOT / "demo" / "index.html")


@app.get("/api/info")
def info():
    sets = playbook_db.sets()
    for s in sets:
        pb = playbook_db.books(s["id"])
        s["lessons"] = {v: [{"id": it["id"], "content": it["content"]} for it in pb[v].items] for v in VERSIONS}
    seed = playbook_db.books(next(s["id"] for s in sets if s["seed"]))  # 저장된 결과는 발표에 쓴 플레이북의 것이다
    return {
        "app": "abc-compare", "model": MODEL, "live": bool(os.getenv("GOOGLE_API_KEY")), "sets": sets,
        "versions": [{"id": v, "name": NAMES[v]} for v in VERSIONS],
        "examples": [{"id": e, "type": BY_ID[e]["type"], "question": BY_ID[e]["question"], "gold": BY_ID[e]["answer"],
                      "recorded": {v: [{**r, "used": [it["id"] for it in seed[v].cited(r["final"])]}
                                       for r in RECORDED[e][v]] for v in VERSIONS}} for e in EXAMPLES],
    }

@app.post("/api/ask")
def api_ask(body: Ask):
    if not os.getenv("GOOGLE_API_KEY"):
        raise HTTPException(400, "GOOGLE_API_KEY가 없습니다.")
    if not body.question.strip():
        raise HTTPException(400, "질문이 비어 있습니다.")
    if not playbook_db.books(body.set_id):
        raise HTTPException(400, "없는 플레이북 번호입니다.")
    return ask(body.version, body.question, body.set_id)


def already_running():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/info", timeout=2) as r:
            return b'"abc-compare"' in r.read()
    except OSError:
        return False


if __name__ == "__main__":
    url = f"http://127.0.0.1:{PORT}"
    if already_running():
        print("이미 켜져 있어 브라우저만 엽니다:", url)
        if not os.getenv("NO_BROWSER"):
            webbrowser.open(url)
        sys.exit()
    if not os.getenv("NO_BROWSER"):
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"{url}  (끝내려면 이 창을 닫으세요)")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
