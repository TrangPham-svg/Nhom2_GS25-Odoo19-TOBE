# Phân quyền, toàn vẹn và tích hợp baseline

Nguồn là bản AUDIT-04 đầy đủ. Kết quả dựa trên ACL, rule, source, truy vấn DEV chỉ đọc và minh chứng cũ. Không có lần đăng nhập hoặc thử nghiệp vụ mới trong W10-INIT.

| Mảng | Kết luận cần giữ | Việc còn mở |
| --- | --- | --- |
| Inventory chuẩn | Cả sáu tài khoản nội bộ có Inventory User trực tiếp hoặc kế thừa. Các rule chuẩn chủ yếu theo công ty, trong khi DW và NVT cùng công ty. | Chốt có cần giới hạn quyền toàn hệ thống theo kho hay chỉ theo nghiệp vụ GS25. Kiểm cả quyền tạo/xác nhận chứng từ chuẩn ngoài DX. |
| Quyền kiêm nhiệm | DW ID 7 còn Date Check User và có nháp DC-023. Purchase/POS/Product có quyền ngoài vai trò đã mô tả ở một số tài khoản. | Xác minh nhiệm vụ và cách bàn giao nháp. Không tự thu hồi quyền. Phân biệt ACL cấp model với quyền thực hiện cụ thể. |
| Ngoại lệ và chứng cứ | Receiving kiểm vai trò, tuyến, trạng thái và phiên bản sau khóa. Luồng attachment ngoại lệ có kiểm quyền. | Kiểm quyền tải theo đúng hồ sơ và actor. Chốt quyền tách người duyệt và người thực thi khi nghiệp vụ yêu cầu. |
| POS và DX | Có unique khóa bán đã xử lý, khóa lập DX theo công ty và kiểm lại nguồn DW trước đặt hàng. | Khóa nghiệp vụ vẫn chưa nhận biết dữ liệu POS đã phản ánh trong SOH. Ghi rõ phạm vi kiểm soát lô khi không có bố trí kệ. |
| Liên kết kho | DX liên kết picking và move. Receiving tách lượng đủ căn cứ, hàng giữ vật lý và cách ly, giữ lô và HSD. | Tất toán thiếu chuyến gốc. Phân biệt backorder và giao bù với kết luận đối soát. |
| Tồn và hạn dùng | Bộ lọc lô đủ điều kiện của kệ/POS không thay thế quy tắc tính forecast chuẩn hoặc tồn kệ vật lý. | Thiết kế cách dùng tồn đủ điều kiện cho nhu cầu GS25, nghĩa vụ đang mở và khả năng cấp hàng DW. |
| Date Check | Quản lý thao tác xử lý trên hệ thống. Cảnh báo HSD gửi quản lý, thông báo kết quả ở mốc đã xử lý. | Chốt actor, thông báo sau duyệt và người nhận nhắc lại. |

AUDIT-04 ghi nhận 11 phép đọc đối chiếu không thấy sai lệch trong các điều kiện đã kiểm và 433 ràng buộc trên bảng `gs25_*` đã được PostgreSQL xác thực. Điều đó không thay thế kiểm thử quyền thực tế, rollback hoặc mọi tranh chấp liên Add-on.

Căn cứ theo từng nhóm ở [rule Inventory/Receiving](../../custom_addons/gs25_receiving/security/security.xml), [rule Date Check](../../custom_addons/gs25_date_check/security/security.xml) và [chốt xuất DW](../../custom_addons/gs25_replenishment/models/stock_picking.py).

## Ma trận tài khoản mục tiêu đã duyệt

| Tài khoản | Vai trò mục tiêu | Xác minh tại W10-SEC |
| --- | --- | --- |
| Quỳnh Trang | Admin | Dữ liệu gốc, kỹ thuật và điều chỉnh kiểm kê DW theo thẩm quyền hiện có. Các điều kiện nghiệp vụ tiếp tục áp dụng. |
| Quỳnh Anh | Quản lý NVT | Quyết định/thẩm quyền NVT, báo cáo và cấu hình nghiệp vụ trong kho. |
| Việt Hoài | Nhân viên NVT | Quyền tác nghiệp thường lệ và ghi đếm trong phạm vi. |
| Kim Liên | Nhân viên NVT | Rà quyền POS dư thừa theo nhiệm vụ thực tế. |
| Kiều Linh | Nhân viên NVT | Rà quyền quản lý sản phẩm dư thừa theo nhiệm vụ thực tế. |
| Trịnh Điệp | Nhân viên DW | Rà Date Check User tại NVT, bảo toàn hồ sơ và lịch sử DC-023. |

Ma trận trên là **APPROVED DESIGN**, chưa áp vào tài khoản. Phạm vi đọc chéo chỉ phục vụ dữ liệu khả dụng hay chứng từ liên quan. Hai nhánh FIX-02 dùng thẩm quyền thích hợp sau khảo sát chứng từ, không thêm cấp Admin bắt buộc. Điều chỉnh kiểm kê DW nằm ở SEC-04. Các kiểm soát của W10-SEC gồm quyền kế thừa, đi vòng Inventory, attachment/chatter, RPC và phân quyền báo cáo. RC01 đã kiểm thử vai trò chuẩn bị/trả hàng, không đại diện toàn bộ ma trận.
