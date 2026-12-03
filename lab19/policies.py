"""Policy = thứ sinh câu trả lời trong environment.

- GreedyRandomPolicy: baseline KHÔNG phải LLM. Xếp từng cuộc họp theo thứ tự ngẫu nhiên,
  tránh giờ bận và trùng người với các cuộc đã xếp, nhưng KHÔNG nhìn ràng buộc trước/sau
  và không quay lui. Vì vậy nó lúc đúng lúc sai — đủ để thử toàn bộ pipeline lọc.
- LLMPolicy: gọi một endpoint OpenAI-compatible (Ollama, LM Studio, vLLM, free-tier API).
  Chỉ dùng thư viện chuẩn. CHƯA được chạy trong bài nộp này (xem README).
"""
import json
import os
import random
import urllib.request


class GreedyRandomPolicy:
    name = "greedy-random-v1 (baseline, không phải LLM)"

    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    def act(self, task, prompt=None):
        meetings = task["meetings"]
        order = sorted(meetings)
        self.rng.shuffle(order)
        assign = {}
        for m in order:
            ok = []
            for s in task["slots"]:
                if any(s in task["unavailable"].get(p, []) for p in meetings[m]):
                    continue
                if any(assign[o] == s and set(meetings[o]) & set(meetings[m]) for o in assign):
                    continue
                ok.append(s)
            assign[m] = self.rng.choice(ok if ok else task["slots"])
        return json.dumps(dict(sorted(assign.items())))


class LLMPolicy:
    def __init__(self, model=None, base_url=None, api_key=None, temperature=0.8):
        self.model = model or os.environ.get("LLM_MODEL", "qwen2.5:1.5b")
        self.base_url = (base_url or os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")).rstrip("/")
        self.api_key = api_key or os.environ.get("LLM_API_KEY", "ollama")
        self.temperature = temperature
        self.name = f"llm:{self.model}@T={temperature}"

    def act(self, task, prompt):
        body = json.dumps({
            "model": self.model,
            "temperature": self.temperature,
            "messages": [{"role": "user", "content": prompt}],
        }).encode()
        req = urllib.request.Request(
            self.base_url + "/chat/completions", data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)["choices"][0]["message"]["content"]
