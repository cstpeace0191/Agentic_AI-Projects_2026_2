"""Download the BFCL files used in this project from Hugging Face.

    python -m gst.fetch_bfcl --out data/bfcl

Source: https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard
(Apache-2.0). If a download fails, download the same files by hand from that page and
put them in data/bfcl/ and data/bfcl/possible_answer/.
"""

from __future__ import annotations

import argparse
import urllib.error
import urllib.request
from pathlib import Path

from .data import CATEGORIES, IRRELEVANCE

BASE = "https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard/resolve/main/"


def download(url: str, dest: Path) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            dest.write_bytes(resp.read())
        return True
    except urllib.error.HTTPError as exc:
        print(f"  {exc.code} {url}")
        return False


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="data/bfcl")
    p.add_argument("--prefix", default="BFCL_v3", help="file name prefix on Hugging Face")
    p.add_argument("--categories", nargs="+", default=CATEGORIES)
    args = p.parse_args(argv)

    out = Path(args.out)
    (out / "possible_answer").mkdir(parents=True, exist_ok=True)
    for category in args.categories:
        name = f"{args.prefix}_{category}.json"
        ok = download(BASE + name, out / name)
        print(f"{'ok ' if ok else 'ERR'} {name}")
        if category not in IRRELEVANCE:
            ok = download(BASE + "possible_answer/" + name, out / "possible_answer" / name)
            print(f"{'ok ' if ok else 'ERR'} possible_answer/{name}")


if __name__ == "__main__":
    main()
