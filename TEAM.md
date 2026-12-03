# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng):
- Lớp: `L3A`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): thư mục [`lab19/`](lab19/README.md) trong repo này
- Task nhóm chọn: xếp lịch họp có ràng buộc (người bận, trùng người, thứ tự trước/sau), output JSON, verifier bằng code

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Nguyễn Công Tĩnh | 2A202603373 | Environment, Verifier, Dataset và README (nhóm 1 người) |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## NguyenCongTinh-2A202603373

### Phần việc phụ trách

Phần 1 (environment, verifier) hay phần 2 (sinh, chấm, lọc), và file nào.

Cả hai phần (nhóm 1 người): phần 1 gồm `lab19/env.py`, `lab19/verifier.py`, `lab19/redteam.py`, `lab19/test_env.py`; phần 2 gồm `lab19/policies.py`, `lab19/generate.py`, `lab19/recount.py`, `lab19/data/`, `lab19/README.md`.

### Đóng góp cụ thể

Task làm gì và verifier kiểm điều kiện nào. Ca đã thử lừa: verifier chấm gì, vá thế nào nếu lách được. Nếu phụ trách dataset: sinh bao nhiêu, giữ bao nhiêu, vì sao loại. Nếu dùng AI coding assistant, ghi một dòng ở đây và trong README.

- Task: xếp 4–6 cuộc họp vào 3–5 khung giờ; mọi task được brute-force kiểm là giải được (`lab19/env.py`).
- Verifier (`lab19/verifier.py`): đúng 1 JSON, không trùng khoá, đủ và không thừa cuộc họp, giờ là int hợp lệ, không ai bận, không ai trùng giờ, đúng thứ tự.
- Thử lừa (`lab19/redteam.py`): bản v0 bị lừa 6/9 kiểu (`{}` rỗng, thiếu khoá, float `9.0`, trùng khoá, khoá thừa...) → vá → bản cuối 0/9; fuzz 3000 lịch so với oracle độc lập: lệch 0.
- Dataset LLM (Google Colab, GPU T4, `lab19/run_hf.py`), mỗi model 20 task × 4 lượt: Qwen2.5-1.5B sinh 80, PASS 4, giữ 3, loại 76; Qwen2.5-3B sinh 80, PASS 7, giữ 6, loại 73 (person_busy 43, missing_meeting 17, double_booked 10...). Với LLM thật, verifier v0 sẽ cho lọt 8 output thiếu cuộc họp của 3B.
- Baseline greedy-random (không phải LLM, để kiểm pipeline): sinh 400, PASS 114, giữ 92, loại 286.
- Dùng AI coding assistant: Claude (Anthropic) hỗ trợ viết code và README.

### Bằng chứng

Đường dẫn file hoặc mã commit. Một lệnh hoặc một lần chạy người khác tính lại được (số sinh, số giữ, số loại). Phần chưa chạy: ghi đúng tình trạng trong mục này và trong README.

- `cd lab19 && python recount.py data_llm_qwen3b` → `runs=80 pass=7 fail=73`, `unique_pass_recounted=6`, `verdict_mismatch_on_regrade=0` (tương tự `data_llm_qwen1.5b`: 80/4/76/3; `data`: 400/114/286/92).
- Notebook Colab đã chạy: https://colab.research.google.com/drive/1MBtDZILlCh9KSL3ZQbNMIuCyIPjeKvwH
- Giới hạn: model ≤ 3B có pass rate 5–9% nên dataset LLM rất nhỏ (9 mẫu); ghi rõ trong README.
