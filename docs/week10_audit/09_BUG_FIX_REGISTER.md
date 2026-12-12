# Sổ vấn đề và sửa lỗi

Các mục bên dưới được mở từ AUDIT-02/03/04 và hướng AUDIT-05 do W10-INIT cung cấp. Chưa có mục nào được sửa hoặc nghiệm thu trong W10-INIT.

| Mã | Ưu tiên | Loại và trạng thái | Vấn đề / căn cứ | Đợt dự kiến |
| --- | --- | --- | --- | --- |
| FIX-01 | P0 | FIXED_IN_SOURCE · DEV_PENDING | Thêm phân loại bắt buộc trước thao tác, xác nhận lịch sử riêng, khóa sau xác nhận và chỉ mục chống trùng chéo. Chờ triển khai và phân loại POS-007/008 trên DEV. | W10-RP01 |
| FIX-02 | P0 | Khoảng trống đã xác định · OPEN | Chưa có đường hoàn tất đối soát sai lệch gốc. SL-00001 đã thống nhất reconcile nhưng chưa thực thi và không tự đóng khi giao bù. | W10-RC01 |
| FIX-03 | P0 | Khoảng cách nghiệp vụ đã xác định · OPEN | Min–Max đọc dự báo chuẩn có thể gồm tồn hết hạn. Giữ chuẩn Odoo và bổ sung chỉ số/nhu cầu GS25 riêng. | W10-CORE01 |
| FIX-04 | P0 | Khoảng cách nghiệp vụ đã xác định · OPEN | Nhu cầu kệ dùng tồn kệ vật lý, có thể gồm hàng không đủ điều kiện. Lọc lô nguồn chuyển là bước riêng. | W10-CORE01 |
| FIX-05 | P0 | Khoảng trống đã xác định · OPEN | Kiểm đủ lượng DW chưa đồng nghĩa kiểm điều kiện HSD nguồn và kiểm tra trước xuất theo hướng RP-03. | W10-RP02 |
| FIX-06 | P0 | Rủi ro phân quyền · NEED DECISION | ACL/rule Inventory theo công ty rộng hơn vai trò DW/NVT. Phải xác minh quyền thực tế và yêu cầu tách kho trước khi đổi. | Phân quyền tổng thể |
| FIX-07 | P1 | Cấu hình đã xác nhận · NEED DECISION | DW ID 7 có Date Check User và bản nháp DC-023. Cần chốt có kiêm nhiệm hay không, giữ lịch sử. | Phân quyền tổng thể |
| FIX-08 | P1 | Quyền vượt nhiệm vụ mô tả · NEED DECISION | Có quyền Purchase/POS/Product rộng hơn nhiệm vụ hiện biết. Chưa kết luận quyền kiêm nhiệm không hợp lệ. | Phân quyền tổng thể |
| FIX-09 | P1 | Khoảng trống đã xác định · NEED DECISION | Không thấy sự kiện báo riêng khi Date Check duyệt. Có thông báo sau thực hiện. Chốt actor/người nhận trước khi sửa. | Date Check |
| FIX-10 | P1 | Khoảng trống đã xác định · NEED DECISION | Date Check có kiểm lượng và giải trình, chưa có đối chiếu chênh lệch hai chiều, dấu vết nguyên nhân theo thiết kế đang phân tích. | Date Check |
| FIX-11 | P1 | Yêu cầu kiểm thử · UNVERIFIED | Cần kiểm quyền chứng cứ, gồm truy cập theo đường dẫn và đúng hồ sơ. AUDIT-04 không có tệp DEV để nghiệm thu các loại bằng chứng tại thời điểm đọc. | W10-RC02 và ma trận quyền |
| FIX-12 | P1 | OPEN | Khi không có sơ đồ kệ hoạt động, luồng quay về xuất kho chuẩn, kiểm tra lượng giữ chỗ và từ chối lô hết hạn sau phân bổ. Bộ lọc lô đang chờ loại bỏ Date Check chỉ được xác nhận ở nhánh kệ. Cần quyết định riêng về điều kiện xuất bán ở luồng dự phòng. | Ngoài phạm vi sửa W10-RP01 |

Chỉ cập nhật FIXED khi có thay đổi và kết quả kiểm thử phù hợp. Lưu mã ca, commit và bằng chứng tương ứng.
