# Khoảng cách TO-BE tại baseline tuần 7

Nguồn chính là AUDIT-02 trên commit tuần 7. Mức đáp ứng theo phạm vi nghiệp vụ, độc lập với kết quả chạy test.

| Add-on | IMPLEMENTED | PARTIAL | DIFFERENT | MISSING | EXTERNAL | UNVERIFIED | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Replenishment | 14 | 3 | 1 | 0 | 0 | 0 | 18 |
| Receiving | 26 | 0 | 0 | 0 | 1 | 0 | 27 |
| Date Check | 9 | 7 | 3 | 3 | 0 | 0 | 22 |
| Tổng | 49 | 10 | 4 | 3 | 1 | 0 | 67 |

| Quy trình | Đã có ở tuần 7 | Khoảng cách mang sang tuần 10 |
| --- | --- | --- |
| Đặt bổ sung | CSV POS, kiểm trùng đã ghi, Min–Max theo forecast chuẩn, DX, duyệt và chứng từ nội bộ DW–NVT. | Tách POS lịch sử khỏi ghi tồn. Dùng nhu cầu GS25 theo tồn đủ điều kiện. Ghi nhận DW tiếp nhận, kiểm hàng, HSD và bàn giao trước xuất. |
| Nhập kho và kiểm đếm | Chốt đếm, QC, SL/KĐ, NVT/IN–NVT/STOR, cách ly, phản hồi và trả DW, bổ sung kệ theo FEFO. | Hoàn tất nghĩa vụ thiếu chuyến gốc sau RC23. Bổ sung kiểm soát chứng cứ, QC theo lượng và nhu cầu kệ theo tồn đủ điều kiện. |
| Hạn sử dụng | Kiểm tra theo lô, duyệt và xử lý, Scrap chuẩn, nhắc kiểm tra lại và cảnh báo QL. | Lịch kiểm tra định kỳ ban đầu, kết quả bình thường theo lượt, quyền thực hiện và các mốc thông báo. DC-02 đến DC-05 chưa chốt tại mốc audit tuần 7. |

AUDIT-02 đánh giá Receiving theo 27 bước đến hoàn tất nhập và các bước chờ phản hồi. Khoảng trống **đóng đối soát thiếu** vẫn tồn tại và được phản ánh qua RP18 và backlog RC-01. DX là cung ứng nội bộ, không phải Purchase Order. Bàn giao, vận chuyển và kiểm tra vật lý là công việc của người thực hiện, hệ thống lưu căn cứ và trạng thái.

## Đối chiếu sau checkpoint RC01

| Quy trình | Bằng chứng tuần 10 | Khoảng trống còn theo dõi |
| --- | --- | --- |
| Đặt bổ sung | W10-RP01 và CORE01 đã kiểm thử cách ly POS lịch sử, nguồn tồn và nhu cầu. | Kiểm trước xuất, checklist và bàn giao DW thuộc RP-03. |
| Nhập kho | RC01 đã kiểm thử cách ly đếm lại, nhập phần đạt, xử lý từng phần và tách giao bù. RC01B bổ sung hiệu chỉnh xuất ghi thừa từ trung chuyển về DW. | Ghi giảm thất thoát trung chuyển còn BLOCKED. Kiểm đếm, video và ba nhóm lượng QC theo RC-02/03. |
| Hạn sử dụng | Source DC vẫn ở 19.0.10.0.0; CORE01 đọc lượng được duyệt loại bỏ. | DC-01–05, cách ly dùng chung, ma trận SEC và Dashboard đã duyệt thiết kế, chưa hoàn tất triển khai. |

Giữ thống kê 67 mục là số liệu AUDIT-02 tại tuần 7. Đối chiếu từng mã với bản TO-BE gốc còn **PENDING_SOURCE**.
