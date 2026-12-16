# Demo nội bộ GS25 Workspace

Ngày 16/12/2026 theo giờ Việt Nam. Dùng ứng viên B6 tại mốc đóng băng 20:00 cho demo 21:00. Đây là demo tiến độ trước hạn nộp chính thức ngày 18/12. [Odoo cách ly](http://127.0.0.1:18232/odoo/gs25-workspace).

| Người trình bày | Tuyến |
| --- | --- |
| Nhân viên NVT | Vào DX-015 để xem lượng đặt, giữ chỗ từ hai lô và chứng từ theo chuyến. Danh sách 100 dòng lô có ở NVT/IN/00012, từ khóa `B6STRESS` để thử tìm lô và phân trang. |
| Kho tổng | Mở DW/OUT/00017 đang chờ nhận việc. Nhu cầu 9 đơn vị. Lô `GS25-B6-DEMO-45` đi trước `GS25-B6-DEMO-70`. Có thể thử checklist hoặc bàn giao thử trên clone. DW/OUT/00015 đã qua ca xuất 6 và tạo backorder DW/OUT/00016. |
| Nhân viên NVT | NVT/IN/00017 có lô QC đang mở. Mở ngăn để xem HSD, lô nguồn và ba nhóm lượng. NVT/IN/00016 và NVT/STOR/00008 đã hoàn tất, dùng để đối chiếu chứng từ. |
| Cửa hàng trưởng | Vào danh sách hồ sơ cần xử lý, mở dòng SL/KĐ và trường nguồn. Có thể xem NVT/IN/00014, tab Nhu cầu lên kệ, để mở wizard xem trước NVT/INT. |

Đường vào trực tiếp để đối chiếu, đăng nhập đúng vai trò:

- [DW/OUT/00017](http://127.0.0.1:18232/odoo/gs25-workspace?gs25queue=dispatch&gs25kind=dispatch&gs25record=54&gs25tab=dispatch_plan)
- [NVT/IN/00017, Chất lượng](http://127.0.0.1:18232/odoo/gs25-workspace?gs25queue=receiving&gs25kind=receipt&gs25record=52&gs25tab=quality)
- [NVT/IN/00014, Nhu cầu lên kệ](http://127.0.0.1:18232/odoo/gs25-workspace?gs25queue=receiving&gs25kind=receipt&gs25record=44&gs25tab=shelf)

Thông tin đăng nhập chỉ dành cho clone loopback, được gửi dưới dạng tệp Windows cục bộ riêng ngoài hồ sơ Git và bộ ảnh. Nếu cần chạy lại trình tự sau khi đã ghi dữ liệu demo, tạo fixture mới hoặc khôi phục snapshot clone. [Báo cáo và rollback](B6_HANDOVER.md).
