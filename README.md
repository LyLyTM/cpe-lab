# cpe-lab

Mô hình hữu hạn **chính xác** (số hữu tỉ `Fraction`, thư viện chuẩn thuần)
của thực thi một phần có chứng nhận — tự hình thức hoá từ abstract của bài
[CPE: Certified Partial Execution for Consensus-Based Program Selection](https://arxiv.org/abs/2612.40978)
(Pengwei Xing, arXiv:2612.40978, nộp 24/12/2026).

> Chỉ đọc abstract. 77 ma trận lịch sử, HumanEval/MBPP, bốn luật điểm và mọi
> số liệu của bài báo (giảm 21,79–34,25% truy vấn, 26,0% lần chạy test vật
> lý…) **không** được tái lập ở đây. Mọi con số dưới đây là của mô hình nhỏ
> tự định nghĩa trong repo.

## Mô hình

- Ma trận nhị phân `n` ứng viên × `m` test chưa biết; một truy vấn lộ một ô.
  Trạng thái = tập mọi ma trận còn tương thích, lưu dạng bitmask trên toàn bộ
  `2^(n·m)` ma trận. **Chứng nhận** = mọi ma trận tương thích cho cùng ứng
  viên được chọn (và, ở chế độ record, cùng hồ sơ test đầy đủ của ứng viên
  đó) — dừng sớm khi đó giống hệt chạy exhaustive, có chứng minh.
- Điểm consensus: số test đậu (có trọng số), nhân/cộng **support** (số ứng
  viên trùng hồ sơ), bản căn bậc hai qua bình phương `passes²·support`, và
  hai luật phá đơn điệu cố ý (đỉnh tại `m−1` test đậu; phạt support).
- Chính sách truy vấn: hàng/cột cố định, cân bằng split, **leader-first**
  (hoàn thiện hồ sơ người dẫn đầu trước), **challenger-first** (truy vấn kẻ
  thách thức mạnh nhất trước, kiểu chặn cận), greedy entropy của chữ ký,
  greedy xác suất chứng nhận; và **DP cây quyết định tối ưu** trên trạng thái
  tập tương thích. Census toàn bộ ma trận, không lấy mẫu.

## Phát hiện chính (exact)

- **Tiết kiệm nằm ở kỳ vọng, không ở trường hợp xấu nhất**: tối ưu 3×3 là
  6,1562/9 truy vấn (tiết kiệm 31,6%) nhưng worst-case vẫn đúng 9 ở mọi kích
  thước đã xét — luôn tồn tại ma trận phải chạy hết. Tỉ lệ ma trận tiết kiệm
  0 dưới entropy: 3,86% (4×3), 11,23% (3×4), 1,05% (5×3).
- **Nhiều ứng viên, ít test mới là nơi CPE lãi**: tối ưu 5×2 tiết kiệm 51,9%
  (4,8125/10), 4×2 là 44,8%, 3×2 là 35,4%; hoán vị 2×5 chỉ 17,1%, 2×4 18,3%.
  Thêm ứng viên rẻ vì đa số bị loại mà không cần hồ sơ đầy đủ; thêm test thì
  hồ sơ người thắng phải lộ gần hết.
- **Chứng nhận cả hồ sơ gần như miễn phí so với chỉ người thắng**: tối ưu
  3×3 bằng nhau exact (6,1562) ở hai chế độ — cây tối ưu cho người thắng đã
  lộ đủ hồ sơ của họ trên đường đi. Nhưng chứng chỉ tĩnh nhỏ nhất thì khác:
  trung bình 4,4844 ô (winner) so 5,2812 ô (record), và cả hai đều dưới chi
  phí thích ứng tối ưu 6,1562 — khoảng cách 0,8750 là giá của việc không biết
  trước đáp án khi chọn ô.
- **Thứ tự truy vấn quan trọng hơn tiêu chí dừng**: challenger-first (truy
  vấn kẻ thách thức trước, trực giác chặn cận) là chính sách thích ứng tệ
  nhất 3×3 record: 7,9375, thua cả hàng-cố-định 7,2188. Leader-first đạt
  6,5859, entropy greedy 6,3828, tối ưu 6,1562. Cột-cố-định (chạy một test
  cho mọi ứng viên rồi mới sang test sau) tệ nhất trong các thứ tự cố định:
  7,9609 — hoàn thiện từng ứng viên thắng quét từng test.
- **Luật phá hoà cố định là điều kiện sống còn**: phá hoà theo chỉ số thấp
  hay cao cho cùng chi phí exact; phá hoà **ngẫu nhiên** thì 212/512 ma trận
  3×3 không chứng nhận được kể cả khi chạy exhaustive (hoà thật thì lựa chọn
  không xác định), chi phí tối ưu phình 6,1562 → 7,8984.
- **Đơn điệu là giả định chịu lực**: chặn cận theo số test đậu đúng khi điểm
  = số test đậu (sai 0/512), nhưng áp nguyên xi sang luật có support thì
  tuyên bố sai người thắng ở 39/512 (product), 12/512 (sqrt), 42/512
  (additive); luật phi đơn điệu sai 108/512, phạt support sai 75/512 — dừng
  sớm "có chứng nhận" mà sai lặng lẽ. Chặn cận từng ứng viên độc lập thì
  đúng cho mọi luật nhưng lỏng đúng chỗ có coupling support: sqrt dừng ở
  7,8672 so chứng nhận exact 6,3711 (chênh 1,4961), trong khi luật không
  coupling chênh đúng 0.
- **Support đổi người thắng và đổi giá chứng nhận**: luật sqrt đổi người
  thắng so luật passes ở 180/4096 ma trận 4×3 (product 711/4096) nhưng chi
  phí chứng nhận tối ưu 3×3 của sqrt (6,1250) còn rẻ hơn passes (6,1562);
  product đắt hơn (6,6797), phạt support đắt nhất (6,9766).
- **Tỉ lệ đậu cao thì chứng nhận rẻ, đậu thấp thì đắt**: prior `p=9/10` tối
  ưu 3,6664; `p=1/2` 6,1562; `p=1/10` 8,2433/9 — gần như không tiết kiệm gì
  khi đa số ứng viên trượt đa số test, vì người thắng yếu phải được phân biệt
  khỏi đám đông cũng yếu. Trọng số test lệch (4,2,1) giảm tối ưu xuống
  5,4375 và bão hoà exact ở (8,4,2).
- **Song song hoá mua vòng, trả truy vấn**: 4×3, batch 2: 8,7031 truy vấn /
  4,3516 vòng so tuần tự 7,5630/7,5630; batch 4: 10,0156/2,5039. Batch càng
  lớn càng tiến về exhaustive 12 truy vấn — worker rảnh không miễn phí nếu
  đếm lần chạy test vật lý.
- **Ngân sách cứng phá chứng nhận nhanh**: 3×3, ngân sách 6/9 truy vấn còn
  53,12% ma trận chưa chứng nhận, đoán đa số sai 19,34%; ngân sách 3 sai
  46,68%. Không có cao nguyên "gần như chắc chắn" trước khi chạm chứng nhận.
- **Tương quan là bạn của chứng nhận**: ứng viên trùng hồ sơ (row1 = row0)
  giảm kỳ vọng entropy 6,3828 → 4,9688; mọi hàng bằng nhau đúng 3; test trùng
  nhau 3,6875. Biên thắng càng lớn càng rẻ: 4×3 biên 0 tốn 8,1327, biên 1
  tốn 7,2537, biên 2 tốn 5,6174, biên 3 tốn 4,7500.
- **Kết quả cố định là giả định thứ hai chịu lực**: test flaky lật kết quả
  với xác suất `eps=1/10`, `m=5`: người thắng "đã chứng nhận" sai 7,97% khi
  biên thật là 1 test, và hồ sơ đầy đủ sai 40,95% — hồ sơ mong manh hơn
  người thắng khoảng 5 lần, đúng phần CPE hứa giữ nguyên.

## Chạy

```bash
python3 -m unittest discover -s tests   # 19 test exact
python3 -m benchmarks.run_benchmarks     # 10 bảng, ~65 giây
```

## English summary

Exact finite models of certified partial execution: an unknown binary
candidate×test matrix, cell queries, and stopping only when every
consistent matrix selects the same candidate with the same complete
record. Optimal decision-tree DP over consistent-set states is compared
against leader-first, challenger-first, entropy-greedy and fixed-order
policies on full censuses. Savings live in expectation (31.6% at 3×3,
51.9% at 5×2) while the worst case always equals exhaustive; certifying
the full record costs the same as certifying the winner at 3×3;
challenger-first querying is the worst adaptive policy; random
tie-breaking makes 212/512 matrices uncertifiable even exhaustively;
pass-count bound stopping silently declares the wrong winner under
support-coupled or non-monotone scores (up to 108/512); batching trades
queries for rounds; flaky outcomes break the record ~5× more often than
the winner. Inspired by arXiv:2612.40978 (abstract only; the paper's
matrices and numbers are not reproduced).
