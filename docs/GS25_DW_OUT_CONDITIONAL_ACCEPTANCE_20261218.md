# GS25 Receiving · Ghi nhận sau duyệt DW/OUT

Ngày 18/12/2026, Trang chấp nhận có điều kiện checkpoint DW/OUT `9ee6437` tại cổng 18250. Bản sửa quyền `abd1387` tiếp tục là tổ tiên của nhánh tích hợp. Header, KPI, thanh tiến trình, việc tiếp theo, tab và phần Chi tiết kho Odoo ở DW/OUT được dùng làm chuẩn đối chiếu cho NVT/IN.

| Hạng mục | Trạng thái và phạm vi |
| --- | --- |
| DW-UI-07 | **PARTIAL**. Đã có bảng nhóm cột và chi tiết lô. Tồn có thể xuất toàn kho và thiếu nguồn cần căn cứ nghiệp vụ riêng. |
| Tên KPI | Mở. Rà lại nhãn đếm SKU và ý nghĩa lượng phân bổ, đã kiểm, đã xuất. |
| Cảnh báo trễ giao | Mở. Dùng mốc giao đã có và điều kiện thỏa thuận, không tự quy chậm trên thời gian mẫu. |
| Lượng backorder | Mở. Đối chiếu phần còn thiếu trên chứng từ nguồn và backorder theo ĐVT, tránh tính trùng. |
| Thiếu nguồn toàn kho | Mở. Dùng căn cứ tồn đủ điều kiện theo quyền; phần chưa phân bổ không chứng minh thiếu nguồn. |
| Khoảng trắng khi in chi tiết | Mở. Rà bản in Odoo và vùng nội dung nới rộng. |
| ĐVT dữ liệu demo | Mở. Rà soát nguồn của Đơn vị, kg và đơn vị bán, tránh sửa hàng loạt để khớp HTML. |

Lượt NVT/IN tập trung vào giao diện, kiểm đếm và QC. Các mục trên chưa được sửa trong lượt này. Không đổi thuật toán, trạng thái hoặc luồng xuất và bàn giao để xử lý các nhận xét giao diện.
