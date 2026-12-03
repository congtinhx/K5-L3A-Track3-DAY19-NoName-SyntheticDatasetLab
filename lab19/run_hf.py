"""Chạy LLM thật (HuggingFace transformers, GPU) trong environment rồi chấm + lọc.

Đây là đúng logic đã chạy trên Google Colab (GPU Tesla T4) để sinh data_llm_qwen1.5b/ và data_llm_qwen3b/:

    python run_hf.py --model Qwen/Qwen2.5-1.5B-Instruct --out data_llm_qwen1.5b
    python run_hf.py --model Qwen/Qwen2.5-3B-Instruct   --out data_llm_qwen3b
    python recount.py data_llm_qwen3b

Sampling: temperature 0.8, top_p 0.95, max_new_tokens 256, torch.manual_seed(0).
Lưu ý: sampling trên GPU không tái lập từng bit (và khi chạy ở Colab có một lượt gọi thử
"1+1" trước bản 1.5B), nên chạy lại sẽ ra output khác đôi chút. Phần TÁI LẬP ĐƯỢC CHÍNH XÁC
là việc chấm/đếm từ all_runs.jsonl: `python recount.py <thư mục>`.
"""
import argparse
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

import generate

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="Qwen/Qwen2.5-1.5B-Instruct")
ap.add_argument("--out", default="data_llm")
ap.add_argument("--n-tasks", default="20")
ap.add_argument("--k", default="4")
a = ap.parse_args()

tok = AutoTokenizer.from_pretrained(a.model)
model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.float16, device_map="cuda")
torch.manual_seed(0)


class HFPolicy:
    def __init__(self):
        self.name = f"hf:{a.model} sample T=0.8 top_p=0.95 max_new_tokens=256 torch_seed=0"

    def act(self, task, prompt):
        text = tok.apply_chat_template([{"role": "user", "content": prompt}],
                                       add_generation_prompt=True, tokenize=False)
        enc = tok(text, return_tensors="pt").to("cuda")
        out = model.generate(**enc, do_sample=True, temperature=0.8, top_p=0.95,
                             max_new_tokens=256, pad_token_id=tok.eos_token_id)
        return tok.decode(out[0][enc["input_ids"].shape[1]:], skip_special_tokens=True)


generate.LLMPolicy = HFPolicy
sys.argv = ["generate.py", "--policy", "llm", "--n-tasks", a.n_tasks, "--k", a.k, "--out", a.out]
generate.main()
