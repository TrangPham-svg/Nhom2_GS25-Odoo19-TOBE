# Dữ liệu và cấu hình baseline

Nguồn là AUDIT-03 đọc `gs25_mis_dev` ngày 12/12/2026, khoảng 01:55–02:01 giờ Việt Nam. Đây là mốc lịch sử, không phải số mới đo trong W10-INIT.

| Nhóm | Mốc audit và cách sử dụng |
| --- | --- |
| Danh mục | 200 SKU GS25 và 1 Tiền tip không quản lý tồn. 200 SKU có metadata ảnh. Barcode khớp 200/200 với workbook SOH, tên chuẩn hóa khớp 197/200. GS25-0007 khác mô tả hương vị và cần xác minh trước khi sửa. |
| Kho | DW và NVT cùng công ty. NVT nhập hai bước, có lưu trữ và kệ FEFO. Cách ly nằm ngoài tồn bán. Hàng trả DW nằm ngoài tồn cấp hàng DW. |
| Min–Max và kệ | 200 quy tắc GS25 và 200 định mức kệ hoạt động. 199 quy tắc Min–Max chỉ định tuyến DW–NVT, GS25-0007 để trống tuyến. Công thức hiện hành dùng forecast chuẩn hoặc tồn vật lý kệ theo từng luồng. |
| POS lịch sử | POS-007/008 đều đã kiểm tra, chưa ghi tồn, lần lượt 169 và 173 dòng hợp lệ. Hai batch được xác định là lịch sử đã phản ánh trong SOH, không dùng để ghi tồn lại. |
| Cung ứng và ngoại lệ | SL-00001 thuộc DX-004 / NVT/IN/00009, xuất 13, đếm 11, thiếu 2, trung chuyển 13 và giữ chỗ 13 tại mốc đọc. Phương án đối soát 2 chưa hoàn tất. KD-00001 đã hoàn tất trả 2 về DW, còn 8 ở lưu trữ NVT và 0 tại cách ly của lô liên quan. |
| Date Check | 190 lô còn tồn bán tại mốc đọc, trong đó 71 hết hạn, 976 đơn vị hết hạn, 405 đơn vị hết hạn trên kệ. Bảy phiếu đã xác nhận cùng lô hết tồn. DC-008, DC-009 và DC-023 là dữ liệu lịch sử cần giữ nguyên. |
| Tự động hóa | Hai Cron Date Check bật. Một Cron Replenishment và ba Cron Receiving tắt ở mốc AUDIT-03/04. Không suy ra mốc Cron hiện tại từ tài liệu này. |

Không cần nhập lại SOH, POS lịch sử, danh mục, tồn đầu hoặc lô hàng chỉ để phục vụ baseline. Nếu cần dữ liệu cho một ca kiểm thử tuần 10, dùng fixture có nguồn trong môi trường cách ly đã được phê duyệt. Không suy ra dữ liệu mô phỏng là giao dịch thực tế của GS25.

W10-CONSOLIDATE giữ bảng trên như snapshot lịch sử và chuyển việc còn mở vào [backlog DATA](06_IMPROVEMENT_BACKLOG.md#data-và-cấu-hình). POS-007/008 chỉ phân loại lịch sử sau triển khai được duyệt. GS25-0007 chờ đối chiếu SOH và route. DC cũ, Min–Max, route, SL-00001, các hồ sơ mở và Cron không được cập nhật trong gói này.
