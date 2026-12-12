# Sổ vấn đề và sửa lỗi

Các mục bên dưới được mở từ AUDIT-02/03/04 và hướng AUDIT-05 do W10-INIT cung cấp. Chưa có mục nào được sửa hoặc nghiệm thu trong W10-INIT.

| Mã | Ưu tiên | Loại và trạng thái | Vấn đề / căn cứ | Đợt dự kiến |
| --- | --- | --- | --- | --- |
| FIX-01 | P0 | FIXED_IN_SOURCE · DEV_PENDING | Thêm phân loại bắt buộc trước thao tác, xác nhận lịch sử riêng, khóa sau xác nhận và chỉ mục chống trùng chéo. Chờ triển khai và phân loại POS-007/008 trên DEV. | W10-RP01 |
| FIX-02 | P0 | PARTIAL · DEV_PENDING | Sai sót đếm đã xác minh có đường đối soát qua phiên bản kiểm đếm mới trước ghi sổ. Giao bù tách khỏi tiến độ thiếu gốc. Nhánh điều chỉnh chứng từ xuất ghi thừa hoặc xử lý thất thoát vẫn BLOCKED do chưa chốt chính sách. SL-00001 trên DEV nằm ngoài phạm vi. | W10-RC01 |
| FIX-03 | P0 | FIXED_IN_SOURCE · DEV_PENDING | Min–Max GS25 dùng dự báo đủ điều kiện. Tồn và dự báo chuẩn của Inventory giữ nguyên. | W10-CORE01 |
| FIX-04 | P0 | FIXED_IN_SOURCE · DEV_PENDING | Nhu cầu kệ dựa trên tồn kệ đủ điều kiện, nguồn theo FEFO và cam kết chuyển đến/đi. | W10-CORE01 |
| FIX-05 | P0 | PARTIAL · DEV_PENDING | Đã lọc theo ngưỡng HSD hiện hành và giữ đúng nguồn DW khi đặt. Kiểm lại lúc chuẩn bị/xác nhận xuất, checklist và bàn giao DW còn mở. | W10-CORE01 và W10-RP02 |
| FIX-06 | P0 | Rủi ro phân quyền · NEED DECISION | ACL/rule Inventory theo công ty rộng hơn vai trò DW/NVT. Phải xác minh quyền thực tế và yêu cầu tách kho trước khi đổi. | Phân quyền tổng thể |
| FIX-07 | P1 | Cấu hình đã xác nhận · NEED DECISION | DW ID 7 có Date Check User và bản nháp DC-023. Cần chốt có kiêm nhiệm hay không, giữ lịch sử. | Phân quyền tổng thể |
| FIX-08 | P1 | Quyền vượt nhiệm vụ mô tả · NEED DECISION | Có quyền Purchase/POS/Product rộng hơn nhiệm vụ hiện biết. Chưa kết luận quyền kiêm nhiệm không hợp lệ. | Phân quyền tổng thể |
| FIX-09 | P1 | Khoảng trống đã xác định · NEED DECISION | Không thấy sự kiện báo riêng khi Date Check duyệt. Có thông báo sau thực hiện. Chốt actor/người nhận trước khi sửa. | Date Check |
| FIX-10 | P1 | Khoảng trống đã xác định · NEED DECISION | Date Check có kiểm lượng và giải trình, chưa có đối chiếu chênh lệch hai chiều, dấu vết nguyên nhân theo thiết kế đang phân tích. | Date Check |
| FIX-11 | P1 | Yêu cầu kiểm thử · UNVERIFIED | Cần kiểm quyền chứng cứ, gồm truy cập theo đường dẫn và đúng hồ sơ. AUDIT-04 không có tệp DEV để nghiệm thu các loại bằng chứng tại thời điểm đọc. | W10-RC02 và ma trận quyền |
| FIX-12 | P1 | FIXED_IN_SOURCE · DEV_PENDING | POS có kệ và POS dùng cây Tồn kho đều áp dụng điều kiện nguồn và FEFO. Ca hồi quy dự phòng có lô hết hạn, thiếu HSD, cách ly và một phần lô chờ loại bỏ. | W10-CORE01 |

Chỉ cập nhật FIXED khi có thay đổi và kết quả kiểm thử phù hợp. Lưu mã ca, commit và bằng chứng tương ứng.
