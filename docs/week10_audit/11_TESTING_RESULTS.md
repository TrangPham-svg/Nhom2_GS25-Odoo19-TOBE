# Kết quả kiểm thử

## Tuần 10

| Đợt | Phạm vi | Trạng thái | Bằng chứng |
| --- | --- | --- | --- |
| W10-INIT | Kiểm tra khởi tạo | Đã kiểm tra Git, manifest và bộ tài liệu. Đây là kiểm tra hành chính, không phải bộ test Odoo. | [Nhật ký](10_IMPLEMENTATION_LOG.md) |
| W10-INIT | Backend, quyền, đồng thời, Chrome, upgrade | NOT_RUN | Phạm vi W10-INIT chỉ cho phép khởi tạo nhánh và tài liệu. |
| Các đợt sau W10-RP01 | Các ca trong kế hoạch | NOT_RUN | Ngoài phạm vi. |

## W10-RP01

Database `gs25_w10_rp01_week7` trên PostgreSQL cách ly. Cài từ commit chốt tuần 7, tạo fixture bằng ORM và nâng cấp Replenishment từ 19.0.10.0.0 lên 19.0.11.0.0. Tất cả fixture dùng dữ liệu tổng hợp.

| Ca | Kết quả | Kiểm tra chính |
| --- | --- | --- |
| A01–A03 | PASS | Nháp không có mục đích mặc định, kiểm tra hoặc xác nhận bị chặn khi chưa phân loại, CSV lịch sử đi qua parser chung. |
| A04–A05 | PASS | Xác nhận lịch sử có người và thời điểm. Số picking, move, move line, đề xuất, quant và giữ chỗ không đổi. |
| A06–A08 | PASS | Backend chặn ghi tồn từ lịch sử, đổi mục đích sau xác nhận và xác nhận lần hai. |
| A09 | PASS | Tập dữ liệu báo cáo loại dòng lỗi, dòng trùng và phiếu đang chờ. Pivot kiểm tra tổng theo đơn vị tính. |
| B01–B03 | PASS | Luồng xuất bán giữ số lượng, vị trí, vết lô và chặn cập nhật lại. |
| B04–B05 | PASS | Thiếu tồn rollback cả file. Hồi quy RC11 xác minh FEFO, lô hết hạn, giữ chỗ, cách ly và lô bị chặn. |
| C01–C05 | PASS | Chống trùng trong batch, giữa các batch cùng loại và cả hai hướng chéo loại. |
| C06–C07 | PASS | Hai kết nối PostgreSQL với snapshot độc lập. Lịch sử thắng; phiếu ghi tồn nhận lỗi trùng. Cả dòng trùng và dòng hợp lệ khác ở giao dịch thua vẫn chờ xác nhận, không có picking hoặc biến động tồn. |
| D01–D02 | PASS | Registry nâng cấp thành công. Hai batch đã ghi tồn giữ nguyên mã, trạng thái, phiếu xuất và số lượng. |
| D03–D04 | PASS | Nháp/checked chưa phân loại bị chặn ghi tồn. Hai batch mô phỏng POS-007/008 xác nhận lịch sử đúng 169 dòng/207 và 173 dòng/196. |
| D05–D06 | PASS | Tổng 342 dòng/403. NVT giữ 493, khách hàng giữ 7, giữ chỗ bằng 0 và ba loại chứng từ kho đều giữ số lượng bản ghi 2. Số kế tiếp Sequence POS giữ 6 ngay sau nâng cấp, trước khi chạy thêm fixture. |
| E01–E03 | PASS | Quản lý được thực hiện, nhân viên chỉ đọc và DW bị chặn. |
| E04–E06 | PASS | Chrome với tài khoản quản lý fixture kiểm tra hai nút trên phiếu Checked, List thể hiện hai mục đích và Pivot tổng 411 cho toàn bộ các giao dịch hợp lệ của fixture. |

Tổng tiêu chí W10-RP01: **33 PASS, 0 FAIL, 0 BLOCKED**. Bộ ORM chạy riêng **60 ca**, gồm 5 ca POS/kệ của Receiving. Hai số này có phạm vi chồng lấn và không cộng với bằng chứng tuần trước.

Bằng chứng CLI trong container cách ly `gs25-fix-deploy-01-odoo`: `/tmp/gs25-w10-rp01-upgrade.log`, `/tmp/gs25-w10-rp01-orm-complete.log` và `/tmp/gs25-w10-rp01-verify.log`. Ảnh Chrome ngoài repository tại `%TEMP%\gs25-w10-rp01-chrome-8fgv8qdz`. DEV và DEMO nằm ngoài phạm vi kiểm thử.

## Bằng chứng lịch sử dùng tham chiếu

| Nguồn | Kết quả đã được trích tại AUDIT-02/04 | Giới hạn |
| --- | --- | --- |
| gs25-ux02-regression-final-20261205-144515.log:434 | 141 test, 0 fail, 0 error. | Lần chạy Replenishment/Receiving trước bản chốt. |
| gs25-week7-orm-20261205-205033.log:197 | 34 test, 0 fail, 0 error. | Nhóm ca Receiving được chọn. Không suy rộng sang các ca tuần 10. |
| gs25-date-expiry-view-orm-20261205-194652.log:281 | 15 test, 0 fail, 0 error. | Nhóm ca Date Check. |
| gs25-rc11-race-20261205-115735.log:34–42 | Ghi PASS cho cạnh tranh tồn POS, cùng file và cùng khóa bán. | Không bao phủ mọi tranh chấp POS/kệ/Receiving/Date Check. |
| Smoke triển khai tuần 7 | Có registry, phiên bản, đối chiếu dữ liệu và Cron theo biên bản triển khai. | Là bằng chứng vận hành lịch sử, không phải regression hoặc kết quả tuần 10. |

Tên log là để tra theo dẫn chứng cũ. Chưa sao chép log hoặc dữ liệu vận hành vào repository. Khi cần tái kiểm nguồn, yêu cầu bản log hoặc biên bản gốc nếu không còn truy cập được. Không cộng các đợt test có phạm vi chồng lấn.
