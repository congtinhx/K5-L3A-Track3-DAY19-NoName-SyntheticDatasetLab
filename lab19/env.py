"""Environment: xếp lịch họp có ràng buộc (meeting scheduling).

Bốn phần của một environment:
  reset(seed)  -> sinh task + state đầu. Cùng seed -> cùng task.
  actions      -> model chỉ có một hành động: submit(text) = nộp lịch dạng JSON.
  step(action) -> ghi nhận câu trả lời, gọi verifier, trả reward 1/0 + lý do.
  verify       -> verifier.py (code, không phải cảm giác).
"""
import itertools
import json
import random

from verifier import verify

PEOPLE = ["An", "Binh", "Chi", "Dung", "Ha", "Khoa"]


def _all_solutions(task):
    """Brute force mọi lịch hợp lệ (dùng làm lời giải tham chiếu và oracle)."""
    meetings = sorted(task["meetings"])
    sols = []
    for combo in itertools.product(task["slots"], repeat=len(meetings)):
        a = dict(zip(meetings, combo))
        if verify(task, json.dumps(a)).passed:
            sols.append(a)
    return sols


def make_task(seed):
    rng = random.Random(seed)
    while True:
        n_meet = rng.randint(4, 6)
        n_slots = rng.randint(3, 5)
        slots = list(range(8, 8 + n_slots))  # giờ bắt đầu, mỗi cuộc họp dài 1 giờ
        meetings = {
            f"M{i+1}": sorted(rng.sample(PEOPLE, rng.randint(2, 3)))
            for i in range(n_meet)
        }
        unavailable = {}
        for p in PEOPLE:
            k = rng.choice([0, 0, 1, 1, 2])
            if k:
                unavailable[p] = sorted(rng.sample(slots, k))
        names = sorted(meetings)
        before = []
        for _ in range(rng.randint(1, 3)):
            a, b = rng.sample(names, 2)
            if [b, a] not in before and [a, b] not in before:
                before.append([a, b])
        task = {
            "seed": seed,
            "slots": slots,
            "meetings": meetings,
            "unavailable": unavailable,
            "before": before,
        }
        sols = _all_solutions(task)
        if sols:  # chỉ giữ task giải được (đã kiểm bằng brute force)
            task["n_solutions"] = len(sols)
            task["reference"] = sols[0]
            task["id"] = f"sched-{seed}"
            task["prompt"] = render_prompt(task)
            return task


def render_prompt(task):
    lines = [
        "Hãy xếp lịch cho các cuộc họp sau. Mỗi cuộc họp dài đúng 1 giờ.",
        "Giờ bắt đầu được phép: " + ", ".join(f"{s}h" for s in task["slots"]) + ".",
        "",
        "Cuộc họp và người tham dự:",
    ]
    for m in sorted(task["meetings"]):
        lines.append(f"- {m}: " + ", ".join(task["meetings"][m]))
    lines += ["", "Ràng buộc:",
              "- Một người không thể dự hai cuộc họp cùng giờ."]
    for p, ss in sorted(task["unavailable"].items()):
        lines.append(f"- {p} bận lúc " + ", ".join(f"{s}h" for s in ss) + ".")
    for a, b in task["before"]:
        lines.append(f"- {a} phải diễn ra trước {b} (giờ của {a} nhỏ hơn giờ của {b}).")
    lines += ["",
              'Chỉ trả lời bằng MỘT object JSON, khoá là tên cuộc họp, giá trị là giờ bắt đầu (số nguyên). '
              'Ví dụ: {"M1": 8, "M2": 9}']
    return "\n".join(lines)


class ScheduleEnv:
    actions = ["submit(text)"]

    def reset(self, seed):
        self.task = make_task(seed)
        self.answer = None
        self.done = False
        self.trajectory = [{"event": "reset", "seed": seed}]
        return self.task["prompt"]

    def step(self, text):
        if self.done:
            raise RuntimeError("episode đã kết thúc, gọi reset()")
        self.answer = text
        self.done = True
        v = verify(self.task, text)
        self.trajectory.append({"event": "submit", "text": text,
                                "verdict": "PASS" if v.passed else "FAIL", "reason": v.reason})
        return {"observation": v.reason, "reward": 1.0 if v.passed else 0.0,
                "done": True, "passed": v.passed, "reason": v.reason}
