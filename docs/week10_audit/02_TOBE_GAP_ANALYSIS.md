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
| Hạn sử dụng | Kiểm tra theo lô, duyệt và xử lý, Scrap chuẩn, nhắc kiểm tra lại và cảnh báo QL. | Lịch kiểm tra định kỳ ban đầu, kết quả bình thường theo lượt, quyền thực hiện và các mốc thông báo. DC-02 đến DC-05 chưa chốt. |

AUDIT-02 đánh giá Receiving theo 27 bước đến hoàn tất nhập và các bước chờ phản hồi. Khoảng trống **đóng đối soát thiếu** vẫn tồn tại và được phản ánh qua RP18 và backlog RC-01. DX là cung ứng nội bộ, không phải Purchase Order. Bàn giao, vận chuyển và kiểm tra vật lý là công việc của người thực hiện, hệ thống lưu căn cứ và trạng thái.
