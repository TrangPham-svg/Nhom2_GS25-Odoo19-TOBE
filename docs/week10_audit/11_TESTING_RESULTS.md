# Kết quả kiểm thử

## Tuần 10

| Đợt | Phạm vi | Trạng thái | Bằng chứng |
| --- | --- | --- | --- |
| W10-INIT | Kiểm tra khởi tạo | Đã kiểm tra Git, manifest và bộ tài liệu. Đây là kiểm tra hành chính, không phải bộ test Odoo. | [Nhật ký](10_IMPLEMENTATION_LOG.md) |
| W10-INIT | Backend, quyền, đồng thời, Chrome, upgrade | NOT_RUN | Phạm vi W10-INIT chỉ cho phép khởi tạo nhánh và tài liệu. |
| W10-RP01 và các đợt sau | Các ca trong kế hoạch | NOT_RUN | Chưa có lần chạy tuần 10. |

## Bằng chứng lịch sử dùng tham chiếu

| Nguồn | Kết quả đã được trích tại AUDIT-02/04 | Giới hạn |
| --- | --- | --- |
| gs25-ux02-regression-final-20261205-144515.log:434 | 141 test, 0 fail, 0 error. | Lần chạy Replenishment/Receiving trước bản chốt. |
| gs25-week7-orm-20261205-205033.log:197 | 34 test, 0 fail, 0 error. | Nhóm ca Receiving được chọn. Không suy rộng sang các ca tuần 10. |
| gs25-date-expiry-view-orm-20261205-194652.log:281 | 15 test, 0 fail, 0 error. | Nhóm ca Date Check. |
| gs25-rc11-race-20261205-115735.log:34–42 | Ghi PASS cho cạnh tranh tồn POS, cùng file và cùng khóa bán. | Không bao phủ mọi tranh chấp POS/kệ/Receiving/Date Check. |
| Smoke triển khai tuần 7 | Có registry, phiên bản, đối chiếu dữ liệu và Cron theo biên bản triển khai. | Là bằng chứng vận hành lịch sử, không phải regression hoặc kết quả tuần 10. |

Tên log là để tra theo dẫn chứng cũ. Chưa sao chép log hoặc dữ liệu vận hành vào repository. Khi cần tái kiểm nguồn, yêu cầu bản log hoặc biên bản gốc nếu không còn truy cập được. Không cộng các đợt test có phạm vi chồng lấn.
