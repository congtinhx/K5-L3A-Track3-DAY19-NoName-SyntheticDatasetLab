"""Đếm lại độc lập từ all_runs.jsonl và CHẤM LẠI từng output bằng verifier.

    python recount.py data

Không tin cột verdict đã lưu: sinh lại task từ seed, chấm lại, so sánh, rồi đếm.
"""
import collections
import json
import sys

from env import make_task
from verifier import verify, extract_json_objects

d = sys.argv[1] if len(sys.argv) > 1 else "data"
runs = [json.loads(l) for l in open(f"{d}/all_runs.jsonl", encoding="utf-8")]
tasks, mismatch = {}, 0
per_task = collections.defaultdict(list)
uniq = collections.defaultdict(set)
for r in runs:
    t = tasks.setdefault(r["seed"], make_task(r["seed"]))
    ok = verify(t, r["output"]).passed
    mismatch += ok != (r["verdict"] == "PASS")
    per_task[r["task_id"]].append(ok)
    if ok:
        uniq[r["task_id"]].add(json.dumps(dict(sorted(extract_json_objects(r["output"])[0].items()))))

kept = sum(1 for _ in open(f"{d}/kept.jsonl", encoding="utf-8"))
n_pass = sum(sum(v) for v in per_task.values())
print(f"runs={len(runs)} pass={n_pass} fail={len(runs)-n_pass} pass_rate={n_pass/len(runs):.4f}")
print(f"tasks={len(per_task)} all_pass={sum(all(v) for v in per_task.values())} "
      f"all_fail={sum(not any(v) for v in per_task.values())} "
      f"mixed={sum(any(v) and not all(v) for v in per_task.values())}")
print(f"unique_pass_recounted={sum(len(s) for s in uniq.values())} kept.jsonl_lines={kept}")
print(f"verdict_mismatch_on_regrade={mismatch}")
