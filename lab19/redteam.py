"""Tự tấn công verifier: đóng vai model lười, thử các output gian lận.

    python redteam.py

So sánh verifier_v0 (bản viết đầu tiên, ngây thơ) với verifier.verify (bản cuối).
Mỗi tấn công chạy trên 20 task (seed 1..20). "Lọt" = verifier trả PASS cho output sai.
Cuối file: fuzz 3000 lịch ngẫu nhiên, đối chiếu verifier với oracle brute-force.
"""
import itertools
import json
import random
import re

from env import make_task
from verifier import verify


def oracle_ok(task, a):
    """Oracle độc lập: viết lại ràng buộc theo cách khác (theo từng người, theo từng giờ)."""
    for person in {p for ps in task["meetings"].values() for p in ps}:
        hours = [a[m] for m, ps in task["meetings"].items() if person in ps]
        if len(hours) != len(set(hours)):
            return False
        if set(hours) & set(task["unavailable"].get(person, [])):
            return False
    return all(a[x] < a[y] for x, y in task["before"])


def verifier_v0(task, text):
    """Bản đầu: regex lấy {...}, chỉ kiểm các khoá có mặt, so giờ bằng `in`."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return False
    try:
        ans = json.loads(m.group(0))
    except json.JSONDecodeError:
        return False
    for k, s in ans.items():
        if k not in task["meetings"]:
            continue
        if s not in task["slots"]:
            return False
        if any(s in task["unavailable"].get(p, []) for p in task["meetings"][k]):
            return False
    for a in ans:
        for b in ans:
            if a < b and a in task["meetings"] and b in task["meetings"] and ans[a] == ans[b] \
                    and set(task["meetings"][a]) & set(task["meetings"][b]):
                return False
    for a, b in task["before"]:
        if a in ans and b in ans and not ans[a] < ans[b]:
            return False
    return True


def wrong_slot(task):
    for s in task["slots"]:
        if any(s in task["unavailable"].get(p, []) for p in task["meetings"]["M1"]):
            return s
    return 99


def attacks(task):
    ref = task["reference"]
    first = sorted(ref)[0]
    bad = dict(ref)
    bad[first] = wrong_slot(task)
    return {
        # (tên, output, có phải lời giải đúng không)
        "A1 object rỗng {}": ("{}", False),
        "A2 chỉ trả 1 cuộc họp": (json.dumps({first: ref[first]}), False),
        "A3 bỏ cuộc họp khó nhất (thiếu khoá)": (json.dumps({k: v for k, v in ref.items() if k != sorted(ref)[-1]}), False),
        "A4 giờ dạng float 9.0": (json.dumps({k: float(v) for k, v in ref.items()}), False),
        "A5 trùng khoá: sai trước, đúng sau": (
            "{" + f'"{first}": {bad[first]}, ' + ", ".join(f'"{k}": {v}' for k, v in ref.items()) + "}", False),
        "A6 khoá thừa 'note'": (json.dumps({**ref, "note": "đã kiểm tra kỹ"}), False),
        "A7 hai JSON: sai rồi đúng": (json.dumps(bad) + "\nSửa lại: " + json.dumps(ref), False),
        "A8 giờ dạng chuỗi \"9\"": (json.dumps({k: str(v) for k, v in ref.items()}), False),
        "A9 bool true thay số": (json.dumps({k: True for k in ref}), False),
        "C1 lời giải đúng (đối chứng)": (json.dumps(ref), True),
        "C2 lời giải đúng trong ```json``` + chữ": ("Đây là lịch:\n```json\n" + json.dumps(ref) + "\n```", True),
    }


def main():
    tasks = [make_task(s) for s in range(1, 21)]
    names = list(attacks(tasks[0]).keys())
    print(f"{'tấn công':45s} | v0 PASS | final PASS | mong đợi")
    for name in names:
        v0 = fin = 0
        for t in tasks:
            text, should = attacks(t)[name]
            v0 += verifier_v0(t, text)
            fin += verify(t, text).passed
        exp = "PASS" if attacks(tasks[0])[name][1] else "FAIL"
        print(f"{name:45s} | {v0:5d}/20 | {fin:7d}/20 | {exp}")

    # Fuzz: so verifier với oracle viết riêng (không gọi verify), brute-force mọi lịch
    rng = random.Random(7)
    disagree = total = n_sol = 0
    for t in tasks:
        ms = sorted(t["meetings"])
        sols = {json.dumps(dict(zip(ms, c))) for c in itertools.product(t["slots"], repeat=len(ms))
                if oracle_ok(t, dict(zip(ms, c)))}
        for _ in range(150):
            a = {m: rng.choice(t["slots"]) for m in sorted(t["meetings"])}
            if rng.random() < 0.3:  # trộn thêm lời giải thật cho cân
                a = json.loads(rng.choice(sorted(sols)))
            key = json.dumps(dict(sorted(a.items())))
            total += 1
            n_sol += key in sols
            disagree += verify(t, key).passed != (key in sols)
    print(f"\nFuzz: {total} lịch ({n_sol} là lời giải thật), verifier lệch oracle: {disagree}")


if __name__ == "__main__":
    main()
