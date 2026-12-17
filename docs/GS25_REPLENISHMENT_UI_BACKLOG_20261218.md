# GS25 Replenishment · Backlog UI sau checkpoint 5857552

Nguồn đối chiếu là các mục A–D của biên bản nghiệm thu checkpoint `5857552` và phê duyệt triển khai Receiving ngày 18/12/2026. Mã UI-R01 đến UI-R12 dưới đây ánh xạ theo thứ tự các mục rà soát. UI-R13 giữ nguyên nội dung bổ sung trong phê duyệt. Các mục P1/P2 được giữ lại để xử lý tập trung sau Receiving và Date Check.

| Mã | Ưu tiên | Nội dung và điều kiện đóng | Trạng thái |
| --- | --- | --- | --- |
| UI-R01 | P0 | DX-019 mở DW/OUT/00021. Admin có quyền đọc chứng từ nguồn và form kho nhưng không thuộc scope widget `dispatch`. Gắn widget theo scope đọc máy chủ và xác nhận quyền ghi giữ theo chốt hiện hành. | Có commit sửa `abd1387`. Kết quả theo báo cáo checkpoint Receiving. |
| UI-R02 | P0 | Nghiệp vụ → Việc cần làm. Đối chiếu menu được cấp, action, domain, công ty và trạng thái theo Guided Workflow. | Đã rà soát cấu trúc. Giữ nguyên action và domain. |
| UI-R03 | P0 | Mở từ tab Chứng từ, tab Từng chuyến, smart button Chứng từ cung ứng và URL trực tiếp. Đối chiếu ID công ty/chứng từ và nút theo vai trò. | Kiểm thử lại cùng UI-R01. |
| UI-R04 | P1 | Thu gọn phần chi tiết DX gốc lặp với giao diện mới. Giữ thao tác và các trường riêng của form gốc. | Mở. |
| UI-R05 | P1 | Kiểm tra chiều rộng bảng, tên sản phẩm, tiêu đề và cuộn ngang ở 1366×768 và 1920×1080. | Mở. |
| UI-R06 | P1 | Drawer sản phẩm theo Stitch. Kiểm tra nhãn, phân cấp thông tin, cuộn độc lập và focus. | Mở. |
| UI-R07 | P1 | Tách chờ xuất, xuất một phần và thiếu nguồn có xác minh. Chỉ cảnh báo thiếu khi số liệu hỗ trợ. | Mở. |
| UI-R08 | P1 | Tổng hợp số lượng theo từng ĐVT với ký hiệu rõ ràng và ca có nhiều ĐVT. | Mở. |
| UI-R09 | P2 | Dàn đều thanh tiến trình trên hai kích thước màn hình. | Mở. |
| UI-R10 | P2 | Màu KPI theo trạng thái thực và hệ màu bộ thiết kế. | Mở. |
| UI-R11 | P2 | Thông báo danh sách trống phù hợp từng menu. | Mở. |
| UI-R12 | Liên Add-on | Đối chiếu 6 mẫu DW/OUT và 8 mẫu NVT/IN với form hiện có, và đường đi DX → DW/OUT → NVT/IN. | Đang kiểm thử trong giai đoạn Receiving. |
| UI-R13 | Chờ phân tích | Kiểm tra tồn kho & lập đề xuất. Xác minh nguyên nhân không tạo đề xuất, cải thiện khả năng giải thích kết quả kiểm tra tồn và kiểm thử cơ chế chống tạo trùng khi bấm lại hoặc bấm đồng thời. | Mở. Chưa thay đổi Min–Max, phản hồi hay cơ chế chống trùng. |

## Nghiên cứu sau nghiệm thu

- Tách xuất kho và bàn giao thành hai thao tác độc lập. Cần quyết định thời điểm ghi tồn, vai trò thực hiện, cách xử lý thiếu hoặc bàn giao nhiều đợt, tác động tới NVT/IN, backorder và chứng từ lịch sử. Luồng hiện hành ghi mốc bàn giao khi hoàn tất phiếu xuất có kiểm soát. Phiếu đã xuất không có mốc bàn giao chỉ hiển thị dữ liệu hiện có.
