# B1 – Rà soát quyền truy cập

| Điểm vào | Kiểm tra quyền |
| --- | --- |
| Menu Odoo | Hiện với nhóm nghiệp vụ. URL trực tiếp vẫn đi qua kiểm tra backend. |
| Ngữ cảnh | Yêu cầu group nghiệp vụ và ít nhất một danh sách có quyền đọc. Lấy vai trò từ group và quyền hiệu lực, không nhận vai trò từ frontend. |
| Danh sách | Queue allowlist theo vai trò, domain Guided Workflow hiện hành, công ty được phép và record rules. |
| Chi tiết và bảng | Kiểm tra loại chứng từ, kiểu ID, tab, trang, bộ lọc và độ dài chuỗi tìm. ORM tìm trong phạm vi hợp lệ và kiểm quyền đọc. |
| Liên kết | Mỗi chứng từ liên quan được tìm lại trong phạm vi đọc của đối tượng tương ứng. |
| Mở action hiện hành | Backend kiểm quyền chứng từ lại, dùng XML-ID/model/view cố định. Action và wizard gốc vẫn áp dụng kiểm tra nghiệp vụ, ACL và record rules. |

Năm RPC trên `stock.picking` chỉ đọc theo môi trường đăng nhập, không gọi `sudo()`, không cấp ACL hay group mới. Việc mở action cũ giữ nguyên quyền ghi của người dùng trên màn hình đó. Gõ ID hoặc sửa tham số URL không cấp thêm quyền.

ORM đã chạy 11 ca âm gồm DW đọc hoặc mở phiếu NVT, DW gọi queue Receiving, NV gọi queue duyệt hoặc DW, tài khoản ngoài group đọc ngữ cảnh hoặc mở action, ID không tồn tại, queue sai, ID sai kiểu và DW đọc hồ sơ chưa chuyển. Trình duyệt đã xác minh DW mở thẳng phiếu NVT và tài khoản ngoài nhóm mở thẳng Workspace đều bị từ chối. [Kết quả và bằng chứng](B1_TEST_RESULTS.md).

Chưa kiểm thử tổ hợp nhiều group, nhiều công ty và quy tắc cài riêng từng đơn vị. Kiểm tra quyền thao tác ghi cần thực hiện riêng khi tích hợp B2–B5.
