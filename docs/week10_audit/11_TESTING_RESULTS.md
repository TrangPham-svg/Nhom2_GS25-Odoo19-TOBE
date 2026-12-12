# Kết quả kiểm thử

## Tuần 10

| Đợt | Phạm vi | Trạng thái | Bằng chứng |
| --- | --- | --- | --- |
| W10-INIT | Kiểm tra khởi tạo | Đã kiểm tra Git, manifest và bộ tài liệu. Đây là kiểm tra hành chính, không phải bộ test Odoo. | [Nhật ký](10_IMPLEMENTATION_LOG.md) |
| W10-INIT | Backend, quyền, đồng thời, Chrome, upgrade | NOT_RUN | Phạm vi W10-INIT chỉ cho phép khởi tạo nhánh và tài liệu. |
| Các đợt sau W10-CORE01 | Các ca trong kế hoạch | NOT_RUN | Ngoài phạm vi. |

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

## W10-CORE01

Kết quả cuối trên Odoo 19 và PostgreSQL cách ly, database `gs25_w10_rp01_week7`. ORM **111 PASS, 0 FAIL, 0 BLOCKED**. PostgreSQL độc lập **13 PASS, 0 FAIL, 0 BLOCKED**. Các nhóm bên dưới liên kết bằng chứng, không cộng trùng vào tổng ca.

| Nhóm | Kết quả | Bằng chứng |
| --- | --- | --- |
| A/B · Tồn và loại trừ | PASS | Cây tồn NVT có 23 đơn vị: 10 hết hạn đồng thời có Scrap nháp, 10 thiếu HSD và 3 còn hạn, trong đó 1 đã duyệt loại bỏ. Tồn đủ điều kiện và khả dụng đều là 2. Hàng cách ly giữ nguyên. Kiểm cam kết xuất và giữ chỗ qua ca RC5. |
| C · Min–Max và chứng từ | PASS | NVT có 8, cần 32, DW đủ 25, thiếu 7. DX nháp không tính nhập và chặn lập trùng. Hủy chứng từ bỏ khỏi dự báo. Trong chuỗi cung ứng, 30 thực xuất, 25 đếm, 22 đạt QC: lượng dự kiến theo đúng bước và sang tồn thực khi NVT/STOR done. Giữ 5 tại trung chuyển và nghĩa vụ SL. |
| D · Kho tổng | PASS | 75 vật lý gồm 30 dưới ngưỡng HSD, 20 tại khu trả và 25 nguồn hợp lệ. Thực hiện giữ nguồn khi đặt trên luồng chuẩn DW → NVT. |
| E · Kệ | PASS | Tồn kệ 6 vật lý, 1 đủ điều kiện, nhu cầu 7, có thể chuyển 4 và thiếu 3. Điều chuyển đang giữ 4 được tính đúng, khi done không còn tính dự kiến. Hồi quy RC9 gồm 200 định mức, hai bộ lọc và sắp xếp trực tiếp trong 4,566 giây ở fixture. |
| F · POS | PASS | Giữ hồi quy POS lịch sử, chống trùng và báo cáo của W10-RP01. Cả hai nhánh POS ghi tồn dùng nguồn hợp lệ, có FEFO, kiểm tra khi thiếu tồn và không lấy bù từ lưu trữ khi có kệ. |
| G · Đồng thời | PASS | 3 ca POS có kệ, 3 ca POS dự phòng, 6 ca lập/xác nhận kệ hoặc tranh chấp giữ chỗ với Scrap/cấu hình và 1 ca đặt hàng DW. Hai giao dịch đặt 16 trên nguồn DW 25 tạo một đơn, giữ 16 và còn 9 khả dụng. |
| H · Nâng cấp | PASS | Nâng cấp phối hợp từ Replenishment 19.0.11.0.0 và Receiving 19.0.15.0.0. Registry nạp thành công, Date Check giữ 19.0.10.0.0. Fingerprint POS đã phân loại khớp trước–sau `8e768064ace46241ee0af182b10bfd43`. |
| I · Chrome | PASS | Quản lý thấy tồn hợp lệ và thiếu nguồn DW trên DX, báo cáo kệ chỉ đọc. Nhân viên thấy nút lập phiếu trên màn hình nghiệp vụ và mở xem trước 4 đơn vị. |

Bằng chứng ngoài Git tại `%TEMP%\gs25-w10-core01-chrome-vrudc9yr`, gồm log nâng cấp, log ORM và bốn ảnh Chrome. Nhật ký 13 ca cạnh tranh tại `%TEMP%\gs25-w10-core01-concurrency-final.txt`. Hai ca cũ mô phỏng POS rút trực tiếp từ lưu trữ khi kệ đang hoạt động được thay bằng nhóm POS theo nghiệp vụ RC11 hiện hành. Không suy rộng kết quả từ fixture sang nghiệm thu DEV.

## Bằng chứng lịch sử dùng tham chiếu

| Nguồn | Kết quả đã được trích tại AUDIT-02/04 | Giới hạn |
| --- | --- | --- |
| gs25-ux02-regression-final-20261205-144515.log:434 | 141 test, 0 fail, 0 error. | Lần chạy Replenishment/Receiving trước bản chốt. |
| gs25-week7-orm-20261205-205033.log:197 | 34 test, 0 fail, 0 error. | Nhóm ca Receiving được chọn. Không suy rộng sang các ca tuần 10. |
| gs25-date-expiry-view-orm-20261205-194652.log:281 | 15 test, 0 fail, 0 error. | Nhóm ca Date Check. |
| gs25-rc11-race-20261205-115735.log:34–42 | Ghi PASS cho cạnh tranh tồn POS, cùng file và cùng khóa bán. | Không bao phủ mọi tranh chấp POS/kệ/Receiving/Date Check. |
| Smoke triển khai tuần 7 | Có registry, phiên bản, đối chiếu dữ liệu và Cron theo biên bản triển khai. | Là bằng chứng vận hành lịch sử, không phải regression hoặc kết quả tuần 10. |

Tên log là để tra theo dẫn chứng cũ. Chưa sao chép log hoặc dữ liệu vận hành vào repository. Khi cần tái kiểm nguồn, yêu cầu bản log hoặc biên bản gốc nếu không còn truy cập được. Không cộng các đợt test có phạm vi chồng lấn.
