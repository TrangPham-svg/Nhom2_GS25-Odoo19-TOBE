# B2 – Báo cáo tích hợp và kiểm thử

Ngày 16/12/2026. Nhánh `ui_workspace_b2`, xuất phát từ B1 `32049f073dd89ac4049454ff6c3feaa65bf72565`. Commit chứa báo cáo này là điểm bàn giao B2. Cơ sở dữ liệu thử thao tác `gs25_workspace_b2`, hồi quy `gs25_workspace_b2_regression`. [Workspace B2 cách ly](http://127.0.0.1:18231/odoo/gs25-workspace).

| Add-on | Phiên bản |
| --- | --- |
| Replenishment | 19.0.17.0.5 |
| Receiving | 19.0.24.0.6 |
| Date Check | 19.0.14.0.3 |
| Dashboard | 19.0.1.0.3 |

## Phần tích hợp

- Từ hàng đợi DX, chạy kiểm tồn và mở nháp trong Workspace. Tìm tên/mã/barcode, chọn dòng qua trang và bộ lọc, cập nhật số liệu, gửi hoặc gửi lại, xóa nháp đủ điều kiện.
- Cửa hàng trưởng dùng ngăn phải để điều chỉnh lượng duyệt, duyệt, trả bổ sung, từ chối, đặt và hủy theo điều kiện hiện có. Các quyết định lý do dùng modal gốc và quay về DX. Chatter đầy đủ mở từ đúng phiếu gốc.
- Tổng quan DX lấy danh tính, người lập, kho, mốc và lý do có thật. Tiến độ theo SKU và bảng chuyến dùng chứng từ nguồn, ĐVT, đếm và QC đã xác nhận; hiển thị số theo phạm vi đọc. Bảng chuyến tách mốc xuất và bàn giao, lịch dự kiến theo chứng từ, ngăn đọc lô/HSD và nguồn liên kết.
- B2 thêm adapter RPC có danh sách hành động cố định, kiểm record/ACL/rule theo actor và gọi các phương thức nghiệp vụ hiện có. Không có migration hay schema mới. Quyết định B0 về sửa lượng đề nghị, quyền sửa phiếu trả bổ sung, ba mức bao bì và 15 mã `PENDING_SOURCE` tiếp tục chờ.
- Tệp source thay đổi gồm hai manifest; `gs25_receiving/models/__init__.py`, `workspace.py`, `workspace_replenishment.py`; bộ `workspace.js/xml/scss` trong Replenishment. Date Check và Dashboard được dùng để kiểm hồi quy.

## Kiểm thử

| Ca | Kết quả và bằng chứng |
| --- | --- |
| Registry và nâng hai add-on cách ly | PASS. `upgrade.log`, `versions.txt`. |
| Một DX có 100 dòng sản phẩm | PASS ORM. Phân trang 25 dòng, trang thứ tư và barcode cuối trả đúng kết quả. `fixture-orm.json`. PASS Chrome ở 1366×768/1920×1080. Mở trang cuối, tìm barcode, giữ lựa chọn qua bộ lọc, bỏ đúng một dòng và kiểm còn 99. `browser-tables.json`. |
| Đọc tổng sản phẩm/chuyến | PASS ORM cho dữ liệu ký hiệu từ bản sao và Chrome mở drawer từ bảng chuyến. `fixture-orm.json`, `ordered-by-product.png`, `ordered-trips.png`. Số chờ xuất dựa trên move đang mở trong phạm vi đọc, không tự tính từ lượng xuất đã thấy. |
| Quyền âm, chéo công ty | PASS ORM. Sáu ca NV/DW/người ngoài nhóm, ID dòng ngoài phiếu và gửi phiếu rỗng. Ca lý do điều chỉnh rỗng bị chặn. Ba ca chéo công ty gồm đọc, ghi và đổi context ngoài group. `fixture-orm.json`, `cross-company.json`. Chrome từ chối DW khi mở URL DX thẳng. `legacy-smoke.json`. |
| Vòng đời và giao dịch đồng thời | PASS ORM. Gửi, lưu mã khi trả/gửi lại, bám wizard gốc, chặn xóa dòng khi đã trả, chỉnh lượng duyệt có vết chatter, duyệt. Hai giao dịch xác nhận đặt đồng thời có một thành công và một bị chặn, tạo đúng hai chứng từ liên kết của fixture (một phiếu xuất, một phiếu nhận). `workflow-orm.json`. Chrome kiểm tạo/gửi DX-012, lưu điều chỉnh, trả bổ sung, gửi lại và duyệt. DX-013 một sản phẩm đủ nguồn qua duyệt/đặt trong Workspace, sinh một DW/OUT và một NVT/IN. `browser-order.json`, `browser-dx-postconditions.txt` và ảnh modal. |
| Hồi quy code nghiệp vụ | PASS. Bộ test Replenishment, Receiving, Date Check chạy trên clone hồi quy với **195 ca, 0 failed, 0 errors**. `regression.log`. PASS Chrome smoke Replenishment, Receiving, Date Check và Dashboard. `legacy-smoke.json`. |
| Vòng đời chỉ báo RPC | PASS. Làm chậm RPC có kiểm soát, thấy chỉ báo Workspace và chỉ báo toàn cục, rồi cả hai tắt khi dữ liệu về. Browser ghi 19 phản hồi Workspace, 0 request Workspace mở và 0 exception ở lượt bảng/drawer/load. Ảnh cũ B1 không có trace để quy cho RPC cụ thể. `rpc-lifecycle.json`, `rpc-loading-controlled.png`, `rpc-loading-cleared.png`. |
| Phạm vi bảo toàn | PASS. B1 đối chiếu giữ 11 checksum nghiệp vụ và định nghĩa cột. Database B2 có thay đổi dự kiến do fixture, gửi/duyệt/đặt và chạy test trong clone. `b1-baseline-fingerprint.log`. |
| Thời gian thao tác và tải theo ngưỡng UAT | PARTIAL. ORM đo 8 mẫu/ca, trung vị trang đầu 23,94 ms và trang cuối 20,56 ms trên DX còn 99 dòng sau xóa thử. Lượt đọc từ browser qua relay có overhead riêng. Chưa có ngưỡng UAT hoặc phép đo đối chứng đủ để tuyên bố giảm thời gian. `server-read-samples.json`. |
| Ma trận toàn tuyến | CHƯA HOÀN TẤT. Nhiều lô Receiving, giao bù/nguồn ghép/quyền kiêm nhóm và nghiệp vụ B3–B5 tiếp tục theo kế hoạch B6. |

Ảnh và log ở `C:/Users/PC/AppData/Local/Temp/gs25-b2-evidence`. Các lượt sửa và chạy lại có log riêng. Lượt đầu sửa phím Escape theo API OWL. Lượt mở modal lifecycle phát hiện action object cần khai báo view form khi gọi từ client action. Kịch bản sau chờ badge/action cập nhật trước khi bấm tiếp. Dữ liệu thử được giữ trong các database cách ly. Các ca đã tạo chứng từ/tồn fixture có audit theo action gốc và không dùng làm số tồn baseline.

## Rollback

Ngừng thao tác thử. Giữ dữ liệu và log B2 để đối chiếu. Dùng commit B1 hoặc hoàn nguyên commit B2 trên nhánh tích hợp và dựng clone từ cặp dump/filestore trước B2. Dump gốc B2 trong PostgreSQL container thử nghiệm tại `/tmp/gs25-b2-before.dump`, filestore nguồn từ bản sao B1. Kiểm registry, phiên bản, ACL, liên kết và tồn kho trước khi mở lại. Giao dịch đã sinh trong clone được phục hồi bằng snapshot thay vì đảo stock moves từng dòng.

[Báo cáo thuật toán](B2_ALGORITHM_REVIEW.md) · [Kế hoạch B3–B6](B3_B6_ACCELERATION_PLAN.md) · [Kế hoạch B2 đã duyệt](B2_IMPLEMENTATION_PLAN.md).
