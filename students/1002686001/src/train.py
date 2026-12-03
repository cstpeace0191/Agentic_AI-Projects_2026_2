"""B와 C를 학습해서 플레이북을 만들고, 둘 다 끝났을 때만 playbooks.db에 저장한다.

실행: python train.py             (이어서 하기도 같은 명령)
      python train.py --restart   (하던 학습을 버리고 처음부터)
      python train.py --quick     (아주 짧은 시험. playbooks_quick.db에 따로 저장)
      --yes 를 붙이면 시작할 때 묻지 않는다.

학습 중인 내용은 train_work 폴더에만 있고, 웹 화면은 그 폴더를 읽지 않는다.
API 오류가 나면 그 단계는 버리고 멈춘다. 다시 실행하면 마지막으로 끝난 단계부터 이어서 한다.
"""
import argparse
import hashlib
import json
import os
import shutil
import socket
import sys
import time
import uuid
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--quick", action="store_true")
ap.add_argument("--restart", action="store_true")
ap.add_argument("--yes", action="store_true")
ARGS = ap.parse_args()
ROOT = Path(__file__).parent
if ARGS.quick:
    os.environ["PLAYBOOK_DB"] = os.getenv("PLAYBOOK_DB") or str(ROOT / "playbooks_quick.db")

import ace_paper  # noqa: E402
import core  # noqa: E402
import playbook_db  # noqa: E402
from academic_agent.agent import MODEL, STATS  # noqa: E402
from ace_paper import build_b, build_c  # noqa: E402

WORK = Path(os.getenv("TRAIN_WORK") or ROOT / ("train_work_quick" if ARGS.quick else "train_work"))
TRAIN = core.load("train")
if ARGS.quick:
    TRAIN = [q for q in TRAIN if q["type"] == "leave"][:2] + [q for q in TRAIN if q["type"] == "scholarship"][:2]
EPOCHS, ROUNDS, BATCH = (1, 1, 2) if ARGS.quick else (5, 5, 10)
# 이 토큰을 다 쓰면 학습을 끝낸다 (발표 때의 학습과 같은 크기: B 약 701만, C 약 194만)
LIMIT = {"B": int(os.getenv("STOP_B") or "7000000"), "C": int(os.getenv("STOP_C") or "1900000")}
CONFIG = {"model": MODEL, "epochs": EPOCHS, "rounds": ROUNDS, "batch": BATCH, "limit": LIMIT,
          "train": hashlib.sha256(json.dumps(TRAIN, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]}


class TrainError(Exception):
    """학습을 계속하면 안 되는 오류."""


def read(name):
    p = WORK / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def write(name, obj):
    WORK.mkdir(parents=True, exist_ok=True)
    tmp = WORK / (name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, WORK / name)  # 다 쓴 다음에 한 번에 바꾼다


def hide_key(msg):
    key = os.getenv("GOOGLE_API_KEY")
    return msg.replace(key, "***") if key else msg


def check_api_errors():
    bad = [x for x in ace_paper.PARSE_FAIL if x.startswith("LLM 오류")] + ace_paper.EMBED_FAIL
    if bad:
        raise TrainError(hide_key(bad[0])[:300])


def on_solve(r):
    if r["final"].startswith("[오류]"):
        raise TrainError(hide_key(r["final"])[:300])


def train_one(mode, run_id):
    st = read(f"{mode}.json")
    if st and st["run_id"] != run_id:
        raise TrainError(f"{mode}.json이 다른 학습의 파일입니다. --restart 로 처음부터 하세요.")
    if st and st["done"]:
        print(f"[{mode}] 학습이 이미 끝났습니다 (교훈 {len(st['pb']['items'])}개).", flush=True)
        return st
    log = st["log"] if st else []
    STATS["tokens"] = st["tokens"] if st else 0
    if st:
        print(f"[{mode}] {st['step']}단계까지 끝난 곳에서 이어서 합니다.", flush=True)

    def save(step, pb, done=False, ended_by=""):
        write(f"{mode}.json", {"run_id": run_id, "done": done, "ended_by": ended_by, "step": step, "pb": pb,
                               "log": log, "tokens": STATS.get("tokens", 0)})

    def checkpoint(c):
        check_api_errors()  # 이 단계에 API 오류가 있었으면 저장하지 않고 멈춘다
        save(c["step"], c["pb"])
        last[0] = c["step"]

    last = [st["step"] if st else 0]
    kw = {"epochs": EPOCHS, "max_rounds": ROUNDS, "resume": st, "checkpoint": checkpoint, "stop_tokens": LIMIT[mode]}
    pb = build_b(TRAIN, log, **kw) if mode == "B" else build_c(TRAIN, log, batch=BATCH, **kw)
    check_api_errors()
    if not last[0]:
        raise TrainError(f"{mode}가 한 단계도 학습하지 못했습니다.")
    decision = str(log[-1].get("decision", "")) if "base" not in log[-1] else ""
    ended = "token limit" if "토큰 한도" in decision else "no accepted change" if "끝냄" in decision else "all passes done"
    save(last[0], pb.dump(), True, ended)
    print(f"[{mode}] 학습 끝: 교훈 {len(pb.items)}개, 토큰 {STATS.get('tokens', 0):,}", flush=True)
    return read(f"{mode}.json")


def main():
    if not os.getenv("GOOGLE_API_KEY"):
        sys.exit("GOOGLE_API_KEY가 없습니다. .env 파일에 키를 넣고 다시 실행하세요.")
    lock = socket.socket()  # 두 개를 동시에 돌리지 못하게 한다 (프로그램이 꺼지면 저절로 풀린다)
    try:
        lock.bind(("127.0.0.1", 8767))
    except OSError:
        sys.exit("학습이 이미 실행 중입니다.")
    playbook_db.ensure_seed()
    if ARGS.restart and WORK.exists():
        shutil.rmtree(WORK)
    run = read("run.json")
    if run and run["config"] != CONFIG:
        sys.exit("하던 학습과 설정이 다릅니다. 처음부터 하려면 python train.py --restart")
    print("이어서 학습합니다." if run else "새로 학습합니다.")
    if ARGS.quick:
        print("짧은 시험입니다. 결과는 실제 플레이북으로 쓰지 않습니다.")
    else:
        print("처음부터 끝까지 약 1시간 20분, 약 900만 토큰이 듭니다 (비용이 나갈 수 있음).")
    print("중간에 꺼도 지금 쓰는 플레이북은 바뀌지 않고, 다시 켜면 이어서 합니다.")
    if not ARGS.yes and input("시작할까요? (y/n) ").strip().lower() != "y":
        return
    if not run:
        run = {"run_id": uuid.uuid4().hex, "config": CONFIG}
        write("run.json", run)
    os.environ["TOKEN_CAP"] = "0"
    core.ON_SOLVE = on_solve
    try:
        books = {m: train_one(m, run["run_id"]) for m in ("B", "C")}
    except KeyboardInterrupt:
        sys.exit("\n중단했습니다. DB는 바뀌지 않았습니다. 다시 실행하면 이어서 합니다.")
    except TrainError as e:
        sys.exit(f"\n오류로 멈췄습니다. DB는 바뀌지 않았습니다.\n  {e}")
    except Exception as e:  # noqa: BLE001
        sys.exit(f"\n예상하지 못한 오류로 멈췄습니다. DB는 바뀌지 않았습니다.\n  {hide_key(repr(e))[:300]}")
    name = ("짧은 시험 " if ARGS.quick else "새로 학습 ") + time.strftime("%m/%d %H:%M")
    sid = playbook_db.publish(run["run_id"], name, MODEL, {
        m: {"pb": b["pb"], "steps": b["step"], "tokens": b["tokens"], "ended_by": b["ended_by"]} for m, b in books.items()})
    shutil.rmtree(WORK)
    print(f"\n학습이 모두 끝나 DB에 저장했습니다: {sid}번 '{name}' ({playbook_db.DB.name})")
    print("웹 화면을 새로고침하면 고를 수 있습니다. 이 플레이북의 점수는 아직 재지 않았습니다.")


if __name__ == "__main__":
    main()
