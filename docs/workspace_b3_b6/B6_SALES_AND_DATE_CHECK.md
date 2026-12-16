# B6 · Phương án mở rộng nhu cầu bán và danh mục Date Check

Ngày 16/12/2026, giờ Việt Nam. Đề xuất để duyệt sau khi có checkpoint ổn định. Engine đang chạy tiếp tục dùng Min–Max trên tồn dự báo đủ điều kiện.

## Phương án ADS có giới hạn Min–Max

Giữ cùng snapshot tồn dự báo đủ điều kiện `F`, lượng khả dụng DW theo lô/FEFO `A` và đơn vị cơ sở. `L` là lead time theo ngày, `C` là số ngày cần phủ sau khi hàng đến. `SS` là lượng đệm đã duyệt theo sản phẩm hoặc danh mục. Ở giai đoạn đầu có thể xác định `SS = ADS × số ngày đệm` để truy vết dễ. Cần quyết định riêng trước khi thay bằng phương pháp thống kê.

1. `ADS = tổng lượng bán hợp lệ / số ngày có dữ liệu POS đầy đủ` trong cửa sổ đã duyệt. Ngày mở bán tải đủ và doanh số 0 tính vào mẫu số. Ngày thiếu file hoặc thiếu độ bao phủ là thiếu dữ liệu. Ngày đóng cửa có chính sách riêng. Tính độ bao phủ bằng số ngày đầy đủ trên số ngày phải có dữ liệu. Khi dưới ngưỡng được duyệt, chạy baseline Min–Max và ghi lý do.
2. `s = min(Max, max(Min, ADS × L + SS))` là điểm đặt thử. `S = min(Max, max(s, ADS × (L+C) + SS))` là mức mục tiêu thử. Nếu `F >= s` theo độ chính xác UoM, lượng thử bằng 0.
3. Nếu `F < s`, lượng thô là `S − F`. Làm tròn lên theo quy cách đóng gói `P`, rồi giới hạn bằng số lốc có thể xuất từ `min(A, Max − F)` (làm tròn xuống số lốc). Nếu lượng giới hạn bằng 0, ghi phần nhu cầu thiếu và lý do giới hạn. Chọn quy tắc mua lẻ, Min bắt buộc, sản phẩm cân và lốc không nguyên trong quyết định riêng.
4. So hai phương pháp trên cùng dữ liệu, cùng UoM và cùng thời điểm. Chạy chỉ đọc và giải thích thay đổi từng SKU. Việc thêm thời hạn ETA vào forecast, phân loại ngày hết hàng làm ADS thấp và bổ sung trường cấu hình đều cần quyết định riêng.

| Fixture | Engine đang chạy | Phương án thử và điều cần đối chiếu |
| --- | --- | --- |
| Min 8, Max 20, F 7, ADS 2, L 2, C 4, SS 2, P 1, A 30 | 13 | s=8, S=14, thử 7. Đối chiếu lượng chênh và ngày phủ. |
| Cùng cấu hình, F=8 hoặc F=9 | 0 | 0 vì tại hoặc trên điểm đặt. Kiểm quy tắc làm tròn UoM. |
| Cùng F=7, P=6, A=9 | Thô 13, kiểm khả dụng khi đặt | Thô 7, đủ 1 lốc tức 6, còn thiếu theo mục tiêu; lý do tách khỏi ngoại lệ. |
| Cửa sổ 14 ngày, 10 ngày đủ, 4 ngày hụt | Mẫu số cấu hình 14 cho số tham chiếu | Độ bao phủ 10/14. Nếu ngưỡng thiết kế thử là 80%, fallback baseline. Thử ngày bán 0 đã tải và ngày file thiếu riêng. |
| Một lô DW bị chặn bởi HSD/cách ly hoặc reserving, Min/Max/UoM hỗn hợp | Áp chốt FEFO và tồn hợp lệ khi đặt | Giới hạn `A` theo cùng chốt. Thử nhu cầu trên mỗi UoM, chuyển đổi pack và một lốc không đủ. |

Ca bổ sung của B6 cần ghi cả số Min, Max, F, A, ngày/giờ đánh giá, reservation, source move và UoM. So trước/sau của inbound khi đếm thiếu và QC loại, nguồn ghép/giao bù/backorder, Date Check giữ đúng vị trí, lô legacy thiếu `removal_date`, và HSD qua ranh giới múi giờ. Nếu kết quả thực tế khác kỳ vọng, giữ fixture và mô tả sai lệch để xin quyết định nghiệp vụ.

## Date Check cần tiếp tục sau checkpoint

- DC-01 làm rõ người nhận, lịch kiểm lại, lỗi khi dữ liệu lịch quá hạn và liên kết đúng hồ sơ.
- DC-02 hiện lô/vị trí, snapshot lượng và lý do chênh lệch, giữ phân biệt đã đếm 0.
- DC-03 hướng dẫn người phụ trách và quyết định có lý do. Giữ lịch sử, trạng thái và hành vi chứng từ cũ.
- DC-04 đối chiếu tồn kinh doanh, giữ vật lý, tồn cách ly và chứng từ thực hiện liên thông Receiving, với ca quyền âm của DW.
- DC-05 đối chiếu mốc, kỳ và dữ liệu truy vấn của báo cáo hiện hành. Giữ các yêu cầu UI/UX nguồn tuần 10.

Mười lăm mã RP-UX-01–05 và RC-OPT-01–10 giữ `PENDING_SOURCE`. D01–D05, ba mức bao bì và RC01B vẫn theo quyết định riêng. [Ma trận B0](../workspace_b0/B0_BACKLOG_TRACEABILITY.md) · [Rà soát B2](../workspace_b2/B2_ALGORITHM_REVIEW.md) · [Backlog tuần 10](../week10_audit/06_IMPROVEMENT_BACKLOG.md).
