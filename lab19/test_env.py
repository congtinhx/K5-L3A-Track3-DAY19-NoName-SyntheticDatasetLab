"""python test_env.py  — sanity: task tái lập theo seed, lời giải tham chiếu luôn PASS."""
import json

from env import ScheduleEnv, make_task
from verifier import verify

n = 0
for seed in range(1, 201):
    t = make_task(seed)
    assert make_task(seed) == t, "cùng seed phải ra cùng task"
    assert verify(t, json.dumps(t["reference"])).passed, seed
    env = ScheduleEnv()
    env.reset(seed)
    assert env.step(json.dumps(t["reference"]))["reward"] == 1.0
    n += 1
print(f"OK: {n} task, tái lập theo seed, lời giải tham chiếu đều PASS")
