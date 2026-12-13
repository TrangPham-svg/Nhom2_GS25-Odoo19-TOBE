# Kết quả kiểm thử

## Tuần 10

| Đợt | Phạm vi | Trạng thái | Bằng chứng |
| --- | --- | --- | --- |
| W10-INIT | Kiểm tra khởi tạo | Đã kiểm tra Git, manifest và bộ tài liệu. Đây là kiểm tra hành chính, không phải bộ test Odoo. | [Nhật ký](10_IMPLEMENTATION_LOG.md) |
| W10-INIT | Backend, quyền, đồng thời, Chrome, upgrade | NOT_RUN | Phạm vi W10-INIT chỉ cho phép khởi tạo nhánh và tài liệu. |
| W10-CONSOLIDATE | Rà source, tài liệu, checkpoint và bằng chứng | Đã rà tài liệu | Dùng lại kết quả cách ly RP01/CORE01/RC01, không chạy thêm ca Odoo. |
| W10-RC01B | Chứng từ hiệu chỉnh xuất ghi thừa và khảo sát thất thoát | PARTIAL | Hiệu chỉnh và hồi quy đã kiểm trên bản cách ly. Ghi giảm thất thoát vẫn BLOCKED. |
| W10-RP02 | DW soạn hàng, kiểm tra, bàn giao và NVT tiếp nhận từng chuyến | TESTED ISOLATED | 178 ORM PASS, 0 FAIL. Đồng thời, Chrome và nâng cấp cách ly PASS. |
| W10-RC02 | Kiểm đếm, video SL, QC ba nhóm và quyền minh chứng | TESTED ISOLATED | 180 ORM PASS, 0 FAIL; hai ca PostgreSQL và nâng cấp cách ly PASS. |
| W10-DC | Lịch, kiểm đếm, cách ly, thực hiện và báo cáo | TESTED ISOLATED, upgrade smoke | 187 ORM PASS; 5 kịch bản PostgreSQL PASS; Chrome PASS trong phạm vi bên dưới. |
| W10-SEC | Quyền, tích hợp và kiểm kê | TESTED ISOLATED trong phạm vi bên dưới | 191 ORM PASS, 0 FAIL, 0 lỗi. Chrome PASS với sáu tài khoản fixture. |
| W10-UX | Hồi quy, quyền, nâng cấp và giao diện | TESTED ISOLATED trong phạm vi bên dưới | 191 ORM PASS. Chạy lại 4 ca xem trước bổ sung kệ sau chỉnh bố cục cuối. |
| W10-UX-CLOSEOUT | Locale, bàn phím, kích thước cửa sổ và luồng từ lịch sử Receiving | TESTED ISOLATED trong phạm vi bên dưới | 16 ORM PASS sau hai chỉnh sửa hiển thị. |
| W10-REPORT | Dashboard, KPI, quyền và hiệu năng | TESTED ISOLATED trong phạm vi bên dưới | 31 ORM đạt lượt phối hợp và 34 ORM Receiving đạt lượt cuối. |
| W10-TEST | Hồi quy tổng thể, tích hợp, tải POS và nâng cấp | Kiểm thử cách ly | 192 ca ORM đạt. Các ca độc lập và giới hạn ghi ở mục W10-TEST. |

## W10-UX

- Nâng cấp phối hợp ba Add-on trên `gs25_w10_rp01_week7`, registry nạp Replenishment `19.0.16.0.0`, Receiving `19.0.23.0.0` và Date Check `19.0.13.0.0`. Ba chứng từ 1791, 2426, 2766 còn Done. Hai phiếu DC 280 và 311 còn Done, mỗi phiếu giữ hai chứng từ cách ly và một Scrap. Trạng thái Cron khớp checkpoint.
- **191 ORM PASS, 0 FAIL, 0 lỗi**, gồm hồi quy nghiệp vụ và ma trận quyền W10-SEC. Log `/tmp/gs25-w10-ux-regression.log`. Sau chỉnh chiều rộng bảng lô trong wizard bổ sung kệ, chạy lại **4/4 ca PASS**. Log `/tmp/gs25-w10-ux-shelf-final.log`. Hai log ở container cách ly.
- Kiểm tra cú pháp 4 file Python và 7 XML. Đối chiếu XML ID, menu cha, action, domain và bộ lọc với checkpoint. Nút cách ly DC bám điều kiện đếm đủ của backend. ACL, record rules, nguồn báo cáo, JS và SCSS giữ nguyên.

| Chrome trên database cách ly | Kết quả | Ảnh trong thư mục tạm Windows ngoài repository |
| --- | --- | --- |
| POS và DX. Kiểm hai cảnh báo POS, Pivot lazy load, lọc từ hai dòng còn một và tổng phiếu giữ nguyên. DX ở 1280 × 800. | PASS | `gs25-w10-ux-sec-chrome-1_75xvob` · `anh-pos_record.png`, `anh-pos_live.png`, `hoai-dx-tim-san-pham-1280.png` |
| DW. Kiểm hai hướng dẫn theo trạng thái, checklist, bàn giao và liên kết phiếu nhận. | PASS | `gs25-w10-ux-dw-chrome-r7f3360c` |
| Receiving. Tìm barcode, đếm 10, tải WebM, quản lý phát video, chuyển SL cho DW, ghi QC 7 đạt / 2 không đạt / 1 chờ xác minh và gửi KĐ. | PASS | `gs25-w10-ux-rc02-chrome-8mfenrx9`, `gs25-w10-ux-qc-chrome-v9easnvy` |
| Receiving. Mở trực tiếp từng form dòng KĐ, ghi cách ly vật lý, nhập phần đạt và xác nhận lưu kho trên phiếu fixture 5753. | PASS qua URL form dòng | `gs25-w10-ux-intake-chrome-1adovasv` · `08-nhap-va-cach-ly.png`, `09-da-nhap-phan-dat.png`. Kịch bản bấm từ danh sách lịch sử hết thời gian chờ, chưa xác minh lại đường dẫn đó. |
| Receiving. Wizard bổ sung kệ ở 1280 × 800, xác nhận và mở đúng phiếu điều chuyển. | PASS | `gs25-w10-ux-shelf-chrome-xvs0o2jv` · `hoai-xem-truoc-bo-sung-ke.png`, `hoai-phieu-bo-sung-ke.png` |
| Date Check. Lịch, lượt bình thường, đếm và cách ly theo hai vị trí, quản lý duyệt và xác nhận Scrap. | PASS | `gs25-w10-ux-dc-chrome-ywhsszis` · `03a-huong-dan-kiem-dem.png`, `03-dem-va-cach-ly-theo-vi-tri.png`, `05-scrap-da-xac-nhan.png` |
| Phân quyền bằng sáu tài khoản fixture tương ứng quản trị, quản lý NVT, ba nhân viên NVT và nhân viên DW. Kiểm menu, thao tác trực tiếp bằng JSON-RPC, phạm vi kho và quyền minh chứng. | PASS | `gs25-w10-ux-sec-chrome-1_75xvob` |

Lượt Chrome ban đầu dùng tài khoản fixture en_US. Lượt kiểm tiếp theo dùng vi_VN và ba độ rộng dưới đây. Đối chiếu fingerprint toàn bộ hồ sơ legacy và kiểm tải POS lịch sử thuộc [kế hoạch W10-TEST](08_TESTING_PLAN.md).

## W10-UX-CLOSEOUT

Chrome chạy trên `gs25_w10_rp01_week7`, dùng tài khoản fixture `vi_VN` và múi giờ `Asia/Ho_Chi_Minh`. Kích thước viewport 1280 × 850, 1024 × 850 và 768 × 850. Kết quả closeout ghi riêng với baseline 191 ca.

| Ca | Trạng thái | Kết quả |
| --- | --- | --- |
| UX-C01 · Rà soát scope và nâng cấp cách ly | PASS | 5 Python, 7 XML đạt kiểm tra cú pháp. Ba manifest chỉ thay version so với W10-SEC. XML ID, quyền menu/action, domain và nguồn báo cáo khớp checkpoint. Registry nạp thành công. |
| UX-C02 · Hồi quy bị ảnh hưởng | PASS | 16/16 ORM, 0 lỗi. Gồm TestReceivingShelfPreview, TestReceivingUX và TestWeeklyInspection. Log `/tmp/gs25-w10-ux-closeout-regression.log` trên container cách ly. |
| UX-C03 · Locale vi_VN | PASS | Số lượng đề xuất và dòng FEFO cùng hiển thị `1.234,50 Đơn vị` trên wizard kệ. Date Check hiển thị `10,00`, `Đơn vị`, nhãn `Mã vạch`, `Tổng tồn lúc chụp`. HSD fixture 23/11 lúc 08:30 UTC hiện `15:30 23 thg 11` theo widget Odoo. |
| UX-C04 · Receiving từ danh sách lịch sử | PASS | Chờ list lịch sử nạp xong, mở đúng hai dòng theo lượng 2 và 1. Phiếu fixture 5763 ghi 7 vào lưu trữ, 2 vào tồn cách ly và giữ vật lý 1 chờ xác minh. NVT/IN/00028, NVT/STOR/00005 và NVT/INT/00011 đều Done. Kịch bản cũ bấm trước khi list ổn định. |
| UX-C05 · Tab, Shift+Tab và Escape | PASS | Wizard bổ sung kệ, cách ly và duyệt phương án Date Check lấy focus khi mở. Tab đi theo thứ tự nhập liệu đến nút xác nhận, Shift+Tab quay lại, Escape đóng wizard. |
| UX-C06 · Khôi phục focus sau Escape | PARTIAL | Trong Chrome headless, focus về `BODY` sau khi đóng wizard, dù đã đặt focus vào nút mở trước khi thao tác. Chưa kiểm lại trên Chrome có cửa sổ và chưa tùy biến cơ chế focus chuẩn của Odoo. |
| UX-C07 · DEV, thiết bị thật và phạm vi ngoài closeout | NOT TESTED | Chưa nghiệm thu DEV, thiết bị cảm ứng hoặc trình đọc màn hình. W10-REPORT và tải W10-TEST chưa chạy. |
| UX-C08 · Nhánh xử lý thất thoát vận chuyển của FIX-02 | BLOCKED | Giữ quyết định nghiệp vụ hiện hành về vị trí tổn thất và thẩm quyền ghi giảm. FIX-02 tổng thể giữ PARTIAL. |
| UX-C09 · Enter | PASS | Enter trên nút xác nhận lập phiếu kệ mở đúng phiếu điều chuyển. Date Check xác nhận cách ly, duyệt phương án và báo kết quả bằng Enter, rồi hoàn tất Scrap trên fixture 511 qua vai trò quản lý. |
| UX-C10 · Giao diện ở 1280, 1024 và 768 px | PASS | Cảnh báo POS, form DX, danh sách kiểm đếm và lịch sử Receiving, wizard bổ sung kệ, phiếu và hai wizard Date Check mở được cả ba cỡ. Wizard kệ và DC giữ nút xác nhận trong vùng nhìn ở 768 px. Các bảng nhiều cột cần cuộn ngang. Ở cửa sổ hẹp, truy cập các smart button Receiving đã thu gọn qua mục Thêm. |

Hai lỗi công cụ đã được tái kiểm gồm chuỗi assertion tiếng Việt bị lỗi mã hóa PowerShell và phím Enter qua CDP thiếu sự kiện nhập ký tự. Timeout khi mở action ở cửa sổ hẹp được kiểm riêng vì Odoo có thể gom smart button vào mục Thêm.

Ảnh Chrome ngoài repository tại `%TEMP%\gs25-w10-ux-closeout-shelf-glx2fndg` (POS, DX và wizard kệ), `%TEMP%\gs25-w10-ux-closeout-dc-d7t5m84q` (hai wizard và kết quả Scrap), `%TEMP%\gs25-w10-ux-closeout-intake-06t8svfl` (từ danh sách lịch sử đến nhập và lưu kho), `%TEMP%\gs25-w10-ux-closeout-rc-widths-t3ambv0a` (sáu ảnh kiểm đếm và lịch sử Receiving).

## W10-REPORT

Các ca chạy trên database `gs25_w10_rp01_week7` cách ly, múi giờ Việt Nam, với tài khoản fixture riêng. Lượt 31 ca phối hợp và lượt 34 ca Receiving sau gom truy vấn có ca trùng, không cộng hai lượt thành một tổng.

| Ca | Kết quả | Bằng chứng |
| --- | --- | --- |
| RPT-01 · Cài thành phần chung và nâng cấp phối hợp | PASS | Registry nạp `gs25_dashboard 19.0.1.0.0`, Replenishment `19.0.17.0.0`, Receiving `19.0.24.0.0`, Date Check `19.0.14.0.0`. Log `/tmp/gs25-w10-report-upgrade.log` và `/tmp/gs25-w10-report-regression.log`. |
| RPT-02 · KPI Replenishment | PASS | Đếm dòng POS xác nhận lịch sử cùng điều kiện của báo cáo POS, đối chiếu drill theo ngày. Fixture có nhu cầu/thiếu nguồn, DW bàn giao và NVT hoàn tất. Số chứng từ ghi một lần theo mốc của từng chặng. |
| RPT-03 · KPI Receiving | PASS | Phiếu receipt fixture 5763 thuộc đúng drill-down. Đối chiếu tổng receipt, QC hiện hành, báo cáo tháng trọn, hồ sơ theo trạng thái và các nhóm định mức kệ. QC dùng tỷ lệ SQL View đã có và giữ chốt không cộng lẫn UoM. |
| RPT-04 · KPI Date Check | PASS | Lô hết hạn còn tồn bán có trong drill, lô hết tồn và lô tại DW bị loại. Phiếu đã thực hiện phương án Monitor, lịch quá hạn và lô cách ly có trong đúng nguồn. Quản lý riêng Date Check không có liên kết tới báo cáo Receiving. |
| RPT-05 · Phạm vi công ty và vai trò | PASS | ORM từ chối nhân viên, DW kiêm nhóm quản lý và công ty không được phép. Quản lý và Admin dùng quyền gán trên fixture. Dashboard đọc nguồn bằng quyền actor, giữ ACL và record rules. |
| RPT-06 · Kỳ rỗng, kỳ đảo ngược và drill-down | PASS | Kiểm kỳ rỗng, dữ liệu nguồn, UTC đầu ngày theo múi giờ tài khoản, số dòng trong domain của các thẻ KPI đếm và xác minh trường hợp có dữ liệu. |
| RPT-07 · Hồi quy ORM | PASS | 31/31 ca phối hợp. Sau chỉnh đường đọc kệ, 34/34 ca Receiving, gồm ca mới so sánh snapshot theo lô và từng định mức với hàng theo lô và cam kết đang chuyển. Bao gồm hồi quy FEFO, giữ chỗ, cách ly, quyền và bộ lọc RC9. |
| RPT-08 · Hiệu năng | PASS trên fixture | 11 mục ở lượt ORM cuối mất khoảng 11–277 ms, đo trong tiến trình shell với cache dùng chung. Với 200 định mức tổng hợp bổ sung, dashboard kệ từ khoảng 8,46 s / 3.288 truy vấn xuống 0,53 s / 291 truy vấn. Fixture kiểm hiệu năng được rollback. Mỗi lần đổi mục hoặc áp dụng kỳ dùng một RPC tổng hợp. |
| RPT-09 · Kiểm trên DEV và quy mô dài hạn | NOT TESTED | Chưa nghiệm thu trên DEV, chưa đo tải POS lịch sử hoặc lịch sử nhiều công ty và nhiều năm. Đưa các bộ lọc kỳ dài, nhiều vị trí kệ và kiểm công ty thật vào W10-TEST. |
| RPT-10 · Chrome vi_VN và assets | PASS | Mở ba dashboard và 11 mục, kiểm 1280, 1024 và 768 px, định dạng bộ chọn ngày DD/MM/YYYY, màu biểu đồ và drill-down. Kiểm kỳ rỗng, kỳ lỗi, quản lý, admin, nhân viên và DW kiêm quyền. Không ghi nhận lỗi JavaScript ở lượt cuối. |
| RPT-11 · Phần bằng chứng còn thiếu | PARTIAL | Chưa chạy chuyển đổi giữa hai công ty được cấp quyền trong cùng một phiên Chrome và chưa đo truy vấn khi dữ liệu lịch sử lớn. Chuyển W10-TEST. |

Các lỗi bản nháp đã được sửa và chạy lại. SQL View tỷ lệ QC thay phần cộng thô mà nguồn gốc chặn. SCSS tránh phép `min()` trộn đơn vị làm compiler Odoo lỗi. Bộ chọn ngày dùng component chuẩn Odoo để hiển thị DD/MM/YYYY. Lần Chrome ngắt CDP trước đó được kiểm lại ở phiên khác.

Ảnh cuối nằm ngoài repository tại `%TEMP%\gs25-w10-report-final-chrome-_js3e0gt`. Thư mục có màn tổng quan, các mục con, ảnh mở báo cáo chi tiết và trạng thái rỗng/lỗi. Không có ca W10-REPORT còn FAIL hoặc BLOCKED. Trạng thái các FIX giữ nguyên.

## W10-TEST

Checkpoint `db1ef58a76937266024a5eb0a95cf79f5a6ae5ce`. Odoo 19 và PostgreSQL chạy trong network nội bộ cách ly. Nguồn hồi quy dùng Replenishment `19.0.17.0.0`, Receiving `19.0.24.0.0`, Date Check `19.0.14.0.0` và Dashboard `19.0.1.0.0`. Mọi số liệu chứng từ bên dưới là fixture.

Tổng **249 ca độc lập**, gồm **244 PASS, 0 FAIL, 2 PARTIAL, 1 BLOCKED và 2 NOT TESTED**. Số PASS gồm 192 ca ORM và 52 ca chuyên biệt. Các nhóm bằng chứng có ca chạy lại được tính một lần theo kết quả cuối. Ghi riêng **18 lượt thực thi chẩn đoán báo lỗi** trước kết quả cuối.

| Ca | Trạng thái | Bằng chứng |
| --- | --- | --- |
| ORM-RP | 56 PASS | Đủ 56 phương thức Replenishment trong log `/tmp/gs25-w10-test-full-orm.log`. Có POS, Min–Max CORE01, DX, phân quyền và cung ứng. |
| ORM-RC | 114 PASS | Đủ 114 phương thức Receiving trong log trên. Có DW bàn giao, backorder 30/25/23, đếm và QC, SLA/ngoại lệ, cách ly, trả/giao bù, bổ sung kệ, FEFO, quyền qua Inventory chuẩn và so số liệu đọc kệ theo lô. |
| ORM-DC | 22 PASS | Đủ 22 phương thức Date Check trong log trên. Bao gồm cấp mã, cảnh báo, kiểm theo vị trí, bảo toàn reservation, Scrap, báo cáo và dữ liệu nguồn cách ly. |
| INT-01 | PASS | POS-777 xuất 3 từ kệ. Tồn bán 8 → 5 kích hoạt Min–Max 7/18, DX-922 đề xuất 13. DW/OUT giao 11 lô đạt và 2 lô QC, NVT nhận 12 với thiếu 1. QC phân 10 đạt và 2 tách cách ly. Xác minh NVT/IN, NVT/STOR, điều chuyển cách ly và bổ sung kệ Done; tồn bán tăng lên 15. Sau khi fixture chuyển mốc HSD, DC-158 cách ly và Scrap đủ 15. Còn 2 lô QC tại cách ly Receiving và 1 ở trung chuyển. Giữ liên kết DX trên move; không có quant âm hoặc reservation thừa. Rollback fixture sau ca. |
| CON-01 | PASS | Hai giao dịch PostgreSQL PID 1297/1298. Xác minh bằng `pg_blocking_pids` khi ghi cách ly chờ khóa quant. Sau commit giữ 4 đã reserve, ghi 6 vào cách ly và còn 4 chưa ghi. Chỉ có một chứng từ cách ly Done. |
| CON-02 | PASS | Hai giao dịch cùng xác nhận lịch sử trên một khóa bán. Một hoàn tất, một nhận lỗi trùng. Chỉ một dòng xác nhận và không có picking. |
| CON-03–06 | 4 PASS | Chạy lại ca hiệu chỉnh xuất ghi thừa, bàn giao DW, gửi SL và xác nhận QC đồng thời bằng các kịch bản tuần 10 hiện hành. Hiệu chỉnh đưa đúng 2 về DW, NVT giữ 11. Bàn giao và hồ sơ chỉ thực thi một lần theo hậu kiểm. |
| CON-07–11 | 5 PASS | RC-3 ghi nhập lặp, cạnh tranh với kiểm đếm lại, QC lại, ghi cách ly lặp và thay đổi cấu hình cách ly khi wizard đã mở. |
| CON-12–18 | 7 PASS | RC-4 cạnh tranh giữa phản hồi, thống nhất với xem xét lại, trả, kết thúc tiến độ, Scrap với giải phóng, phần giao nhau SL–KĐ và giao bù. |
| CON-19–22 | 4 PASS | Kệ lập lặp, xác nhận lặp, đọc tồn thay đổi và xác nhận khi cấu hình vừa đổi. |
| CON-23–25 | 3 PASS | Tác vụ nhắc SLA, cách ly và kệ cạnh tranh. Mỗi mốc chỉ sinh một thông báo và tồn không đổi. |
| CON-26–28 | 3 PASS | POS cập nhật tồn cạnh tranh với một POS khác trong ba trường hợp giành tồn, trùng tệp và trùng khóa bán. Mỗi ca chỉ ghi bán 6 đơn vị. |
| CON-29–30 | 2 PASS | POS và bổ sung kệ tranh cùng lô với luồng cách ly/Scrap Date Check. Quan sát khóa PostgreSQL, tác vụ thua làm mới tồn rồi bị từ chối. Chỉ có một Scrap đúng 5 mỗi ca. |
| CON-31–34 | 4 PASS | Hai thao tác trên cùng phiếu Date Check cho từng bước gửi, ghi cách ly, quyết định và xác nhận Scrap. Mỗi cặp hai PID, đúng một thành công. |
| CON-35 | PASS | Hai wizard cùng xác nhận kiểm đếm lại đã xác minh. Một lần đếm mới và một sự kiện, lịch sử phiên bản 1 còn đủ. |
| CRON-01–03 | 3 PASS | Chạy riêng từng tác vụ nhắc SLA, cách ly và kệ theo user cấu hình trong database cách ly. Tác vụ vẫn tắt sau khi kích hoạt thử bằng tay. |
| UI-01 | PASS | Cùng một phiên Chrome quản lý chuyển công ty 51 → 532 → 51. Công ty 532 có đúng một lô hết hạn và một định mức cần bổ sung kệ. Drill đúng lô của công ty 532. Qua RPC, tài khoản công ty 51 bị từ chối đọc trực tiếp lô 532. |
| UI-02 | PASS | Date Check có hai phiếu Done đúng kỳ. Danh sách mở từ KPI đủ hai dòng, Pivot và Graph tải trên Odoo 19. Không có lỗi JavaScript ở lượt chốt. |
| SEC-01 | PASS | Kiểm trực tiếp qua HTTP bằng sáu tài khoản và phiên ẩn danh. Chủ phiếu, quản lý hoặc admin có quyền phiếu đọc minh chứng DC. Hai nhân viên khác và DW kiêm Date Check nhận 404. DW đọc được video trên hồ sơ đã chuyển và nhận 404 với video vẫn gắn picking nguồn. Admin fixture thiếu nhóm nghiệp vụ Receiving không đọc được cả hai video. |
| SEC-02 | PASS | Trên `gs25_w10_test_native_acl` có cài Purchase/POS thật, Inventory User đọc được cả hai model chuẩn theo ACL Odoo và không có quyền tạo mặc định. Gán thêm Purchase User hoặc POS User cho fixture chỉ tăng quyền tạo model tương ứng. Quản lý GS25 được đọc POS CSV; các vai trò khác bị chặn dù có nhóm chuẩn kiêm nhiệm. Đây là kiểm quyền cấp model trên fixture. |
| MIG-01 | PASS | Cài baseline bản chốt tuần 7 trên `gs25_w10_test_upgrade`, tạo 8/8 phiếu legacy ở các trạng thái cùng hồ sơ mô phỏng DC-023, 1 Scrap, 1 tệp vật lý. Sau một lượt CLI cài dashboard và cập nhật ba Add-on, registry nạp đủ phiên bản. 10/10 fingerprint khớp, gồm phiếu DC, chatter, lô, quant, các bảng chứng từ, 5 Sequence GS25 và tệp. |
| MIG-02 | PASS | Dump PostgreSQL custom format, lưu filestore và kiểm SHA-256. Restore vào `gs25_w10_test_restore` trên PostgreSQL cách ly, mở registry bằng source tuần 7. Phiên bản rollback và 10/10 fingerprint khớp, đọc lại được tệp đính kèm. Backup ngoài repo ở `%TEMP%\gs25-w10-test-rollback-2e4f9b5b`. |
| PERF-POS-01–05 | 5 PASS | Năm mức bên dưới. Tệp 50.000 bị từ chối như thiết kế và ba tệp chia hợp lệ xử lý đủ 50.000 dòng. |
| PERF-RPT-01 | PASS | KPI kỳ gần 5 năm, domain drill-down, đối chiếu nhóm theo sản phẩm/UoM sau khi nạp 50.000 dòng. |
| PERF-UI-01 | PASS | Thời gian từ điều hướng đến khi thẻ KPI hiển thị trên Chrome, số đo bên dưới. |
| SEC-03 | PARTIAL | Đã kiểm các chốt Inventory chuẩn có ca ORM và RPC. Chờ xác nhận các lối thao tác còn lại và phân công thực tế trên DEV. |
| SEC-04 | PARTIAL | Đã kiểm quyền theo nhóm chuẩn và GS25 trên fixture. Quyền hiệu lực theo tài khoản thật còn chờ nghiệm thu DEV. |
| OPS-01 | BLOCKED | Ghi giảm thất thoát đã xác minh chưa có quyết định về vị trí tổn thất và thẩm quyền. Giữ FIX-02 PARTIAL. |
| UAT-01 | NOT TESTED | Khôi phục focus sau khi đóng wizard trên Chrome có cửa sổ thuộc nghiệm thu DEV. |
| DEP-01 | NOT TESTED | Triển khai và hậu kiểm DEV, DEMO ngoài phạm vi. |

### Tải POS lịch sử

Các thời gian từ lúc tạo phiếu, kiểm CSV và xác nhận lần đầu, đo bằng Odoo Shell. Báo cáo đo riêng. Cột SQL chỉ tính ba bước đầu. CPU là giây CPU của tiến trình Odoo trong ba bước. RSS là đỉnh của tiến trình Odoo trong ca, gồm cả lần nhập lặp. Docker snapshot PostgreSQL trước ca từ khoảng 176 đến 204 MiB và 0,2–1,1% CPU. Snapshot không phản ánh mức đỉnh PostgreSQL trong từng câu lệnh. Kết quả là số đo fixture, không áp dụng ngưỡng SLA tự đặt.

| Dòng | Xác nhận lần đầu | Replay dữ liệu đã xác nhận · hợp lệ/lỗi/trùng | Nạp + kiểm + xác nhận | Kiểm replay | SQL | CPU Odoo | RSS đỉnh | Kết quả |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1.000 | 1.000 | 0/1/999 | 1,01 s | 0,66 s | 135 | 0,51 s | 132 MiB | PASS |
| 5.000 | 5.000 | 0/1/4.999 | 4,89 s | 3,11 s | 299 | 2,49 s | 149 MiB | PASS |
| 10.000 | 10.000 | 0/1/9.999 | 8,39 s | 6,46 s | 504 | 4,04 s | 167 MiB | PASS |
| 20.000 | 20.000 | 0/1/19.999 | 18,68 s | 12,89 s | 914 | 9,32 s | 212 MiB | PASS |
| 50.000 | 50.000 qua ba tệp | 0/3/49.997 | 47,22 s | 36,95 s | 2.213 | 23,26 s | 243 MiB | PASS với chia tệp. Một tệp 50.000 bị chặn đúng giới hạn 20.000. |

Các mức 1.000–20.000 cũng kiểm upload lại cùng checksum, nhận lỗi trước khi tạo dòng. Mỗi tệp hợp lệ có 0 lỗi và 0 trùng ở lần đầu. Dữ liệu replay khác checksum bị chặn ở xác nhận. Hash của quant, giữ chỗ, lot, move, move line, picking và Scrap đều khớp trước/sau ở cùng công ty. Bảng POS tăng đúng số dòng fixture và sản lượng 2 đơn vị/dòng. Tất cả phép tải rollback sau đối chiếu. Log thực thi và số liệu từng bước ở `%TEMP%\gs25-w10-test-pos-results.txt` và `%TEMP%\gs25-w10-test-pos-multi-year.txt`.

### Dashboard

- Kỳ 13/12/2021 đến 12/12/2026 trên fixture sau khi xác nhận thêm 50.000 dòng lịch sử. Dashboard RP cho 50.345 dòng toàn phạm vi, đếm từ domain drill-down khớp. Nhóm theo sản phẩm/UoM của riêng fixture có đúng 50.000 dòng và 100.000 đơn vị. Dashboard 168 ms/47 SQL, nhóm dữ liệu Pivot 147 ms/1 SQL. Lượt benchmark nhỏ từ 4,7 đến 28,2 ms cho phép nhóm 1.000–20.000 dòng.
- Hồi quy RC9 đọc hai bộ lọc, sắp xếp và đếm 200 định mức, cùng ca so snapshot đọc theo lô với từng định mức trên hai sản phẩm có tồn giữ chỗ. Ràng buộc hiện hành chỉ cho một cấu hình lưu trữ/kệ trên một kho NVT. Kiểm kho của hai công ty riêng, giữ giới hạn nghiệp vụ hiện có.
- Ảnh Chrome ở `%TEMP%\gs25-w10-test-company-chrome-52be7iin`, gồm chuyển công ty, nhu cầu kệ, drill lô và ba kiểu báo cáo Date Check.
- Thời gian Chrome từ khi điều hướng đến khi thẻ KPI hiện là 5,01 s Replenishment, 1,90 s Receiving và 1,66 s Date Check. Lượt đầu có tải assets, hai lượt sau dùng lại trình duyệt. Số đo gồm cả cầu HTTP cách ly và chu kỳ thăm dò DOM. Ảnh tại `%TEMP%\gs25-w10-test-timing-chrome-w7kffand`.

### Lỗi thực thi và xử lý

- 18 lượt gồm 10 lỗi ở harness cạnh tranh đời trước, hai lần dựng INT-01, hai lần dựng race giữ chỗ, hai lần giả định sai quyền của URL/tình trạng tệp đã đổi chứng từ nguồn, một lần giả định sai ACL Purchase chuẩn và một lần dùng cột `stock.move.name` đã bỏ trong Odoo 19 ở công cụ fingerprint.
- Chỉnh script thử bên ngoài repository rồi chạy lại theo quy trình hiện hành. Các ca cũ dựa vào POS lấy trực tiếp từ lưu trữ hoặc quản lý xác nhận Scrap chuẩn đã được thay bằng W10-SEC, RC11 và Date Check qua cách ly. Các lượt chẩn đoán không cộng vào ca nghiệp vụ. Source, ACL, record rules và giới hạn 20.000 dòng/tệp giữ nguyên.
- Log bằng chứng PostgreSQL ở container cách ly trong các tệp `/tmp/gs25-w10-test-*race*.log`, `/tmp/gs25-w10-test-rc*-adjusted.log` và `/tmp/gs25-w10-test-rc7-current-confirmed.log`.

## W10-SEC

- Lượt hồi quy chốt chạy 191 ca, 0 FAIL và 0 lỗi. Log trong container cách ly tại `/tmp/gs25-w10-sec-complete.log`. Không cộng lại ca từ các lần chạy trước.
- Database cách ly `gs25_w10_rp01_week7`. Chrome dùng sáu tài khoản fixture tương ứng Quỳnh Trang, Quỳnh Anh, Việt Hoài, Kim Liên, Kiều Linh và Trịnh Điệp. Kiểm menu, truy cập trực tiếp theo vai trò, nút gửi trên DX nháp, quyền mở các màn hình nghiệp vụ và tải CSV POS theo phiên. Kiểm JSON-RPC trực tiếp quyền đọc quant theo kho, quyền đọc POS, quyền sửa sản phẩm và quyền tạo chứng từ. Admin vẫn bị chặn khi duyệt DX nháp. Lưu ảnh ở thư mục ngoài repo `gs25-w10-sec-chrome-bz0lpk1t`.
- Upgrade smoke xác nhận registry ba Add-on, các chứng từ 1791, 2426, 2766 còn Done, và hai phiếu Date Check fixture đã hoàn tất còn hai chứng từ cách ly và một Scrap mỗi phiếu. Đối chiếu cấu hình Cron trong bản cách ly. Fingerprint toàn bộ Date Check legacy tiếp tục tại W10-TEST.
- Purchase và Point of Sale chuẩn ở trạng thái chưa cài trên bản cách ly. Kiểm thử POS CSV thuộc custom GS25. Bảng gán quyền mục tiêu và những nhóm cần đối chiếu lúc triển khai nằm trong [AUDIT-04](04_SECURITY_INTEGRATION_AUDIT.md).

## W10-DC

- Kiểm thử trên `gs25_w10_rp01_week7` cách ly. Phân vai bằng tài khoản fixture của Date Check, Inventory và Receiving.
- Hồi quy chốt có 187 ORM PASS, 0 FAIL, 0 lỗi. Log `/tmp/gs25-w10-dc-acceptance.log` trong môi trường cách ly. Không cộng lượt hồi quy trước đó.
- DC-A kiểm lịch, lượt bình thường, thông báo nhắc, kiểm đếm 0, sai lệch vị trí và bảo toàn phiên bản. DC-B kiểm quản lý chọn phương án, nhân viên báo thực hiện, ghi tồn cách ly, giữ nguyên reservation và ghi Scrap. DC-C kiểm nguồn báo cáo RC/DC và tồn CORE01 trước/sau khi ghi cách ly.
- Kiểm tra bổ sung bằng Odoo Shell xác nhận đối soát từ Inventory Adjustment chuẩn và giải phóng cách ly bằng điều chuyển chuẩn. Chứng từ fixture được rollback sau kiểm tra; hai ca ghi riêng khỏi tổng 187.
- PostgreSQL dùng giao dịch độc lập kiểm hai thao tác gửi, hai lần xác nhận cách ly, hai quyết định và hai lần xác nhận Scrap. Mỗi cặp có một giao dịch thành công, giao dịch còn lại bị từ chối. Kịch bản thứ năm chạy cách ly, POS và bổ sung kệ đồng thời, chỉ cách ly thành công và không phát sinh chứng từ bán/bổ sung. Reservation đã có được kiểm riêng qua ORM.
- Chrome thao tác tạo lịch, ghi lượt kiểm bình thường, đếm hai vị trí, cách ly toàn bộ lô, gửi, duyệt, báo thực hiện và xác nhận Scrap. Quản lý mở ba báo cáo và tài khoản DW bị chặn mở phiếu. Ảnh nằm ngoài repository, thư mục `gs25-w10-dc-chrome-wkypwyt4`.
- Upgrade smoke xác nhận registry, ba phiên bản đích, tên phiếu cho phép NULL với UNIQUE, hai cấu hình Cron Date Check và ba chứng từ fixture từ gói trước còn Done. Chưa đối chiếu fingerprint toàn bộ hồ sơ DC legacy trên bản sao này.

## W10-RC02

| Kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Hồi quy ORM | 180 PASS, 0 FAIL | Một lượt cuối trên Odoo 19 cách ly. Bao gồm RP01, CORE01, RC01, RC01B, RP02, POS, bổ sung kệ và Date Check. |
| QC 7/2/1 | PASS | Cùng một lô: 7 vào tồn bán, 2 vào cách ly, 1 giữ vật lý chờ xác minh. SL thiếu 1 tách riêng. Báo cáo dùng 7/2/1 một lần theo dòng QC. |
| Quyền và lịch sử minh chứng | PASS phạm vi RC02 | Tệp sai chuyến, video giả dạng và gửi thiếu video bị chặn. Sửa công khai hoặc xóa bị chặn. Quản lý NVT tải được tệp đúng hồ sơ, DW bị chặn qua URL và RPC trước khi chuyển, sau khi chuyển đọc được. Minh chứng QC qua ca ORM riêng có rollback. |
| PostgreSQL đồng thời | 2 PASS | Hai PID độc lập cùng gửi SL và cùng chốt QC. Mỗi cặp chỉ có một thao tác thành công. Không có SL/KĐ hoặc lịch sử gửi trùng. |
| Upgrade từ RP02 | PASS | Receiving `19.0.19.0.0` → `19.0.20.0.0`. Chứng từ RP02 2426 và RC01B 1791 giữ nguồn và lượng. Registry, báo cáo và index duy nhất theo nhóm QC hợp lệ. |
| Chrome đầu cuối | PASS | Phiếu cách ly 2766: tìm barcode, lưu kiểm đếm, tải WebM, nhập lý do, gửi SL, quản lý phát video rồi chuyển DW. Sau đó nhập QC 7/2/1, ghi nguyên nhân và gửi KĐ, ghi nhận cách ly vật lý riêng theo nhóm, ghi sổ nhập và xác nhận lưu kho. Đối chiếu NVT/STOR và NVT/INT đều Done. |
| Nhãn nhóm QC trên view cuối | PASS | Nạp lại view và chạy 9 ca liên quan đã nằm trong bộ hồi quy. Các ca này không cộng vào tổng 180. |

Browser fixture WebM dùng hình màu tổng hợp. Odoo cách ly trả giới hạn `web.max_file_upload_size` 134.217.728 byte. RC02 dùng giới hạn tải lên và lưu trữ chuẩn; trình duyệt phát được codec WebM đã thử. MP4/MOV được nhận diện theo header container; chưa kiểm phát các codec khác. Kiểm tra attachment và chatter tổng thể chờ W10-SEC.

Log cách ly: `/tmp/gs25-w10-rc02-orm.log`, `/tmp/gs25-w10-rc02-race.log`, `/tmp/gs25-w10-rc02-browser.log`, `/tmp/gs25-w10-rc02-upgrade.log`, `/tmp/gs25-w10-rc02-metadata.log`, `/tmp/gs25-w10-rc02-final-view.log` và `/tmp/gs25-w10-rc02-qc-attachment.log`. Ảnh Chrome trong ba thư mục `%TEMP%/gs25-w10-rc02-chrome-tvchvurj` (kiểm đếm/video/SL), `%TEMP%/gs25-w10-rc02-chrome-uifig6fv` (QC/KĐ) và `%TEMP%/gs25-w10-rc02-chrome-qakb54j6` (nhập và cách ly).

## W10-RP02

Các lượt ORM dùng chung bộ ca, bảng chỉ ghi tổng của lượt cuối. Toàn bộ ca dùng Odoo 19 và PostgreSQL cách ly `gs25_w10_rp01_week7`.

| Kiểm thử | Kết quả | Bằng chứng |
|---|---|---|
| ORM và hồi quy ba Add-on | 178 PASS, 0 FAIL | Luồng DW và người nhận OdooBot; HSD hết hạn, thiếu HSD và dưới ngưỡng; FEFO nhiều lô; giữ chỗ và hàng chờ loại bỏ; chặn sửa lượng trên chứng từ đã hoàn tất. Bao gồm RP01, CORE01, RC01, RC01B, Date Check và bổ sung lên kệ. |
| Chuyến tách 30/25/23 | PASS | Một DW/OUT backorder 5 và một NVT/IN tương ứng. Chuyến đầu đếm 23 trên lượng bàn giao 25, sinh SL đúng 2; 5 chưa cung ứng giữ riêng. |
| Tiếp nhận chuyến thứ hai | PASS | Chuyến backorder giao/nhận 5/5 và kết thúc nghĩa vụ cung ứng gốc. Tồn DW / trung chuyển / NVT là 0 / 2 / 28; 2 sai lệch chuyến đầu còn trung chuyển. Giao dịch kiểm thử rollback. |
| Đồng thời PostgreSQL | PASS | PID 969 và 970 cùng xác nhận phiếu 2426. Sau commit chỉ có một bàn giao, một backorder DW, một phiếu nhận chờ tương ứng và một thông báo cho chuyến đầu. |
| Chrome | PASS | NVT xem phiếu xuất mà không có nút xác nhận DW. DW tiếp nhận, đánh dấu checklist, bấm xác nhận và thấy Samsung SDS. Nhân viên NVT mở được phiếu nhận đã sẵn sàng. |
| Upgrade cách ly từ RC01B | PASS | RP `19.0.12.0.0` → `19.0.13.0.0`, RC `19.0.18.0.0` → `19.0.19.0.0`, DC giữ `19.0.10.0.0`. Đối chiếu chứng từ hiệu chỉnh 1791 vẫn Done, liên kết move nguồn, phương án và lượng thực hiện 2 còn nguyên. |

Log trong container cách ly gồm `/tmp/gs25-w10-rp02-final.log`, `/tmp/gs25-w10-rp02-race.log`, `/tmp/gs25-w10-rp02-followup.log`, `/tmp/gs25-w10-rp02-browser.log` và `/tmp/gs25-w10-rp02-versions.log`. Ảnh trong `%TEMP%/gs25-w10-rp02-chrome-nfusei_5`.

## W10-RC01B

Môi trường Odoo 19 và PostgreSQL cách ly `gs25_w10_rp01_week7`. Fixture 13 xuất trên chứng từ, 11 thực nhận, 2 cần đối soát. Không dùng SL-00001 thật.

| Kiểm thử | Kết quả | Bằng chứng |
|---|---|---|
| Reverse Transfer chuẩn, sau đó tích hợp vào hồ sơ | PASS | Tồn DW / trung chuyển / NVT từ 0 / 2 / 11 thành 2 / 0 / 11, giữ lô, HSD, UoM và nguồn DW/OUT. Hai lần hiệu chỉnh từng phần 1 + 1 giảm nghĩa vụ từ 2 đến 0. |
| Tồn đã giữ chỗ, quyền, minh chứng, wizard cũ và đóng sớm | PASS | ORM chặn trước khi ghi sổ, giữ phiên bản và tiến độ trên lần bị từ chối. Đóng hồ sơ thành công sau cả hai chứng từ hoàn tất. |
| Đồng thời cùng phương án | PASS | Hai giao dịch PostgreSQL độc lập cùng đọc phiên bản 5. PID 786 ghi sổ một chứng từ, PID 787 làm mới sau khi nhận lỗi phiên bản. NVT vẫn 11, DW nhận đúng 2. |
| Chưa rõ nguyên nhân | PASS | NVT ghi sổ 11 đạt, 2 còn trung chuyển; hồ sơ vẫn mở. |
| Scrap từ trung chuyển, kiểm chứng cơ chế chuẩn | PASS kỹ thuật | Trên fixture, 2 vào vị trí điều chỉnh tồn thử và không quay về DW. Yêu cầu 3 khi có 2 mở cảnh báo thiếu tồn. Thử nghiệm đã rollback. |
| Ghi giảm thất thoát trên quy trình GS25 | BLOCKED | Thiếu vị trí tổn thất chính thức và quyền thực hiện phù hợp. Receiving Manager đơn thuần bị ACL Scrap chặn. Quyền Inventory hiện hành cũng không xác lập thẩm quyền ghi giảm thất thoát. |
| Hồi quy và nạp registry | PASS | 175 ca Odoo trên ba module, 0 lỗi. Gồm đếm lại, phần đạt, giao bù tách chuyến, tồn đủ điều kiện/POS/bổ sung kệ và hàng KĐ/trả kho. Nâng cấp Receiving `19.0.17.0.0` → `19.0.18.0.0` trên database cách ly. |
| Chrome | PASS | Nhân viên và quản lý NVT xem phương án. DW mở wizard, nhập căn cứ, tải biên bản và xác nhận trên trình duyệt; phương án hiển thị Đã thực hiện. |

Log Odoo cách ly tại `/tmp/gs25-w10-rc01b-focused.log`, `/tmp/gs25-w10-rc01b-orm.log`, `/tmp/gs25-w10-rc01b-race.log` và `/tmp/gs25-w10-rc01b-browser.log`. Ảnh Chrome nằm trong `%TEMP%/gs25-w10-rc01b-chrome-81zu4bri`, bên ngoài repository.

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

## W10-RC01

| Phạm vi | Trạng thái | Kết quả |
| --- | --- | --- |
| Nâng cấp CORE01 → RC01 | PASS | Receiving 19.0.16.0.0 → 19.0.17.0.0. Replenishment giữ 19.0.12.0.0, Date Check giữ 19.0.10.0.0. Fingerprint hồ sơ, phương án và quant của fixture khớp `0c9e450057e4f3a4e23be05aa786888f`. |
| Phân biệt lượng đặt và lượng thiếu | PASS | Đặt 15, chứng từ xuất 13, đếm 11: DX còn 2 chưa bàn giao và chuyến có sai lệch riêng 2. NVT nhập tồn bán 11, giữ 2 tại trung chuyển. Dự báo sau lưu kho là 11. |
| Sai sót đếm có căn cứ | PASS | Chỉ quản lý mở được lần đếm mới trước ghi sổ, với biên bản. Giữ mã hồ sơ và dữ liệu cũ. Nếu lần mới còn lệch, hồ sơ quay lại bổ sung. Nếu khớp, quản lý chỉ đóng sau QC và lưu kho. |
| Chưa rõ nguyên nhân | PASS | Có thể tiếp tục đối soát. Không tạo điều chuyển, Scrap hoặc đóng sớm. |
| Ghi xuất thừa và thất thoát vận chuyển | PASS cho hành vi bảo toàn · BLOCKED ghi sổ | Hai nguyên nhân được ghi riêng với biên bản. Chưa chốt chứng từ và thẩm quyền cuối nên giữ lượng gốc ở trung chuyển. |
| Nhận đạt, không đạt, chờ xác minh | PASS | Một chuyến có 5 đạt vào NVT, 5 không đạt vào cách ly, 4 chờ xác minh chỉ giữ vật lý và 1 thiếu. Odoo giữ 4 chưa xác minh và 1 thiếu từ các lô tương ứng ở trung chuyển. |
| Phương án và phân quyền | PASS | Từng phần, trả kho, loại bỏ, giải phóng và giao bù qua các luồng chuẩn hiện hành. Chủ hồ sơ chuẩn bị trả, quản lý xác nhận. Giao bù ghi riêng và không tất toán sai lệch gốc. |
| ORM và hồi quy | PASS | 173 ca, 0 fail, 0 lỗi trên bộ full Receiving, Replenishment và Date Check, gồm W10-RP01 và W10-CORE01. Chạy lại 2 ca QC/giao bù với assertion bổ sung và 22 ca Receiving/UX sau khi bổ sung điểm mở phương án. Các lượt chẩn đoán có lỗi assertion cũ và một xung đột PostgreSQL từ setup song song. Lượt hồi quy chính chạy riêng. |
| PostgreSQL đồng thời | PASS | 8 ca, gồm phản hồi lặp, thống nhất cạnh tranh xem xét lại, chuẩn bị trả lặp, đóng cạnh tranh xác nhận trả, Scrap cạnh tranh giải phóng, SL–KĐ giao nhau, giao bù lặp và đếm lại đồng thời. Đếm lại chỉ tạo đúng một lần đếm mới và một sự kiện. |
| Chrome theo vai trò | PASS | Nhân viên mở phương án và tạo phiếu trả nháp, không có nút xác nhận kho. Quản lý xác nhận phiếu trả và mở wizard đếm lại. DW mở phản hồi và không có nút thống nhất. Luồng dùng nút nghiệp vụ thực tế và chụp bốn ảnh. |

Database kiểm thử `gs25_w10_rp01_week7`, PostgreSQL cách ly. Bốn ảnh Chrome, log nâng cấp, ORM và PostgreSQL được lưu ngoài Git tại `%TEMP%\gs25-w10-rc01-chrome-t01e4bwz`. Nội dung phía trên áp dụng cho fixture, không sử dụng hồ sơ SL-00001 thật.

## Bằng chứng lịch sử dùng tham chiếu

| Nguồn | Kết quả đã được trích tại AUDIT-02/04 | Giới hạn |
| --- | --- | --- |
| gs25-ux02-regression-final-20261205-144515.log:434 | 141 test, 0 fail, 0 error. | Lần chạy Replenishment/Receiving trước bản chốt. |
| gs25-week7-orm-20261205-205033.log:197 | 34 test, 0 fail, 0 error. | Nhóm ca Receiving được chọn. Không suy rộng sang các ca tuần 10. |
| gs25-date-expiry-view-orm-20261205-194652.log:281 | 15 test, 0 fail, 0 error. | Nhóm ca Date Check. |
| gs25-rc11-race-20261205-115735.log:34–42 | Ghi PASS cho cạnh tranh tồn POS, cùng file và cùng khóa bán. | Không bao phủ mọi tranh chấp POS/kệ/Receiving/Date Check. |
| Smoke triển khai tuần 7 | Có registry, phiên bản, đối chiếu dữ liệu và Cron theo biên bản triển khai. | Là bằng chứng vận hành lịch sử, không phải regression hoặc kết quả tuần 10. |

Tên log là để tra theo dẫn chứng cũ. Chưa sao chép log hoặc dữ liệu vận hành vào repository. Khi cần tái kiểm nguồn, yêu cầu bản log hoặc biên bản gốc nếu không còn truy cập được. Không cộng các đợt test có phạm vi chồng lấn.

## W10-DEPLOY — Smoke DEV

Ngày 13/12/2026, sau CLI nâng cấp trên `gs25_mis_dev`. Đây là smoke DEV và bằng chứng vận hành. Tổng số ca W10-TEST cách ly giữ nguyên.

| Kiểm tra | Kết quả | Bằng chứng |
| --- | --- | --- |
| Backup và khôi phục cùng mốc | PASS | SHA-256 đạt. Restore bằng source tuần 7 nạp registry, khớp 37/37 fingerprint và kiểm 1.732 tệp đính kèm, 0 thiếu, 0 lệch checksum. |
| Nâng cấp, schema và phiên bản | PASS | Exit 0, registry nạp, bốn Add-on ở trạng thái installed đúng phiên bản, có bảng lịch/lượt Date Check và truy vấn được sáu SQL View Receiving. |
| Dữ liệu trước và sau CLI | PASS | 37/37 fingerprint khớp, gồm tồn, giữ chỗ, lô, HSD, phiếu, chứng từ, nhóm và sequence nghiệp vụ. Đối chiếu DX-001–004, SL-00001, KD-00001, sáu chứng từ của DX-001/002, 200 sản phẩm GS25, 200 Min–Max đang áp dụng GS25 và 200 định mức kệ. |
| Dashboard và báo cáo | PASS qua ORM | 11 mục với cả quản lý và quản trị, 68 drill-down đọc được, 40 KPI đếm khớp domain, có kiểm kỳ hợp lệ và từ chối kỳ sai. List, Pivot và Graph nạp được định nghĩa view. |
| Quyền dữ liệu | PARTIAL | Sáu tài khoản thật qua ORM đúng phạm vi dashboard và kho trong ca đọc. Quản lý/quản trị truy cập được, bốn tài khoản còn lại bị từ chối dashboard. ACL Inventory/Purchase/POS đối chiếu được. Còn nghiệm thu menu, thao tác và minh chứng theo vai trò thật. |
| Chrome, assets và HTTP | PASS trong phạm vi smoke | Màn đăng nhập Chrome có cửa sổ không báo lỗi JS. Ba asset frontend, bundle chính và bundle Pivot lazy trả 200. Tìm thấy đủ thành phần GS25 và dependency Pivot cần kiểm. HTTP health và login của dịch vụ chính trả 200. |
| Cron Date Check #22 | PASS | Tự chạy lúc 01:26:11 giờ Việt Nam. Số lỗi liên tiếp giảm từ 38 về 0. Không thấy lỗi thiếu bảng lịch Date Check trong log sau khi mở lại. |
| Cron Date Check #27 | PENDING VERIFICATION | Vẫn bật, giữ nguyên lịch. Tại 01:26:48 chưa đến lượt dự kiến 01:45:09. #23–26 vẫn tắt. |
| Nghiệm thu giao diện sau đăng nhập | PENDING | Cần người dùng đăng nhập để kiểm tương tác dashboard, biểu đồ, drill-down, List/Pivot/Graph, focus wizard và các lối đi quyền theo vai trò. Không tạo hoặc xác nhận chứng từ DEV trong smoke. |

## W10-REPORT · Đối chiếu nghiệm thu DEV

Chỉ đọc bằng SQL và Odoo ORM trên DEV. Fixture, kiểm thử bản sửa và Chrome chạy trên database PostgreSQL cách ly.

| Quan sát | Phân loại và bằng chứng |
| --- | --- |
| Replenishment · số phiếu và POS | Đúng theo kỳ. 14/11–13/12 có 2 nháp và 5 đã tạo đơn, 4 dòng POS hợp lệ. 01/12–13/12 có 2 nháp và 3 đã tạo đơn, 1 dòng POS hợp lệ. |
| Replenishment · nhu cầu và cung ứng | Đúng theo nguồn. 79 cần bổ sung, 51 thiếu nguồn DW. Kỳ rộng có 0 bàn giao được ghi nhận, 5 chuyến xuất lịch sử thiếu mốc và 4 NVT/IN đã nhập. Kỳ tháng 12 có 4 chuyến thiếu mốc và 3 phiếu nhập. |
| Receiving · QC | Hai dòng hiện hành. Cả hai có phần đạt, một có phần không đạt. Một dòng cũ có 15 đạt và SQL NULL ở lượng kiểm tra, được giao diện cũ trình bày là 0. Dòng đủ mẫu có 8/10, tỷ lệ 80%. |
| Receiving · tỷ lệ QC | Lỗi tính toán tiềm ẩn khi dòng thiếu mẫu và dòng hợp lệ cùng nhóm. Tổng mẫu bỏ qua NULL trong khi tử số vẫn có thể cộng lượng đạt của dòng đó. Bản sửa giữ nguyên chi tiết và chỉ dùng dòng có lượng kiểm tra dương cho cả hai vế. |
| Receiving · tiếp nhận và kệ | Kỳ rộng 5 phiếu, 1 sai lệch, 1 có hàng không đạt/chờ xác minh. Kỳ tháng 12 có 4 phiếu, trong đó 1 sai lệch và 1 có ngoại lệ chất lượng. 74 cần bổ sung, 1 chuyển được, 74 thiếu sau đề xuất. Nhóm có thể giao nhau. |
| Date Check · lô hết hạn | 190 lô có tồn vật lý trong phạm vi bán NVT. Có 102 còn hạn, 16 cận hạn, 72 hết hạn. 0/72 lô hết hạn xuất hiện trong lượng đủ điều kiện qua bộ lọc dùng chung. Đã làm rõ khác biệt giữa tồn vật lý và tồn đủ điều kiện trong nhãn dashboard. |
| Date Check · kết quả legacy | Kỳ rộng có 10 phiếu xử lý gồm 7 theo dõi, 2 ưu tiên bán, 1 loại bỏ; 7 phiếu chờ xử lý. 10 phiếu done có lượng xử lý cũ nhưng hai trường lượng thực hiện/ghi sổ mới bằng 0 hoặc NULL. Giữ lịch sử và cách đếm phiếu. |
| Date Check · lịch và cách ly | Cả hai nguồn trên DEV đang rỗng. Fixture riêng dùng để kiểm cách hiển thị và quyền nguồn hồ sơ. |

### Kiểm thử bản tinh chỉnh trên Odoo 19 cách ly

| Ca | Kết quả | Bằng chứng |
| --- | --- | --- |
| Nâng cấp từ bản đang cài trên DEV | PASS | Cài baseline `19.0.17.0.0 / 19.0.24.0.0 / 19.0.14.0.0 / 19.0.1.0.0` trên database fixture và nâng cấp đồng thời bốn Add-on lên các bản vá. Registry nạp, 79 ca ORM qua, 0 lỗi. |
| Tỷ lệ QC và mốc ngày | PASS | Mẫu 8/10 vẫn là 80% khi dòng lịch sử 15 đạt thiếu mẫu cùng nhóm. Sự kiện ở hai phía mốc 00:00 giờ Việt Nam vào đúng ngày và drill-down đúng từng phiếu. |
| Phân quyền và công ty | PASS trong fixture | Nhân viên bị từ chối ba dashboard, công ty ngoài phạm vi bị từ chối, hai công ty được phép có số liệu theo công ty đang chọn. Quản trị kỹ thuật không thấy số liệu kệ hoặc lịch khi thiếu quyền nguồn. Quản lý Date Check không có link hồ sơ Receiving vẫn thấy chi tiết tồn cách ly trong phạm vi. |
| Chrome và assets | PASS | 11 tab ở mỗi độ rộng 1280, 1024 và 768 px. Chart.js hiển thị cột, đường và doughnut, SCSS nạp thành công, không lỗi JS. Đã mở drill-down lô hết hạn và Calendar, áp dụng kỳ rỗng, kiểm lỗi ngày đảo ngược và trạng thái ẩn biểu đồ rỗng. Ảnh ở thư mục `%TEMP%/gs25-report-refinement-evidence`. |
| Nghiệm thu DEV bản tinh chỉnh | PENDING | Chưa nâng cấp DEV. Giữ nguyên FIX-02 và các mục nghiệm thu còn PARTIAL. |

### DEV-RP-01 · Hồi quy bổ sung

Trước vá, Chrome giữ domain khi chuyển view trong cùng controller. Tái hiện mất scope trên fixture bằng cách bỏ `current_action` khỏi session storage rồi tải lại URL Pivot. Odoo nạp action lưu theo ID, query chỉ còn bộ lọc trạng thái mặc định, Pivot tăng từ 6 lên 8 dòng và List sau đó cũng hiện 8. Trường hợp này giải thích cơ chế mất domain; chưa xác minh điều kiện kích hoạt trên phiên Chrome DEV của người dùng.

| Kiểm tra bản vá | Kết quả | Bằng chứng |
| --- | --- | --- |
| DEV-RP-01 · Replenishment | PASS trên Chrome cách ly | Fixture 7 đề xuất, mỗi phiếu có một dòng. Kỳ 01–13/12 trả 5 dòng. List → Pivot → tải lại cùng phiên → List giữ 5 ở từng bước; RPC giữ công ty và hai mốc ngày. |
| Receiving · List/Pivot/Graph/List | PASS trên Chrome cách ly | 2/3 phiếu nằm trong kỳ, cùng domain ngày dự kiến qua cả bốn bước. |
| Date Check · List/Pivot/Graph/List | PASS trên Chrome cách ly | 2/3 phiếu hoàn tất trong kỳ, giữ trạng thái done và thời điểm xử lý trên mọi view. |
| Mở URL tạm trong phiên mới | PASS | Khi không có window action trong phiên, quay về dashboard thay vì nạp báo cáo mặc định rộng hơn. |
| Dashboard responsive | PASS | 33 lượt mở tab trên Chrome vi_VN tại 1280/1024/768 px. Không lỗi JavaScript. Đã kiểm Chart.js, Calendar, drill-down, kỳ rỗng và ngày đảo ngược. |
| Upgrade và ORM | PASS | Nâng cấp bốn Add-on trên PostgreSQL cách ly. 80 ca ORM gồm regression scope, mẫu QC và bảng hồ sơ quá hạn, 0 lỗi. |
| Qua vai trò trên DEV | PENDING | Chưa triển khai phiên bản tinh chỉnh hoặc chạy ca giao dịch trên DEV. Trạng thái FIX và UX-STD giữ nguyên. |

Ảnh Chrome lưu ngoài Git tại `%TEMP%/gs25-rp01-evidence`. Ca hồi quy không cộng vào tổng W10-TEST đã báo cáo.

### W10-DEPLOY · Smoke Dashboard Refinement trên DEV

| Kiểm tra | Kết quả | Bằng chứng |
| --- | --- | --- |
| Backup, restore và nâng cấp | PASS | 13 checksum hợp lệ, registry cũ nạp trên bản restore, 1.732 tệp kiểm được. CLI DEV exit 0, registry và bốn phiên bản đích đúng. |
| Bảo toàn dữ liệu | PASS | 41/41 fingerprint khớp. Có 7 đề xuất, 31 chứng từ kho, 623 move, 989 quant, 380 lô, 22 phiếu Date Check, 2 hồ sơ Receiving, 200 sản phẩm GS25, 200 Min–Max bật GS25 và 200 định mức kệ. |
| DEV-RP-01 · backend | PASS | Kỳ 01–13/12/2026 có 5 phiếu và 5 dòng drill-down. Kiểm tra domain công ty và thời gian, List/Pivot, cấu hình bộ lọc trạng thái của báo cáo gốc. |
| Receiving và Date Check · backend | PASS | Kỳ trên có 4 phiếu tiếp nhận và 1 phiếu Date Check đã xử lý. List/Pivot/Graph đọc được định nghĩa và domain đúng ngày. Calendar nạp được định nghĩa view. Sáu SQL View Receiving truy vấn được, tỷ lệ QC giữ 8/10 = 80%. |
| Dashboard và quyền · backend | PASS trong phạm vi smoke | 11 tab qua ORM với cả quản trị và quản lý. Bốn tài khoản còn lại bị từ chối theo quyền hiện hành. Kiểm kỳ rỗng và schema chuỗi dữ liệu biểu đồ. |
| DEV-RP-01 · Chrome DEV | PASS | Tài khoản quản trị đăng nhập trực tiếp trong Chrome. List, Pivot, tải lại và List giữ 5 dòng cùng domain công ty và thời gian. Lối mở báo cáo trực tiếp giữ bộ lọc trạng thái mặc định. |
| Receiving và Date Check · Chrome DEV | PASS | List/Pivot/Graph/List giữ 4 phiếu tiếp nhận và 1 phiếu đã xử lý tương ứng, cùng domain của drill-down. |
| Giao diện, assets và JavaScript · Chrome DEV | PASS trong phạm vi smoke | Mở 11 tab, kiểm Chart.js, tooltip, kỳ rỗng, Calendar và drill-down. Bundle chính và Pivot lazy trả 200. Không lỗi JavaScript/OWL trong ca smoke đã chạy. |
| Dịch vụ và Cron sau mở lại | PASS, #27 PENDING VERIFICATION | HTTP health và đăng nhập trả 200. Registry chính nạp và log DEV không ghi ERROR/CRITICAL tại 08:05:18. #22 tự chạy 08:04:59, số lỗi liên tiếp bằng 0. #27 vẫn bật, lượt dự kiến 08:45:09 chưa đến. #23–26 tiếp tục tắt. |
| Nghiệm thu người dùng | PENDING | Bằng chứng ở trên là smoke tự động DEV với tài khoản quản trị. Nghiệm thu theo tài khoản và nghiệp vụ thật giữ ngoài kết quả PASS đã ghi. |

### W10-REPORT · Final UX Polish và DEV acceptance

| Phạm vi | Kết quả | Bằng chứng |
| --- | --- | --- |
| Nghiệm thu trực quan bản .0.2 trên DEV | 9 PASS, 2 PARTIAL | Người dùng đã mở 11/11 tab. Lịch và cách ly đạt empty state, chưa có dữ liệu DEV để nghiệm thu chức năng. DEV-RP-01 PASS với 5 dòng. |
| Nâng cấp và hồi quy ORM bản .0.3 | 4 PASS, 0 FAIL | Odoo 19 và PostgreSQL cách ly, registry nạp. Ca QC theo tháng và dữ liệu legacy, Date Check Calendar/kỳ và Replenishment scoped action. |
| Biểu đồ và responsive bản .0.3 | PASS ISOLATED | Chrome vi_VN, 11 tab tại mỗi độ rộng 1280/1024/768. Kiểm tick nguyên, trục lượng không ép nguyên, QC 0–100 với 80,00%, màu, nhãn rút gọn, tooltip đầy đủ, badge và dữ liệu rỗng. |
| Lịch kiểm tra có dữ liệu | PASS ISOLATED | 1 lịch quá hạn, 1 đến hạn hôm nay và 1 sắp đến, 1 lô kiểm tra lại hôm nay. Domain từng KPI trả đúng tập bản ghi, Calendar mở được. |
| Cách ly có dữ liệu và quyền | PASS ISOLATED | 1 lô hết hạn có 2 vị trí cách ly với lượng 1 và 2,5 cùng đơn vị. Receiving trả đúng từng vị trí. Quản lý Date Check riêng thấy tồn, chỉ được mở lô và không thấy hồ sơ nguồn Receiving. |
| Drill-down sau sửa component | PASS ISOLATED | Replenishment giữ 5 dòng qua List/Pivot/tải lại/List. Receiving và Date Check giữ 2 dòng qua List/Pivot/Graph/List. Phiên mới mở URL tạm quay về dashboard. |
| Phần nghiệm thu DEV bản .0.3 | PENDING | Chưa triển khai bản tinh chỉnh cuối. Không tạo lịch, chứng từ hay fixture trên DEV. |

#### DEV Cron và neutralization

- `database.is_neutralized=true` trên DEV và bản restore cách ly của backup trước nâng cấp Dashboard Refinement. Script chuẩn Odoo đặt cờ này, vô hiệu hóa Cron hầu hết khi neutralize, thay định tuyến thư bằng máy chủ giả và vô hiệu hóa webhook. DEV chỉ có định tuyến thư giả đang bật. Worker hiện tại có `workers=0`, `max_cron_threads=2`.
- Ca CLI bảo trì tắt Cron trong tiến trình nâng cấp. Flags của sáu Cron GS25 khớp trước/sau. #23–26 tắt theo cấu hình module và đã tắt trước bảo trì. #22/#27 vẫn bật. #22 gọi nhắc lịch định kỳ và nhắc lô theo dõi, #27 chạy cảnh báo cận/hết hạn. Đây là hai Cron GS25 liên quan thông báo OdooBot; không có một Cron OdooBot riêng trong sáu lịch.
- Kiểm tra chỉ đọc, không bỏ neutralization, đổi Cron, chạy thủ công hay gửi thư thử. Giữ neutralization trên DEV. Nếu cần bật lịch GS25 cụ thể, duyệt riêng danh sách người nhận, dữ liệu và lịch chạy, kiểm trên cách ly với thư ngoài hệ thống vẫn bị vô hiệu hóa.

| Cron GS25 | Active | Tần suất | Lần cuối | Nextcall |
| --- | --- | --- | --- | --- |
| #22 Nhắc lịch kiểm tra lại | Có | 5 phút | 13/12 08:42:12 | 13/12 08:47:12 |
| #23 Kiểm bổ sung hàng | Tắt | Hằng ngày | Chưa ghi nhận | 30/11 04:04:29 |
| #24 Nhắc SLA Receiving | Tắt | Hằng giờ | Chưa ghi nhận | 04/12 20:52:07 |
| #25 Theo dõi cách ly | Tắt | Hằng ngày | Chưa ghi nhận | 04/12 20:52:07 |
| #26 Theo dõi lên kệ | Tắt | Hằng giờ | Chưa ghi nhận | 04/12 20:52:07 |
| #27 Cảnh báo cận/hết hạn | Có | Hằng giờ | 13/12 08:45:16 | 13/12 09:45:09 |

Đối chiếu tại 08:45:33 giờ Việt Nam. #22 hoàn tất và truy vấn chỉ đọc trả 0 lịch đến hạn, 0 lô theo dõi đang chờ nhắc theo điều kiện thời gian/trạng thái. #27 tự chạy sau bảo trì lúc 08:45:16 và hoàn tất lúc 08:45:17, có failure_count=0. Truy vấn lúc 08:45:33 không thấy thông báo OdooBot hạn sử dụng mới kể từ 08:45. DEV có 530 dấu vết cảnh báo lịch sử. Bộ đếm tiến độ của Cron không đo số thông báo OdooBot. Nextcall cũ của lịch tắt không phải thời điểm sẽ tự chạy.

### W10-REPORT · Nâng cấp DEV bản .0.3

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Backup, restore và nâng cấp DEV | PASS DEV | 13 checksum, restore registry .0.2 và 1.732 tệp đọc được. Registry .0.3 nạp, bốn Add-on installed. |
| Bảo toàn dữ liệu và cấu hình | PASS DEV | 43/43 fingerprint. 7 đề xuất, 31 chứng từ kho, 623 move, 989 quant, 380 lô, 22 phiếu Date Check, 2 hồ sơ Receiving, 200 sản phẩm GS25, 200 Min–Max và 200 định mức kệ. `database.is_neutralized=true`. |
| ORM DEV chỉ đọc | PASS DEV | 11 tab với quản trị và quản lý, bốn tài khoản còn lại bị chặn đúng scope. Kỳ 01–13/12 có 5 dòng đề xuất, 4 phiếu tiếp nhận, 1 phiếu Date Check đã xử lý. |
| DEV-RP-01 và hai báo cáo liên quan | PASS giao diện DEV | Chrome sau nâng cấp giữ Replenishment 5 dòng qua List/Pivot/tải lại/List. Receiving giữ 4 và Date Check giữ 1 qua List/Pivot/Graph/List, domain thời gian và công ty không đổi. Menu báo cáo Replenishment giữ bộ lọc mặc định. |
| DASH-UX-01 đến DASH-UX-08 | PASS giao diện DEV trong phạm vi quan sát | Mở 11 tab với quản trị, kiểm tick nguyên, màu hoàn tất/QC/chưa phân loại, trục QC 0–100% với mẫu 80%, nhãn ngắn và tooltip đầy đủ, phạm vi tháng trọn, Doughnut gọn và badge đỏ của lô hết hạn trong 20 dòng ưu tiên. Các màu badge cận hạn đã PASS ISOLATED. JS/OWL không báo lỗi trong smoke. |
| Lịch kiểm tra và cách ly | PASS giao diện DEV đối với empty state, PARTIAL đối với dữ liệu thật | Calendar mở được. DEV hiện có 0 lịch và 0 dòng tồn cách ly. Tình huống có dữ liệu giữ PASS ISOLATED theo fixture và quyền nguồn đã kiểm. |
| Cron DEV sau mở lại | PASS DEV | #22 tự chạy nhiều lượt, gần nhất lúc 09:42:14, lượt kế tiếp 09:47:12. #27 tự chạy lúc 09:45:17 và log hoàn tất lúc 09:45:18, lượt kế tiếp 10:45:09. Cả hai có `failure_count=0`. #23–26 giữ tắt và neutralization vẫn bật. Odoo và PostgreSQL hoạt động, log đến 09:45:40 không ghi lỗi ứng dụng hoặc schema. |
| Nghiệm thu thủ công bản .0.3 | PENDING | Smoke tự động có phiên quản trị thật. Các FIX, UX-STD và blocker chưa có bằng chứng mới giữ trạng thái trước đó. |

#### Rà soát Cron #23–26 phục vụ DEMO

Các XML ID nằm trong manifest của Replenishment và Receiving. Cả bốn lịch mặc định tắt và dùng `noupdate`. Thuộc tính active khớp trước/sau trên DEV. Kết quả chạy chức năng trên cách ly là bằng chứng của W10-TEST và các ca ORM đã có. Chưa nghiệm thu các lịch này ở chế độ tự chạy trên DEV hoặc DEMO.

| Cron | Tác vụ và người nhận | Điều kiện nghiệm thu DEMO |
| --- | --- | --- |
| #23 `gs25_replenishment.ir_cron_gs25_replenishment_check` | Hằng ngày kiểm nhu cầu khi công ty bật `gs25_auto_check`. Có ứng viên thì tạo phiếu nháp và gửi quản lý Replenishment nội bộ cùng công ty, có quyền đọc phiếu. | Chỉ cần bật nếu kịch bản yêu cầu chứng minh tự động sinh đề xuất và đã duyệt phát sinh phiếu. DEV đang có `gs25_auto_check=true` nên bật lịch có thể tạo phiếu nháp. |
| #24 `gs25_receiving.cron_receiving_sla` | Hằng giờ nhắc hạn phản hồi cho kho tổng và hạn xử lý cho quản lý Receiving, giới hạn công ty, hồ sơ hiện hành và quyền đọc. | Chỉ cần bật cho ca tự động nhắc SLA. DEV cấu hình mốc phản hồi 1.440 phút, xử lý 2.880 phút, nhắc đến hạn hoặc quá hạn. |
| #25 `gs25_receiving.cron_receiving_quarantine` | Hằng ngày nhắc quản lý Receiving có quyền đọc khi tồn cách ly dương đã qua ngưỡng. | Chỉ cần bật cho ca nhắc tồn cách ly. Cần fixture đủ điều kiện và ngưỡng dương. Ngưỡng DEV bằng 0 nên vẫn không nhắc nếu chỉ bật lịch. |
| #26 `gs25_receiving.cron_receiving_shelf` | Hằng giờ nhắc quản lý Receiving có quyền đọc khi định mức và sơ đồ kệ đang hiệu lực, có nhu cầu lên kệ. Không tạo điều chuyển. | Chỉ cần bật cho ca thông báo nhu cầu kệ. Các ca dashboard và điều chuyển thủ công không phụ thuộc lịch. |

Giữ neutralization và thư ngoài hệ thống bị vô hiệu hóa. Mỗi lịch chỉ xem xét kích hoạt riêng sau khi duyệt database, phạm vi công ty, người nhận và hiệu ứng ghi. Không bật hoặc chạy thủ công lịch trong đợt triển khai này.

### W10-TEST · Hồi quy tổng hợp bản .0.3

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Bằng chứng W10-TEST gốc | 244 PASS, 0 FAIL, 2 PARTIAL, 1 BLOCKED, 2 NOT TESTED | 249 ca độc lập tại checkpoint gốc. Giữ nguyên báo cáo gốc và không cộng lại các lượt chạy trùng. |
| Hồi quy mục tiêu | 15 PASS ISOLATED | Quyền, giữ chỗ, cách ly, lịch Date Check và thông báo Cron trên Odoo 19/PostgreSQL .0.3. |
| Cron #23 · chạy lặp | PASS ISOLATED | Gọi hai lần bằng user cấu hình, đúng một nháp chưa cấp mã và một thông báo cho sản phẩm fixture. Số picking/move và cờ active giữ nguyên. Rollback sau kiểm. |
| POS 50.000 dòng và KPI theo thời gian | PASS ISOLATED | Tệp đơn bị chặn đúng giới hạn 20.000. Chia ba tệp xác nhận 50.000 dòng, replay 0/3/49.997, giữ tồn/chứng từ kho. KPI, drill-down và biểu đồ thời gian khớp. KPI 144,4 ms/42 SQL, Pivot 143,6 ms/1 SQL trong cùng fixture. |
| Quyền hiệu lực và Date Check legacy | PARTIAL nghiệm thu DEV | ORM chỉ đọc xác minh sáu tài khoản và phạm vi quant. Còn thiếu đơn Purchase/POS và minh chứng phù hợp để thử quyền trên bản ghi thật. Đọc được 22 phiếu Date Check, gồm 10 phiếu done legacy. |
| Bảo toàn DEV | PASS DEV | Đối chiếu lại 43/43 fingerprint của đợt .0.3. Cả bốn Add-on installed đúng bản. Cron #22/#27 bật và có bằng chứng chạy theo lịch, #23–26 tắt, neutralization giữ true. |
| UX-C06 · wizard bổ sung lên kệ | FAIL tiêu chí focus, UX-STD PARTIAL | Chrome có cửa sổ trên cách ly mở wizard từ form bằng Enter, Tab giữ trong wizard và Escape đóng thành công. Focus rơi về `BODY`. Nghiệm thu bằng phiên thật trên DEV chưa chạy. |

Ma trận đủ Test ID, kỳ vọng, bằng chứng và thao tác còn lại tại [12_W10_CONSOLIDATED_ACCEPTANCE.md](12_W10_CONSOLIDATED_ACCEPTANCE.md). Bằng chứng mới tại `%TEMP%\gs25-w10-consolidated`. Kết quả cách ly không thay thế ca nghiệm thu DEV.
