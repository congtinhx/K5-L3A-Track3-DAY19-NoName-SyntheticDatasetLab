"""Sinh -> chấm -> lọc.

    python generate.py                         # baseline, 50 task x 8 lượt (bản đã nộp)
    python generate.py --policy llm --n-tasks 10 --k 4 --out data_llm   # LLM qua Ollama/API

Ghi ra thư mục --out:
  all_runs.jsonl   mọi lượt chạy (output, PASS/FAIL, lý do)  <- nguồn sự thật để đếm lại
  kept.jsonl       dataset SFT: lượt PASS, đã khử trùng lặp trong cùng task
  rejected.jsonl   mọi lượt FAIL kèm lý do
  pairs.jsonl      cặp (chosen=PASS, rejected=FAIL) cùng task, cho DPO
  stats.json       số liệu tổng hợp
"""
import argparse
import collections
import json
import os
import random

from env import ScheduleEnv
from policies import GreedyRandomPolicy, LLMPolicy


def canon(text, task):
    """Khoá khử trùng lặp: lịch đã chuẩn hoá (chỉ dùng cho mẫu PASS)."""
    from verifier import extract_json_objects
    obj = extract_json_objects(text)[0]
    return json.dumps(dict(sorted(obj.items())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", choices=["greedy", "llm"], default="greedy")
    ap.add_argument("--n-tasks", type=int, default=50)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--seed-start", type=int, default=1000)
    ap.add_argument("--policy-seed", type=int, default=42)
    ap.add_argument("--out", default="data")
    args = ap.parse_args()

    policy = GreedyRandomPolicy(args.policy_seed) if args.policy == "greedy" else LLMPolicy()
    os.makedirs(args.out, exist_ok=True)
    env = ScheduleEnv()
    runs, kept, rejected, pairs = [], [], [], []
    errors = 0

    for seed in range(args.seed_start, args.seed_start + args.n_tasks):
        task_runs = []
        for r in range(args.k):
            prompt = env.reset(seed)
            task = env.task
            try:
                text = policy.act(task, prompt)
            except Exception as e:  # lỗi gọi model: ghi lại, không tính là FAIL của model
                errors += 1
                print(f"[error] {task['id']} run {r}: {e}")
                continue
            res = env.step(text)
            rec = {"task_id": task["id"], "seed": seed, "run": r, "policy": policy.name,
                   "prompt": prompt, "output": text,
                   "verdict": "PASS" if res["passed"] else "FAIL", "reason": res["reason"]}
            runs.append(rec)
            task_runs.append(rec)

        seen = set()
        for rec in task_runs:
            if rec["verdict"] == "PASS":
                key = canon(rec["output"], env.task)
                if key in seen:
                    continue
                seen.add(key)
                kept.append({"task_id": rec["task_id"], "prompt": rec["prompt"], "response": key})
            else:
                rejected.append(rec)
        p_ok = [x for x in task_runs if x["verdict"] == "PASS"]
        p_bad = [x for x in task_runs if x["verdict"] == "FAIL"]
        if p_ok and p_bad:
            pairs.append({"task_id": p_ok[0]["task_id"], "prompt": p_ok[0]["prompt"],
                          "chosen": p_ok[0]["output"], "rejected": p_bad[0]["output"],
                          "rejected_reason": p_bad[0]["reason"]})

    def dump(name, rows):
        with open(os.path.join(args.out, name), "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    dump("all_runs.jsonl", runs)
    dump("kept.jsonl", kept)
    dump("rejected.jsonl", rejected)
    dump("pairs.jsonl", pairs)

    stats = summarize(runs, args.k)
    stats.update({"policy": policy.name, "seed_start": args.seed_start, "n_tasks_requested": args.n_tasks,
                  "kept_unique": len(kept), "dpo_pairs": len(pairs), "call_errors": errors})
    with open(os.path.join(args.out, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False, indent=2))


def summarize(runs, k):
    by_task = collections.defaultdict(list)
    for r in runs:
        by_task[r["task_id"]].append(r["verdict"] == "PASS")
    n_pass = sum(r["verdict"] == "PASS" for r in runs)
    p = n_pass / len(runs) if runs else 0.0
    reasons = collections.Counter(r["reason"].split(":")[0] for r in runs if r["verdict"] == "FAIL")
    return {
        "k_runs_per_task": k,
        "tasks": len(by_task),
        "runs_total": len(runs),
        "runs_pass": n_pass,
        "runs_fail": len(runs) - n_pass,
        "pass_rate": round(p, 4),
        "tasks_all_pass": sum(all(v) for v in by_task.values()),
        "tasks_all_fail": sum(not any(v) for v in by_task.values()),
        "tasks_mixed": sum(any(v) and not all(v) for v in by_task.values()),
        "mixed_expected_by_formula_1-p^k-(1-p)^k": round(1 - p ** k - (1 - p) ** k, 4),
        "fail_reasons": dict(reasons.most_common()),
    }


if __name__ == "__main__":
    main()
