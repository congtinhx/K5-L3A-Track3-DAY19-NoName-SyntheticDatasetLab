# Lab 19 · Xếp lịch họp có ràng buộc: environment + verifier + dataset

**Task.** Cho 4–6 cuộc họp (mỗi cuộc dài 1 giờ, 2–3 người dự), 3–5 khung giờ, người bận một số giờ, và 1–3 ràng buộc "Mi phải trước Mj". Model trả về **một object JSON** `{"M1": 8, ...}`. Đây là bài toán thoả ràng buộc nên **code tự chấm được hoàn toàn**: không cần người đọc. Lý do chọn: xếp lịch là việc thật, đáp án kiểm được tuyệt đối, và độ khó chỉnh được (số cuộc họp, số giờ, số ràng buộc).

> ⚠️ **Phải đọc trước:** dataset trong `data/` được sinh bởi **policy baseline `greedy-random-v1`, KHÔNG phải LLM**. Lý do: máy làm bài không gọi được model nào (không có API key, không có Ollama, mạng chặn PyPI/HuggingFace). Đường chạy LLM (`LLMPolicy`, gọi endpoint OpenAI-compatible) đã viết sẵn nhưng **chưa chạy**, nên README này **không có số liệu nào của LLM**.

## Chạy lại (Python ≥ 3.10, chỉ dùng thư viện chuẩn)
```bash
python test_env.py          # 200 task: tái lập theo seed, lời giải tham chiếu đều PASS
python redteam.py           # bảng tự tấn công verifier + fuzz đối chiếu oracle
python generate.py          # sinh lại data/ (50 task × 8 lượt, seed 1000–1049, policy-seed 42)
python recount.py data      # chấm lại từ đầu và đếm độc lập
# Với LLM (chưa chạy): ollama pull qwen2.5:1.5b && python generate.py --policy llm --n-tasks 10 --k 4 --out data_llm
#   (đổi model/endpoint bằng biến môi trường LLM_MODEL, LLM_BASE_URL, LLM_API_KEY)
```

## Environment (`env.py`)
`reset(seed)` sinh task tất định theo seed. Task nào không có lời giải (kiểm bằng brute force mọi lịch) thì bị loại và sinh lại, nên **mọi task đều giải được** và có lời giải tham chiếu. Hành động duy nhất là `submit(text)`. `step()` gọi verifier, trả về reward 1/0 kèm lý do và ghi trajectory.

## Verifier (`verifier.py`): PASS/FAIL kèm lý do
Câu trả lời phải chứa đúng 1 object JSON (cho phép chữ hoặc ```json``` bao quanh), không trùng khoá, tập khoá đúng bằng tập cuộc họp, giá trị là `int` thật nằm trong giờ cho phép. Không ai được xếp vào giờ mình bận, không ai dự 2 cuộc cùng giờ, và thứ tự trước/sau phải đúng.

## Tự lừa verifier (`redteam.py`, 20 task, seed 1–20)
Bản verifier đầu tiên (`verifier_v0`: regex lấy `{...}`, chỉ kiểm những khoá **có mặt**, so giờ bằng `in`) **bị lừa 6/9 kiểu tấn công**:

| Tấn công của "model lười" | v0 cho PASS | Bản cuối cho PASS |
|---|---|---|
| `{}` rỗng · chỉ trả 1 cuộc · bỏ cuộc khó nhất | 20/20 mỗi loại | 0/20 |
| giờ dạng float `9.0` (vì `9.0 in [8,9,10]` là True) | 20/20 | 0/20 |
| trùng khoá: giá trị sai trước, đúng sau (json giữ giá trị cuối) | 20/20 | 0/20 |
| thêm khoá lạ `"note"` | 20/20 | 0/20 |
| 2 JSON (sai rồi đúng) · giờ dạng chuỗi `"9"` · `true` thay số | 0/20 | 0/20 |
| *đối chứng:* lời giải đúng · lời giải đúng trong ```json``` + chữ | 20/20 | 20/20 |

**Cách vá:** kiểm tập khoá bằng nhau, `type(x) is int` (chặn cả float lẫn bool), `object_pairs_hook` để bắt trùng khoá, và đếm đúng 1 object JSON. **Fuzz:** chấm 3000 lịch (954 trong đó là lời giải thật) và so với một oracle viết riêng (kiểm theo từng người, không gọi verifier): **lệch 0**. Lưu ý: tấn công "2 JSON" bị v0 chặn là nhờ may, vì regex tham lam nuốt cả hai object thành chuỗi không parse được, chứ không phải do v0 có quy tắc cho trường hợp này.

## Dataset (`data/`), policy baseline, 50 task × 8 lượt
| | số |
|---|---|
| Lượt sinh | **400** (PASS 114, FAIL 286, pass rate p = 0.285) |
| Giữ lại `kept.jsonl` (PASS, đã khử trùng lịch giống nhau trong cùng task) | **92** (bỏ 22 bản trùng) |
| Bị loại `rejected.jsonl` | 286: sai thứ tự 173 · trùng người 63 · người bận 50 |
| Task có cả PASS lẫn FAIL / toàn FAIL / toàn PASS | 40 / 10 / 0 |
| Cặp DPO `pairs.jsonl` (PASS vs FAIL cùng task) | 40 |

`recount.py` sinh lại task từ seed và **chấm lại cả 400 output**: số đếm khớp, lệch verdict = 0.

Ví dụ bị loại:
- `sched-1000 {"M1": 8, "M2": 8, ...}` → `double_booked: ['Khoa'] dự cả M1 và M2 lúc 8h`
- `sched-1000 {"M1": 11, ...}` → `person_busy: Chi bận lúc 11h nhưng phải dự M1`
- `sched-1001 {..., "M5": 8, "M6": 8}` → `order: M5(8h) phải trước M6(8h)`

**Đọc số:** công thức `1 − pᵏ − (1 − p)ᵏ` với p = 0.285, k = 8 dự đoán khoảng 93% task có cả PASS lẫn FAIL, nhưng thực tế chỉ có 80% (40/50). Lý do là p không đồng đều giữa các task: 10 task toàn FAIL đều có ít lời giải (1–6 lời giải, riêng một task có 36) và có ràng buộc thứ tự mà baseline bỏ qua. Vì `test_env.py` đã xác nhận mọi task đều giải được, nên lỗi nằm ở policy chứ không nằm ở task.

## Giới hạn / còn thiếu
- **Không có dữ liệu LLM.** Phân bố lỗi ở trên là lỗi của baseline (nó bỏ qua ràng buộc thứ tự theo thiết kế). Một LLM thật sẽ có thêm lỗi định dạng (`no_json`, `bad_type`, `missing_meeting`...). Verifier đã có nhánh cho các lỗi này nhưng chưa gặp trong dữ liệu thật.
- Câu trả lời trong `kept.jsonl` là JSON thuần, không có lời giải thích từng bước, nên dùng cho SFT "trả lời ngắn" chứ chưa dạy được cách suy luận.
- Phạm vi hẹp: chỉ có 6 tên người, các cuộc họp dài đúng 1 giờ, tối đa 6 cuộc họp × 5 giờ, đề viết theo một mẫu tiếng Việt cố định. Chưa đo độ đa dạng của đề, và chưa train thử.
- Verifier chấp nhận chữ bao quanh JSON. Đây là quyết định có chủ ý (khoan dung về định dạng), nhưng có thể không phù hợp nếu cần output máy-đọc-thuần.

*Dùng công cụ AI:* code và README được viết với sự hỗ trợ của Claude (Anthropic). Mọi số liệu trong README đều lấy từ việc chạy các lệnh ở trên.
