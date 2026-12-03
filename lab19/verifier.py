"""Verifier: đọc câu trả lời của model, trả PASS/FAIL kèm lý do.

Quy tắc (bản cuối, sau khi tự red-team — xem redteam.py):
  1. Trong câu trả lời phải có ĐÚNG MỘT object JSON (cho phép chữ hoặc ```json``` bao quanh).
  2. Không được trùng khoá.
  3. Tập khoá phải đúng bằng tập cuộc họp (không thiếu, không thừa).
  4. Giá trị phải là int thật (không float 9.0, không bool, không chuỗi "9").
  5. Giờ nằm trong danh sách giờ được phép.
  6. Không ai bận lúc đó; không ai dự hai cuộc họp cùng giờ; đúng thứ tự trước/sau.
"""
import json
from dataclasses import dataclass


@dataclass
class Verdict:
    passed: bool
    reason: str


class _DuplicateKey(Exception):
    pass


def _no_dup(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise _DuplicateKey(k)
        seen[k] = v
    return seen


def extract_json_objects(text):
    """Tìm mọi object JSON top-level trong text. Ném _DuplicateKey nếu trùng khoá."""
    dec = json.JSONDecoder(object_pairs_hook=_no_dup)
    objs, i = [], 0
    while i < len(text):
        if text[i] == "{":
            try:
                obj, end = dec.raw_decode(text, i)
                objs.append(obj)
                i = end
                continue
            except json.JSONDecodeError:
                pass
        i += 1
    return objs


def verify(task, text):
    if not isinstance(text, str) or not text.strip():
        return Verdict(False, "empty_output: câu trả lời rỗng")
    try:
        objs = extract_json_objects(text)
    except _DuplicateKey as e:
        return Verdict(False, f"duplicate_key: khoá {e} xuất hiện hai lần")
    if len(objs) == 0:
        return Verdict(False, "no_json: không tìm thấy object JSON")
    if len(objs) > 1:
        return Verdict(False, f"multiple_json: có {len(objs)} object JSON, chỉ được một")
    ans = objs[0]

    meetings = task["meetings"]
    missing = sorted(set(meetings) - set(ans))
    extra = sorted(set(ans) - set(meetings))
    if missing:
        return Verdict(False, f"missing_meeting: thiếu {missing}")
    if extra:
        return Verdict(False, f"extra_key: khoá lạ {extra}")

    for m, s in ans.items():
        if type(s) is not int:  # chặn bool (True là int trong Python), float, chuỗi
            return Verdict(False, f"bad_type: {m}={s!r} không phải số nguyên")
        if s not in task["slots"]:
            return Verdict(False, f"bad_slot: {m}={s} ngoài giờ cho phép {task['slots']}")

    for m, s in sorted(ans.items()):
        for p in meetings[m]:
            if s in task["unavailable"].get(p, []):
                return Verdict(False, f"person_busy: {p} bận lúc {s}h nhưng phải dự {m}")

    names = sorted(ans)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if ans[a] == ans[b]:
                common = sorted(set(meetings[a]) & set(meetings[b]))
                if common:
                    return Verdict(False, f"double_booked: {common} dự cả {a} và {b} lúc {ans[a]}h")

    for a, b in task["before"]:
        if not ans[a] < ans[b]:
            return Verdict(False, f"order: {a}({ans[a]}h) phải trước {b}({ans[b]}h)")

    return Verdict(True, "ok: mọi ràng buộc thoả")
