# GS25 Receiving · Backlog sau rà soát NVT/IN

Đối chiếu checkpoint `26f895e`. Các mục bên dưới giữ trạng thái mở. Danh mục này bổ sung cho [Replenishment](GS25_REPLENISHMENT_UI_BACKLOG_20261218.md), [DW/OUT](GS25_DW_OUT_CONDITIONAL_ACCEPTANCE_20261218.md) và [ma trận B0](workspace_b0/B0_BACKLOG_TRACEABILITY.md). Chưa tìm thấy mã trùng mô tả trong các bảng trên. Các mã RP-UX và RC-OPT còn thiếu nguồn giữ nguyên `PENDING_SOURCE`. DW-UI-07 giữ `PARTIAL`.

| Mã | Nội dung | Ưu tiên | Trạng thái |
| --- | --- | --- | --- |
| NVT-UI-01 | Đổi “Dòng lô kiểm đếm” thành “Dòng kiểm đếm” khi có sản phẩm không quản lý theo lô | P2 | OPEN |
| NVT-UI-02 | Hướng dẫn riêng thao tác nhập số đếm và xác nhận hoàn tất kiểm đếm | P1 | OPEN |
| NVT-UI-03 | Điều hướng trực tiếp đến thao tác được đề xuất | P2 | OPEN |
| NVT-UI-04 | Phân biệt chưa kiểm đếm với đã kiểm đếm và khớp | P1 | OPEN |
| NVT-UI-05 | Phân biệt chưa QC với đã QC và không có ngoại lệ | P1 | OPEN |
| NVT-UI-06 | Đối chiếu chênh lệch theo từng ĐVT | P2 | OPEN |
| NVT-UI-07 | Hiển thị mốc hoàn tất NVT/STOR khi chứng từ có thời gian thực tế | P2 | OPEN |
| NVT-UI-08 | Kiểm tra ĐVT kg trong dữ liệu thử nghiệm, giữ nguyên dữ liệu | Xác minh | Đã xác minh dữ liệu thử, OPEN |
| NVT-UX-COUNT-01 | Nhập thực đếm trực tiếp trên bảng nhiều sản phẩm | P1 | Chờ mẫu Stitch được duyệt |

NVT-UI-02 liên quan thông điệp giai đoạn. NVT-UI-03 liên quan điều hướng khi đã xác định được hành động. NVT-UX-COUNT-01 liên quan cách nhập và xác nhận từng dòng. NVT-UI-04 và 05 cần kiểm chứng độc lập vì hai bước có trạng thái và phiên riêng.

NVT-UI-08 đã xác minh bằng truy vấn chỉ đọc. Fixture 100 SKU tại NVT/IN/00022 có 11 dòng dùng kg, gồm STITCH-100-008 (Aquafina 500 ml) và STITCH-100-017 (Mirinda 330 ml). Đây là ĐVT đang lưu của fixture, cần đối soát trước khi dùng dữ liệu này để demo. Dữ liệu ĐVT được giữ nguyên.

## Phương án kỹ thuật NVT-UX-COUNT-01

- Smart button Dòng kiểm đếm gọi `stock.picking.action_gs25_count_lines`. Action mở `gs25_receiving.view_receiving_count_list` và form gốc trong phiên kiểm đếm hiện hành. List có `editable="bottom"`. Ba trường quyết định hành vi là `counted_qty`, `is_counted` và `can_edit` trên `gs25.receiving.count.line`. Dùng list gốc để đối chiếu quyền và hành vi chỉnh sửa.
- Giữ bảng tiếp nhận hiện có, thêm ô số lượng và xác nhận theo dòng sau khi duyệt mẫu. Dùng Tab theo thứ tự ô và Enter để lưu dòng rồi di chuyển qua ô khả dụng. Nút lưu các dòng đã sửa có thể gửi tuần tự qua `stock.picking.gs25_workspace_operate("receipt", …, "save_count", …)` theo danh sách dòng người dùng đã thao tác. Giữ kết quả và lỗi theo từng dòng. Drawer hiện tại tiếp tục dùng cho chi tiết và thao tác bổ sung.
- Biểu diễn ô chưa nhập khác số 0 và trạng thái xác nhận riêng. Khởi tạo theo dữ liệu thực đếm đã lưu. Chỉ gửi xác nhận cho dòng được chọn rõ ràng. Khi sửa lượng, cập nhật trạng thái UI thành cần xác nhận lại và dùng chính chốt RPC/write hiện tại. Không điền từ lượng DW giao, không xác nhận hàng loạt và giữ thao tác xác nhận hoàn tất phiếu hiện hành.
- Giữ phân trang 25 dòng và dùng lại kết quả tìm kiếm hiện tại. Dùng khóa dòng và phiên khi lưu. Khi phiên đổi, báo các dòng chưa lưu và tải lại trạng thái nguồn. Với lỗi mạng, kiểm tra lại dòng đã lưu rồi cho phép thử lại các dòng lỗi. Cần thử hai người thao tác cùng dòng và hai dòng khác nhau, cùng trường hợp cửa hàng trưởng chốt trong lúc NVT còn dữ liệu nháp. RPC hiện khóa phiếu, sau đó so sánh phiên và `write_date` của dòng. Kiểm thử đồng thời qua giao diện trước khi chốt.
- Kiểm tra dự kiến trên Chrome 1366×768 và 1920×1080 với 50 và 100 SKU, nhiều lô, bàn phím, tìm kiếm và đổi trang. Kiểm tra số 0 xác nhận, ô trống, đơn vị theo độ chia nhỏ, quyền ghi của từng vai trò, lỗi phiên cũ, xác nhận lại khi sửa và chốt QC. Đo số RPC và thời gian lưu; chỉ xem xét endpoint lô nếu đo thực tế cho thấy lưu tuần tự không đạt và phạm vi được duyệt.
