# Lab 19 · Xếp lịch họp có ràng buộc: environment + verifier + dataset

**Task.** Cho 4–6 cuộc họp (mỗi cuộc dài 1 giờ, 2–3 người dự), 3–5 khung giờ, người bận một số giờ, và 1–3 ràng buộc "Mi phải trước Mj". Model trả về **một object JSON** `{"M1": 8, ...}`. Đây là bài toán thoả ràng buộc nên **code tự chấm được hoàn toàn**: không cần người đọc. Lý do chọn: xếp lịch là việc thật, đáp án kiểm được tuyệt đối, và độ khó chỉnh được (số cuộc họp, số giờ, số ràng buộc).

**Model đã chạy:** Qwen2.5-1.5B-Instruct và Qwen2.5-3B-Instruct, chạy trên Google Colab (GPU Tesla T4), mỗi model 20 task × 4 lượt. Ngoài ra có một policy baseline không phải LLM (`greedy-random`), chạy 50 task × 8 lượt, dùng để kiểm thử pipeline.

## Chạy lại
```bash
python test_env.py          # 200 task: tái lập theo seed, lời giải tham chiếu đều PASS
python redteam.py           # bảng tự tấn công verifier + fuzz đối chiếu oracle
python recount.py data_llm_qwen3b   # chấm lại từ đầu + đếm độc lập (thay thư mục để đếm bộ khác)
python run_hf.py --model Qwen/Qwen2.5-3B-Instruct --out data_llm_qwen3b   # cần GPU (đã chạy trên Colab T4)
python generate.py          # baseline, 50 task × 8 lượt, chỉ dùng thư viện chuẩn
```

## Environment (`env.py`)
`reset(seed)` sinh task tất định theo seed. Task nào không có lời giải (kiểm bằng brute force mọi lịch) thì bị loại và sinh lại, nên **mọi task đều giải được** và có lời giải tham chiếu. Hành động duy nhất là `submit(text)`. `step()` gọi verifier, trả về reward 1/0 kèm lý do và ghi trajectory.

## Verifier (`verifier.py`): PASS/FAIL kèm lý do
Câu trả lời phải chứa đúng 1 object JSON (cho phép chữ hoặc ```json``` bao quanh), không trùng khoá, tập khoá đúng bằng tập cuộc họp, giá trị là `int` thật nằm trong giờ cho phép. Không ai được xếp vào giờ mình bận, không ai dự 2 cuộc cùng giờ, và thứ tự trước/sau phải đúng.

## Tự lừa verifier (`redteam.py`, 20 task)
Bản verifier đầu tiên (`verifier_v0`: regex lấy `{...}`, chỉ kiểm những khoá **có mặt**, so giờ bằng `in`) **bị lừa 6/9 kiểu tấn công**. Mỗi kiểu dưới đây được v0 cho PASS 20/20 task, còn bản cuối cho PASS 0/20: `{}` rỗng · chỉ trả 1 cuộc · bỏ cuộc khó nhất · giờ dạng float `9.0` (vì `9.0 in [8,9]` là True) · trùng khoá, giá trị sai trước, đúng sau · thêm khoá lạ. Ba kiểu còn lại (2 JSON, chuỗi `"9"`, `true`) thì cả hai bản đều chặn. Lời giải đúng (kể cả khi bọc trong ```json```) thì cả hai bản đều cho PASS 20/20.

**Cách vá:** kiểm tập khoá bằng nhau, `type(x) is int`, dùng `object_pairs_hook` để bắt trùng khoá, và đếm đúng 1 object JSON. **Fuzz:** chấm 3000 lịch (954 trong đó là lời giải thật) và so với một oracle viết riêng: **lệch 0**.

**LLM thật đã "lừa" v0 ngoài thực tế:** trong 73 output FAIL của Qwen-3B, **8 output thiếu cuộc họp sẽ được v0 cho PASS**. Khi đó v0 cho PASS 15 lượt thay vì 7, tức hơn một nửa số lượt được giữ là sai. Qwen-3B cũng **tự sinh ra 1 output trùng khoá** (`"M5": 9, ... "M5": 9`), đúng kiểu tấn công A5 đã giả lập. Ngược lại, 79/80 output của Qwen-1.5B bọc JSON trong ```json```, cho thấy quyết định cho phép code fence là hợp lý.

## Dataset

| | Qwen2.5-1.5B | Qwen2.5-3B | baseline greedy-random |
|---|---|---|---|
| Task × lượt | 20 × 4 = 80 | 20 × 4 = 80 | 50 × 8 = 400 |
| PASS (pass rate p) | 4 (0.050) | 7 (0.0875) | 114 (0.285) |
| Giữ lại `kept.jsonl` (đã khử trùng) | **3** | **6** | 92 |
| Task toàn PASS / có cả hai / toàn FAIL | 0 / 3 / 17 | 1 / 3 / 16 | 0 / 40 / 10 |
| Cặp DPO `pairs.jsonl` | 3 | 3 | 40 |
| Lý do FAIL | busy 54 · order 11 · double 5 · bad_slot 4 · missing 2 | busy 43 · missing 17 · double 10 · bad_slot 1 · dup_key 1 · order 1 | order 173 · double 63 · busy 50 |

Thư mục: `data_llm_qwen1.5b/`, `data_llm_qwen3b/`, `data/` (baseline). Cả 3 bộ đều đã được `recount.py` chấm lại từng output: **lệch verdict = 0**, số giữ lại khớp với số dòng của `kept.jsonl`.

Ví dụ bị loại (output thật của LLM):
- 3B, `sched-1004`: `{"M3": 8, "M4": 9, "M6": 10, "M5": 11}` → `missing_meeting: thiếu ['M1', 'M2']`
- 3B, `sched-1004`: `{"M5": 9, ..., "M5": 9, "M6": 10}` → `duplicate_key: khoá M5 xuất hiện hai lần`
- 1.5B, `sched-1001`: `{..., "M6": 7}` → `bad_slot: M6=7 ngoài giờ cho phép [8, 9, 10, 11]`
- 1.5B, `sched-1000`: `{"M1": 8, "M2": 9, "M3": 10, "M4": 11}` → `person_busy: Dung bận lúc 10h nhưng phải dự M3`

**Đọc số:**
- Hai model nhỏ thường không xếp lịch mà chỉ điền giờ tăng dần 8, 9, 10…. Điều này xảy ra ở 41/80 lượt của 1.5B và 7/80 lượt của 3B.
- Các task có PASS phần lớn là task nhiều lời giải (task 1007 có 47 lời giải, 3B đúng 4/4 lượt).
- Với p khoảng 0.05–0.09, độ khó hiện tại **quá cao** cho model ≤ 3B: 80–85% task toàn FAIL, nên không có tín hiệu để lọc. Với k = 4, công thức `1 − pᵏ − (1 − p)ᵏ` dự đoán 0.19 (1.5B) và 0.31 (3B), còn thực tế đều là 3/20 = 0.15. Lý do là p rất không đồng đều giữa các task.
- Baseline (cùng 20 task, p = 0.325) chỉ cho thấy pipeline chạy đúng. Nó **không** phải dữ liệu của model.

## Giới hạn / còn thiếu
- **Dataset LLM rất nhỏ:** chỉ giữ được 3 + 6 = 9 mẫu, từ 20 task mỗi model. Bước tiếp theo nên giảm độ khó (ít cuộc họp hơn, bỏ ràng buộc thứ tự), hoặc dùng model 7B, hoặc cho model suy nghĩ trước rồi mới in JSON, để đưa p lên khoảng 0.3–0.7.
- Chạy lại LLM sẽ không ra đúng từng output (sampling trên GPU). Phần tái lập chính xác là việc chấm và đếm từ `all_runs.jsonl`.
- Phạm vi hẹp: chỉ có 6 tên người, các cuộc họp dài đúng 1 giờ, đề viết theo một mẫu tiếng Việt cố định. Chưa đo độ đa dạng, và chưa train thử.
- Lần chạy LLM đầu tiên trên Colab lỗi 80/80 lượt do bug ở cách gọi `apply_chat_template`. Lỗi này được ghi là `call_errors`, không tính là FAIL. Sau khi sửa (bản trong `run_hf.py`), bộ dữ liệu được sinh lại từ đầu.

*Dùng công cụ AI:* code, README và việc điều khiển Colab được làm với sự hỗ trợ của Claude (Anthropic). Mọi số liệu đều lấy từ việc chạy các lệnh ở trên.
