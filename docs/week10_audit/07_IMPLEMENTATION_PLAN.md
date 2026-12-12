# Kế hoạch triển khai tuần 10

| Thứ tự | Đợt | Phạm vi hoặc cổng quyết định |
| ---: | --- | --- |
| 1 | W10-INIT | Nhánh và tài liệu. Dừng sau bàn giao để chờ xác nhận. |
| 2 | W10-RP01 | An toàn POS CSV. Chốt biểu diễn mục đích, trạng thái, khóa trùng và xử lý batch cũ. |
| 3 | W10-CORE01 | Tồn đủ điều kiện và nhu cầu RP/kệ. Chốt công thức và phụ thuộc trước khi sửa. |
| 4 | W10-RC01 | Đối soát thiếu và thực thi ngoại lệ. Chốt chứng từ theo căn cứ, giữ nghĩa vụ chuyến gốc. |
| 5 | W10-RP02 | Tiếp nhận yêu cầu, kiểm tra và bàn giao DW. Tận dụng DW/OUT. |
| 6 | W10-RC02 | Kiểm đếm, QC và chứng cứ. Chốt video, dữ liệu ba nhóm lượng và quy tắc áp dụng với hồ sơ cũ. |
| 7 | W10-UX01 | Hoàn thiện thao tác, nhãn và bố cục theo UX-STD. |
| 8 | Date Check | Chờ quyết định còn mở, không tự triển khai DC-02–DC-05. |
| 9 | Phân quyền tổng thể | Chờ thống nhất quyền chuẩn, phạm vi kho, điều chỉnh tồn và thẩm quyền ngoại lệ. |
| 10 | Kiểm thử tích hợp, triển khai DEV và nghiệm thu | Cần môi trường cách ly và phê duyệt triển khai riêng. |

Receiving ở baseline phụ thuộc Replenishment. Vị trí kệ và ngoại lệ có logic ở Receiving, tình trạng chờ loại bỏ có logic ở Date Check. Không giả định Replenishment có thể khai báo phụ thuộc ngược vào Receiving. Khi phát hiện phụ thuộc mới hoặc vòng, báo cáo phương án và tác động trước khi đổi thứ tự hay kiến trúc.

Giữ commit và module tuần 7 làm điểm so sánh. Khi được phép triển khai, xác minh backup database và filestore cùng mốc, source/image, quy trình rollback, phép đối chiếu dữ liệu, chứng từ và Sequence. Nâng cấp ba module phối hợp khi được phê duyệt. Kiểm tra registry, quyền, HTTP/assets và các dữ liệu đại diện. W10-INIT không tạo môi trường, chạy upgrade hoặc thay cấu hình.
