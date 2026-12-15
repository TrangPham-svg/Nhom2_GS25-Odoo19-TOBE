# B1 – Kết quả kiểm thử

Chạy ngày 15/12/2026 trên bản sao Odoo 19 Community. Tài khoản nghiệp vụ thuộc database clone, đăng nhập qua Odoo. Tài khoản ngoài nhóm được tạo riêng trên bản sao. PASS chỉ áp dụng cho từng dòng bằng chứng.

| Ca | Phương thức | Kết quả | Bằng chứng |
| --- | --- | --- | --- |
| Phục hồi và nâng cấp hai add-on | Docker, PostgreSQL và HTTP tự động | PASS | Registry nạp 70 module, owner/grant và SHA 1.765 tệp khớp, HTTP 200. `restore.json`, `upgrade.log`, `module-versions.txt`. |
| Nhân viên NVT | Chrome, uid 5 | PASS | Danh sách, `NVT/IN/00012`, bảng kiểm đếm và thu/mở sidebar. |
| Cửa hàng trưởng | Chrome, uid 8 | PASS | Danh sách, `DX-010` và thu/mở sidebar. ORM xác nhận queue duyệt và ngoại lệ. |
| Nhân viên DW | Chrome, uid 7 | PASS | Danh sách và dòng soạn hàng của `DW/OUT/00013`. Queue việc đang soạn rỗng trong bản sao. |
| RPC và ca âm | ORM tự động với tài khoản clone | PASS | Nhóm công việc thực và 11 ca từ chối. `orm-results.json`. |
| Truy cập trực tiếp bị từ chối | Chrome | PASS | DW mở URL phiếu NVT và người ngoài nhóm mở Workspace đều nhận từ chối. |
| Điều hướng và drawer | Chrome | PASS | Đọc Kiểm đếm/Chất lượng, quay lại, reload giữ tab, Escape trả focus, mở form Receiving gốc. |
| Tải, rỗng, lỗi và thử lại | Chrome, chủ động ngắt mạng | PASS | Qua bốn trạng thái, tải lại thành công sau khi khôi phục mạng. |
| Độ phân giải và nội dung dài | Chrome, ba tài khoản | PASS | 1366×768 và 1920×1080, vùng chính không cuộn ngang, ảnh tên hàng/mã lô xuống dòng. |
| Bảng 50 và 100 dòng | Chrome trên clone tải riêng | PASS | Kết quả DX đúng 50/100, trang 25 dòng, sticky header, cuộn trong bảng, điều khiển trên/dưới. Dữ liệu DX tổng hợp dùng riêng cho kiểm thử. Tải 50/100 dòng lô Receiving chưa chạy. `browser-paging.json`. |
| Replenishment cũ | Chrome, tài khoản quản lý | PASS | Mở action và form DX gốc. `browser-legacy.json`. |
| Receiving cũ | Chrome, tài khoản quản lý | PASS | Mở action và form Receiving gốc. `browser-legacy.json`. |
| Date Check cũ | Chrome, tài khoản quản lý | PASS | Tổng quan quản lý hạn sử dụng tải dữ liệu. `legacy-date-check.png`. |
| Dashboard cũ | Chrome, tài khoản quản lý | PASS | Dashboard hiện hành tải dữ liệu. `legacy-dashboard.png`, `browser-dashboard.json`. |
| JavaScript, QWeb, SCSS và RPC | Chrome và log Odoo | PASS | Ba vai trò tải đúng thành phần/SCSS. Chrome ghi 0 exception không bắt ở lượt console riêng. Endpoint đọc, mở form và từ chối đã thực thi. `browser-console.json`, `browser-console-runtime.json`. |
| Tồn kho, chứng từ và định nghĩa cột | SQL tự động trước/sau | PASS | Số dòng và checksum 11 bảng nghiệp vụ khớp. Định nghĩa cột trong schema public khớp. Clone tải có 43 phiếu kho. `fingerprint-*.txt`, `schema-*.txt`, `paging-inventory-counts.txt`. |
| Cảnh báo dữ liệu chưa lưu | Rà soát source | PARTIAL | Có hook xác nhận thoát. B1 chưa có trình ghi để kiểm luồng nhập và hủy thực tế. |
| Nhiều công ty hoặc tổ hợp nhiều quyền | — | CHƯA CHẠY | Ba vai trò thử thuộc một công ty trong bản sao. |
| Hiệu năng và thời gian thao tác | — | CHƯA CHẠY | Bảng dài đã kiểm chức năng. Chưa dùng kết quả đó để suy ra thời gian thao tác. |
| Thao tác ghi B2–B5 và 15 mã thiếu nguồn | — | NGOÀI PHẠM VI / PENDING | Chưa tích hợp nghiệp vụ ghi, giữ trạng thái truy xuất B0. |

Lượt đầu phát hiện lỗi biên dịch SCSS với `min()` khác đơn vị và reload mất khóa tab. Bản cuối tách `width`/`max-width` và đồng bộ state với action Odoo. Ca chạy gộp sau đó gặp xung đột cookie trên hai cổng loopback. Phân trang đã PASS trong phiên trình duyệt riêng của database tải. Kiểm tra dashboard bổ sung chờ dữ liệu tải xong trước khi chụp ảnh.

Upgrade ghi cảnh báo deprecated `odoo.osv`, trùng nhãn field và hai model Receiving cũ được báo thiếu ACL. B1 dùng `odoo.fields.Domain` và giữ khai báo các model/ACL hiện hành. Xem `upgrade.log`.

## Ảnh trên Odoo cách ly

| Vai trò | 1366×768 | 1920×1080 |
| --- | --- | --- |
| Nhân viên NVT | `workspace-nv-1366.png` | `workspace-nv-1920.png` |
| Cửa hàng trưởng | `workspace-ql-1366.png` | `workspace-ql-1920.png` |
| Nhân viên kho tổng | `workspace-dw-1366.png` | `workspace-dw-1920.png` |

Ảnh và log tại `C:/Users/PC/AppData/Local/Temp/gs25-b1-evidence`. Bản ZIP `B1_WORKSPACE_SCREENSHOTS.zip` gồm sáu ảnh theo vai trò và ảnh drawer, ca từ chối, bảng 50 và 100 dòng.
