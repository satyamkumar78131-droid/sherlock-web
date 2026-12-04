"""Sherlock scan ka ek hissa (chunk) alag process me chalao.

Kyun alag process: ek hi process me poora scan chalane se memory
~100MB per chunk badhti hai aur wapas kam nahi hoti (CPython arena
retention) — 462 sites pe peak ~500MB ho jata hai aur Render ka 512MB
free plan OOM kill kar deta hai. Alag process khatam hote hi OS uski
saari memory wapas le leta hai, isliye server hamesha halka rehta hai.

Usage: python scan_chunk.py <username> <chunk.json> <out.jsonl> <progress.json>
- chunk.json: is hisse ki sites (data.json ka slice)
- out.jsonl: mile hue accounts, ek per line {"site":..., "url":...}
- progress.json: {"checked": n, "found": n} — har 10 sites pe update
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sherlock_project.notify import QueryNotify
from sherlock_project.result import QueryStatus
from sherlock_project.sherlock import sherlock as run_sherlock


def main():
    username, chunk_file, out_file, progress_file = sys.argv[1:5]
    with open(chunk_file, "r", encoding="utf-8") as f:
        site_data = json.load(f)

    state = {"checked": 0, "found": 0}

    def write_progress():
        tmp = progress_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.replace(tmp, progress_file)

    class _Notify(QueryNotify):
        def update(self, result):
            state["checked"] += 1
            if result.status == QueryStatus.CLAIMED:
                state["found"] += 1
                with open(out_file, "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "site": result.site_name,
                        "url": result.site_url_user,
                    }) + "\n")
            if state["checked"] % 10 == 0:
                write_progress()

    run_sherlock(username, site_data, _Notify(), timeout=10)
    write_progress()


if __name__ == "__main__":
    main()
