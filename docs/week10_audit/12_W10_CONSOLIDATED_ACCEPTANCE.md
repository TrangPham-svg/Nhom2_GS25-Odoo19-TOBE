# W10-TEST · Ma trận hồi quy và nghiệm thu tổng hợp

Ngày đối chiếu 13/12/2026, giờ Việt Nam. Ma trận bổ sung cho [kế hoạch kiểm thử](08_TESTING_PLAN.md), [quyết định nghiệp vụ](05_BUSINESS_DECISIONS.md), [sổ FIX](09_BUG_FIX_REGISTER.md) và [kết quả gốc](11_TESTING_RESULTS.md). Dùng lại bằng chứng còn hiệu lực và chạy lại các đường dẫn bị ảnh hưởng. Bản `.0.3` thay đổi dashboard, giao diện báo cáo và phép tổng hợp QC. Diff từ checkpoint W10-TEST giữ phần lõi POS, tồn khả dụng, xử lý kho, phân quyền, Cron và migration đã kiểm.

| Mốc | Commit hoặc phiên bản |
| --- | --- |
| W10-TEST ban đầu | `db1ef58a76937266024a5eb0a95cf79f5a6ae5ce` (mã nguồn); `022cea174646da00f3b0ce6c0576ad56c6914921` (tài liệu) |
| DEV và nguồn tương đương dùng trên fixture (.0.3) | `6ff49c10aedb22fffa91a7a5a62295de8ede56b8`; Dashboard 19.0.1.0.3, Replenishment 19.0.17.0.3, Receiving 19.0.24.0.3, Date Check 19.0.14.0.3 |
| Chốt bằng chứng W10-REPORT | `bf8a7ce4d19f9cd0e74cfbe6c7dabbd56b922604` (hai tài liệu, cùng mã nguồn DEV) |

**Cách đọc trạng thái.** PASS là bằng chứng đạt đúng tiêu chí ghi trong hàng. PASS DEV là kiểm kỹ thuật trên DEV; PASS giao diện DEV là Chrome tự động trên DEV. PASS ISOLATED là ca xác định đã đạt trên fixture. TESTED ISOLATED là trạng thái của hạng mục nghiệp vụ có bằng chứng cách ly, còn nghiệm thu DEV. PARTIAL là có bằng chứng cho một phần. FAIL là quan sát sai kỳ vọng trong ca thực thi. BLOCKED là thiếu điều kiện nghiệp vụ, dữ liệu hoặc quyền để kết luận. NOT RUN là chưa chạy. 249 kết quả gốc gồm 244 PASS (192 ORM và 52 ca chuyên biệt), 0 FAIL, 2 PARTIAL, 1 BLOCKED, 2 NOT TESTED. Các lần đối chiếu/chạy lại ở đây không cộng vào tổng đó.

## Ma trận tích hợp và kiểm soát

| Test ID | Chức năng | Mong đợi | Thực tế | Môi trường | Checkpoint | Bằng chứng | Trạng thái | Còn lại |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ORM-RP · W10-RP01/CORE01/RP02 | POS, tồn đủ điều kiện, DX và bàn giao | Phân loại POS đúng, giữ lô/HSD, tách thiếu DW khỏi sai lệch nhận | 56 ca gốc; fixture 30 đặt/25 bàn giao/23 nhận tách 5 và 2 | Odoo cách ly | W10-TEST | Kết quả gốc và các mục RP01/CORE01/RP02 | PASS ISOLATED | Nghiệm thu tuyến theo tài khoản thật |
| ORM-RC · W10-RC01/RC01B/RC02 | Kiểm đếm, QC, cách ly, kệ, nghĩa vụ | Lưu phiên bản; dòng đạt đi tiếp; lượng chưa đối soát giữ riêng | 114 ca gốc; ba nhóm QC 7/2/1, kiểm video trước gửi và chỉ ghi tồn đủ căn cứ | Odoo cách ly | W10-TEST | Kết quả gốc và các mục RC01/RC01B/RC02 | PASS ISOLATED | Nhánh thất thoát theo OPS-01 |
| ORM-DC · DC-01–05 | Lịch, kiểm theo vị trí, phương án, cách ly/Scrap, báo cáo | Phiếu giữ mã và lịch sử; lịch bình thường không sinh phiếu; nguồn tồn đúng | 22 ca gốc; bản .0.3 chạy lại lịch bình thường và cách ly có giữ chỗ, đều đạt | Odoo cách ly | W10-TEST và .0.3 | Kết quả gốc; `targeted-orm.log` | PASS ISOLATED | Nghiệm thu lịch và cách ly có dữ liệu thật |
| INT-01 · FIX-03/04/10/12 | POS → Min–Max → DX → DW/OUT → NVT/IN → NVT/STOR/cách ly → kệ → Date Check | Không bán hàng cách ly, không tính trùng incoming và không tạo quant âm | POS 8→5, DX đặt 13, 10 đạt/2 cách ly RC/1 trung chuyển; cách ly DC rồi Scrap 15, bảo toàn 2 RC và 1 trung chuyển; không dư giữ chỗ | Odoo/PostgreSQL cách ly | W10-TEST | INT-01 và diff nguồn lõi | PASS ISOLATED | Đối chiếu chuỗi chứng từ có sẵn trên DEV |
| RC01/RC01B · FIX-02 | Đối soát xuất 13, nhận 11, còn 2; hiệu chỉnh xuất ghi thừa | Hàng đạt đi tiếp; thiếu/chưa rõ hoặc đang giữ chỗ vẫn mở và không ghi tồn tùy tiện | Fixture 13/11/2; hiệu chỉnh có chứng từ gốc; bản .0.3 kiểm lại giữ trung chuyển và rollback nguyên tử khi có reservation | Odoo cách ly | W10-TEST và .0.3 | RC01B; 2 ca trong `targeted-orm.log` | PARTIAL | Còn OPS-01 |
| OPS-01 · FIX-02 | Thất thoát vận chuyển đã xác minh | Ghi giảm bằng chứng từ hợp lệ sau khi có vị trí và thẩm quyền được duyệt | Nhánh chưa có chính sách hạch toán/vị trí tổn thất và vai trò phê duyệt được chốt | Phân tích nghiệp vụ | W10-TEST và .0.3 | Quyết định RC-01/04, sổ FIX | BLOCKED | Chốt vị trí tổn thất, thẩm quyền và quy trình chứng từ hoặc chấp nhận hoãn chính thức |
| CON-01–06, CON-35 | Giữ chỗ, POS trùng, DW/SL/QC, hiệu chỉnh và đếm lại | Giao dịch thắng tạo một kết quả; giữ chỗ/rollback đúng | CON-01: cách ly 6 và giữ 4; các ca còn lại không ghi lặp sau cạnh tranh | PostgreSQL cách ly, phiên độc lập | W10-TEST | Kết quả CON; ORM .0.3 bổ sung riêng ca giữ chỗ | PASS ISOLATED | Giữ bằng chứng PostgreSQL gốc |
| CON-07–22 | Chốt nhận hàng, workflow Receiving, lập phiếu kệ | Không vượt lượng hoặc tạo chứng từ trùng | 16 ca độc lập qua các chốt chứng từ, nhận và kệ | PostgreSQL cách ly | W10-TEST | Kết quả CON-07–22 | PASS ISOLATED | Không cần lặp trên DEV |
| CON-23–25 | Cron SLA, cách ly, kệ | Không nhắc trùng khi tranh chấp | Ba ca độc lập đạt | PostgreSQL cách ly | W10-TEST | Kết quả CON-23–25 | PASS ISOLATED | Theo dõi theo lịch nếu được duyệt bật |
| CON-26–34 | POS live, POS/kệ cạnh tranh Date Check, Date Check đồng thời | Chung nguồn thì không ăn hai lần, bảo toàn dấu vết | 9 ca độc lập đạt, gồm POS/kệ tranh nguồn Date Check và đồng thời của Date Check | PostgreSQL cách ly | W10-TEST | Kết quả CON-26–34 | PASS ISOLATED | Không tạo race trên DEV |
| SEC-01 · FIX-11 | Quyền HTTP mở tài liệu Receiving và Date Check | Người có quyền đọc; ngoài phạm vi và ẩn danh bị chặn | Sáu vai trò/ẩn danh đã kiểm; DW chỉ đọc chứng cứ hồ sơ được chuyển. DEV thiếu video/QC gắn cờ và tệp đính kèm phiếu DC để lập mẫu tương đương | HTTP cách ly, ORM chỉ đọc DEV | W10-TEST và .0.3 | SEC-01, `dev-rights.log` | TESTED ISOLATED | Ca HTTP trên bản ghi thật BLOCKED vì thiếu mẫu; nghiệm thu khi có chứng cứ hợp lệ |
| SEC-02 · FIX-08 | ACL Purchase, POS chuẩn và POS CSV | Quyền native theo nhóm; CSV theo nhóm GS25 | Fixture có cài Purchase/POS kiểm lẫn quyền âm/dương; ca CSV chạy lại .0.3 đạt | Odoo cách ly | W10-TEST và .0.3 | SEC-02, `targeted-orm.log` | PASS ISOLATED | Đối chiếu tài khoản thật tại SEC-04 |
| SEC-03 · FIX-06 | Phạm vi Inventory, điều chuyển, kiểm kê và xuất | NV/DW chỉ tác nghiệp đúng kho, đúng loại và đúng bước | Hồi quy kiểm kê, xuất, chặn tạo Picking/Scrap trực tiếp đạt; ORM DEV xác nhận quant không vượt kho. Inventory chuẩn vẫn có ACL cấp model R/W/C | ORM DEV chỉ đọc + cách ly | .0.3 | `dev-rights.log`, `targeted-orm.log`, SEC-03 | PARTIAL | Nghiệm thu menu, bản ghi, thao tác được phép/bị chặn qua lối chuẩn |
| SEC-04 · FIX-08 | Quyền hiệu lực trên sáu tài khoản DEV | Đối chiếu ACL và phạm vi với từng nhóm/nghiệp vụ | Purchase cấp model R/W/C cho cả sáu; POS native R cho cả sáu, W/C IDs 2/8/9. CSV R/W/C chỉ 2/8. Truy vấn trả 0 đơn Purchase/POS chuẩn phù hợp để nghiệm thu bản ghi | ORM DEV chỉ đọc, `with_user` | .0.3 | `dev-rights.log` | PARTIAL | Kiểm menu và quyền trên bản ghi thật khi có; người dùng xác nhận quyền kiêm nhiệm |
| SEC-05 · FIX-07 | DW còn nhóm Date Check lịch sử | DW không vào hồ sơ DC của NVT | Ca ORM từ chối đạt trên .0.3; kiểm kỹ thuật DEV trước đó từ chối dashboard DW | Cách ly và DEV | .0.3 | Kết quả W10-SEC, báo cáo DEV, `targeted-orm.log` | TESTED ISOLATED | Nghiệm thu Chrome tài khoản DW theo menu và liên kết |
| MIG-01 | Nâng cấp từ tuần 7 và tương thích phiếu DC | Giữ mã, trạng thái, chatter, tồn, Scrap, tệp và Sequence | 8/8 phiếu fixture gồm DC-023 mô phỏng, 10/10 fingerprint. DEV đọc được 22 phiếu, gồm 10 phiếu done legacy có lượng xử lý lịch sử với trường execution/posted rỗng hoặc 0 | Restore nâng cấp cách ly, ORM DEV chỉ đọc | W10-TEST và .0.3 | MIG-01, `dev-rights.log` | PASS ISOLATED | Kiểm màn hình legacy ở UAT, không suy số thiếu từ tổng tồn hiện tại |
| MIG-02 · DEP-01 | Backup, restore và bảo toàn DEV | Nạp registry, đọc được tệp vật lý, dữ liệu/Sequence khớp | W10-TEST restore 10/10; rollout .0.3 kiểm 13 checksum, phục hồi registry .0.2, đọc 1.732 tệp. Đối chiếu lại 43/43 fingerprint trước/sau rollout, gồm Sequence | Restore cách ly và fingerprint DEV lưu lúc nâng cấp | W10-TEST và .0.3 | `dashboard-final-20261213-084927`, MIG-02 | PASS DEV | Fingerprint có mốc rollout; thống kê hiện tại không thay thế bộ đó |
| UI-01/02 · RPT-01–04 | Đa công ty, báo cáo List/Pivot/Graph và drill-down | KPI/chi tiết khớp cùng công ty và kỳ | Phân quyền fixture; run Chrome DEV .0.3 chuyển List/Pivot/tải lại/List giữ 5 dòng RP, RC 4 và DC 1 qua List/Pivot/Graph/List | Chrome cách ly và DEV | W10-TEST và .0.3 | DEV-RP-01 và log/ảnh W10-REPORT | PASS giao diện DEV | Chọn một drill-down đại diện khi nghiệm thu bằng vai trò thật |
| DASH-UX-01–08 | Dashboard, hiển thị và lọc | 11 tab mở, nhãn/màu/trục đúng, không lỗi OWL | 11/11 Chrome DEV; trục đếm nguyên, QC 0–100, badge hết hạn và các nhóm màu; Responsive 1280/1024/768 và tình huống dữ liệu biên đã kiểm cách ly | Chrome DEV và cách ly | .0.3 | W10-REPORT, ảnh và log backup DEV | PASS giao diện DEV | Đối chiếu ca dữ liệu thật còn thiếu tại dòng kế tiếp |
| DASH-DC-Lịch/Cách ly | Truy xuất lịch và tồn cách ly có dữ liệu | KPI khớp lịch/lô/vị trí và quyền | DEV chỉ có empty state + Calendar; fixture có lịch quá hạn/hôm nay/sắp đến và lô 3,5 đơn vị qua hai vị trí | Chrome/ORM DEV và cách ly | .0.3 | Kết quả W10-REPORT | PARTIAL | Nghiệm thu DEV khi có dữ liệu nghiệp vụ tự nhiên |
| PERF-POS-01–05 | POS lịch sử 1.000–50.000 dòng | Đủ dữ liệu hợp lệ, replay bị chặn, không đổi tồn | Cả năm cỡ đạt. Lần mới .0.3 xác nhận 50.000 qua 20k + 20k + 10k, replay 0/3/49.997, tồn/chứng từ khớp | Odoo/PostgreSQL cách ly | W10-TEST và .0.3 | Bảng số đo bên dưới, `pos-50k-current.log` | PASS ISOLATED | Hoàn tất yêu cầu tải |
| PERF-RPT-01/PERF-UI-01 | Báo cáo tải lớn, tốc độ hiển thị KPI | KPI và drill-down cùng tập bản ghi, Pivot theo nhóm đúng | Gốc có benchmark UI; run .0.3 KPI 50.001 gồm 1 dòng fixture có sẵn, drill-down và chuỗi thời gian khớp. KPI 144,4 ms/42 SQL; Pivot 143,6 ms/1 SQL | ORM cách ly, Chrome gốc | W10-TEST và .0.3 | `pos-50k-current.log`, PERF-UI-01 | PASS ISOLATED | Không phát sinh ngưỡng hiệu năng mới |
| UX-C06 · UAT-01 | Khôi phục focus khi đóng wizard bằng phím | Focus trở lại nút mở, Tab giữ trong wizard | Enter trên dòng mở form định mức. Từ nút trên form, Enter mở wizard và Tab ở trong wizard, không có lỗi JS. Escape đóng wizard nhưng focus về `BODY` | Chrome có cửa sổ cách ly; DEV chưa nghiệm thu | .0.3 | `focus-form.log`, `shelf-focus-before.png`, `shelf-focus-after.png` | FAIL tiêu chí khôi phục focus; UX-STD PARTIAL | Người dùng xác nhận trên phiên DEV và ghi phần tử nhận focus |
| UAT-DEV · DEP-DEMO | Nghiệm thu thủ công bản .0.3 và môi trường DEMO | Vai trò thật xác nhận các điểm còn lại | Chưa có nghiệm thu thủ công .0.3 đủ phạm vi; DEMO ngoài phạm vi | DEV thủ công/DEMO | .0.3 | Bảng smoke và checklist bên dưới | NOT RUN | Nghiệm thu theo checklist; DEMO chỉ khi phê duyệt riêng |

## Tải POS lịch sử

| Số dòng | Xác nhận lần đầu | Replay hợp lệ/lỗi/trùng | Nạp + kiểm + xác nhận | Kiểm replay | RAM đỉnh Odoo |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1.000 | 1.000 | 0/1/999 | 1,01 s | 0,66 s | 132 MiB |
| 5.000 | 5.000 | 0/1/4.999 | 4,89 s | 3,11 s | 149 MiB |
| 10.000 | 10.000 | 0/1/9.999 | 8,39 s | 6,46 s | 167 MiB |
| 20.000 | 20.000 | 0/1/19.999 | 18,68 s | 12,89 s | 212 MiB |
| 50.000 | 50.000 qua ba tệp | 0/3/49.997 | 47,22 s | 36,95 s | 243 MiB |

Mỗi lần đầu có 0 lỗi và 0 trùng. Bộ số đo trên thuộc checkpoint gốc, gồm CPU, SQL và snapshot PostgreSQL trong [kết quả gốc](11_TESTING_RESULTS.md#tải-pos-lịch-sử). Ca .0.3 dùng fixture khác, ghi nhận 50.000 dòng, 100.000 đơn vị cùng UoM, RAM đỉnh 247 MiB. Một tệp 50.000 dòng bị chặn tại giới hạn 20.000, ba tệp hợp lệ được xác nhận. Tồn, reservation, lô, picking, move/move line và Scrap giữ nguyên theo đối chiếu. Dữ liệu thử được rollback.

## Cron và thông báo

DEV giữ `database.is_neutralized=true`, #22/#27 bật và #23–26 tắt. Lượt chạy tự nhiên bản .0.3 đã ghi nhận #22 và #27 đều thành công. Mẫu chỉ đọc ngày 13/12 cho thấy #22 lastcall 10:12:33, #27 lastcall 09:45:17, cả hai `failure_count=0`. Bằng chứng thực thi lịch trên DEV và chức năng gửi đúng người trong fixture có phạm vi khác nhau. Không kích hoạt lịch trên DEV hoặc DEMO.

| Test ID | Chức năng | Mong đợi | Thực tế | Môi trường | Phiên bản | Bằng chứng | Trạng thái | Còn lại |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CRON #22 · FIX-09 | Nhắc lượt kiểm và lô cần kiểm tra lại | Đúng hạn, đối tượng, liên kết; nhắc lặp không trùng; kiểm bình thường không sinh phiếu | Có lần chạy tự nhiên trên DEV. Fixture kiểm lịch, người được giao, quyền đọc, liên kết và chống nhắc trùng | DEV và cách ly | W10-TEST và .0.3 | W10-DC, log rollout và `targeted-orm.log` | PASS DEV thực thi; PASS ISOLATED chức năng | Xác nhận thông báo trong tài khoản thật khi có lịch đủ điều kiện |
| CRON #23 | Đề xuất tự động | Có ứng viên đủ điều kiện thì sinh nháp chưa cấp mã; báo quản lý cùng công ty và có quyền; ứng viên đã có đề xuất mở bị loại | Hai ca ORM kiểm ứng viên, nháp, người nhận/link và thông báo khi gửi duyệt đạt. Ca mới gọi hai lần bằng user cấu hình, giữ đúng một nháp và một thông báo cho sản phẩm fixture, không tạo picking/move. Rollback sau kiểm. | ORM cách ly | .0.3 | `targeted-orm.log` và `cron23-repeat.log` | PASS ISOLATED; DEV NOT RUN | Giữ tắt theo cấu hình DEV |
| CRON-01 / #24 | SLA tiếp nhận và xử lý | Đúng hồ sơ đến hạn và người nhận theo phạm vi, không nhắc trùng | Ca cron theo user cấu hình, quyền, idempotency và rollback đạt | ORM/PostgreSQL cách ly | W10-TEST và .0.3 | CRON-01, CON-23, `targeted-orm.log` | PASS ISOLATED; DEV NOT RUN | Chỉ bật khi phạm vi/lịch được duyệt |
| CRON-02 / #25 | Cách ly quá ngưỡng | Đúng hồ sơ và người nhận, không tạo chứng từ tồn | Nhắc đúng mẫu cách ly, ca lặp đạt. DEV đang tắt và cấu hình ngưỡng bằng 0 | ORM/PostgreSQL cách ly | W10-TEST và .0.3 | CRON-02, CON-24, `targeted-orm.log` | PASS ISOLATED; DEV NOT RUN | Ca DEMO cần fixture ngưỡng dương và phê duyệt |
| CRON-03 / #26 | Nhắc bổ sung kệ | Có nhu cầu đủ điều kiện mới nhắc quản lý; không tạo điều chuyển, không nhắc trùng | Ca điều kiện, lặp, quyền và không ghi tồn đạt | ORM/PostgreSQL cách ly | W10-TEST và .0.3 | CRON-03, CON-25, `targeted-orm.log` | PASS ISOLATED; DEV NOT RUN | Giữ tắt theo cấu hình DEV |
| CRON #27 | Cảnh báo hạn sử dụng | Chỉ tồn bán đúng cửa hàng, đúng người nhận; một dấu vết mỗi giai đoạn/HSD | DEV chạy tự nhiên thành công. Fixture .0.3 gửi đúng quản lý và nhân viên cửa hàng; chạy lại không lặp cùng giai đoạn | DEV và ORM cách ly | .0.3 | Log rollout, 2 ca trong `targeted-orm.log` | PASS DEV thực thi; PASS ISOLATED chức năng | Nghiệm thu một thông báo thật nếu có lô đủ điều kiện và chưa cảnh báo |

## Trạng thái FIX và UX-STD

| Hạng mục | Trạng thái | Bằng chứng hoặc giới hạn chính |
| --- | --- | --- |
| FIX-01 | TESTED ISOLATED | POS lịch sử đủ năm mức và chạy lại mức 50.000; việc phân loại POS-007/008 thật còn chờ xử lý riêng |
| FIX-02 | PARTIAL | Hiệu chỉnh có bằng chứng; nhánh thất thoát BLOCKED |
| FIX-03 | TESTED ISOLATED | Tồn đủ điều kiện và forecast qua INT-01 |
| FIX-04 | TESTED ISOLATED | Tồn kệ, FEFO, snapshot và 200 định mức trong hồi quy gốc |
| FIX-05 | TESTED ISOLATED | DW/OUT, NVT/IN, checklist, backorder và cạnh tranh bàn giao |
| FIX-06 | PARTIAL | Kiểm quan sát DEV theo kho và hồi quy các chốt ORM, còn thao tác Inventory chuẩn theo vai trò |
| FIX-07 | TESTED ISOLATED | DW kiêm nhóm Date Check bị chặn; còn nghiệm thu theo vai trò trên Chrome |
| FIX-08 | PARTIAL | Đã có quyền cấp model của sáu tài khoản thật; chưa đủ bằng chứng quyền trên đơn Purchase/POS thật |
| FIX-09 | TESTED ISOLATED | Thông báo Date Check đúng lịch, người và link trên fixture; DEV có bằng chứng Cron chạy |
| FIX-10 | TESTED ISOLATED | Đối chiếu theo vị trí, giữ lịch sử và dùng chứng từ chuẩn |
| FIX-11 | TESTED ISOLATED | Ca HTTP trên DEV BLOCKED vì chưa có mẫu chứng cứ phù hợp |
| FIX-12 | TESTED ISOLATED | POS theo nguồn kệ và cạnh tranh với Date Check |
| UX-STD | PARTIAL | UX-C06 còn nghiệm thu DEV bằng Chrome có cửa sổ |

## Nghiệm thu DEV còn lại và điều kiện chốt

Trạng thái chốt checkpoint GitHub là **CONDITIONAL GO**. Tiếp tục các ca nghiệm thu thủ công và quyết định nghiệp vụ còn lại sau khi lưu checkpoint trên nhánh tuần 10.

1. Nhân viên NVT, quản lý NVT và DW đăng nhập riêng, mở Inventory/Purchase/POS theo quyền thật. Kiểm kho NVT/DW, menu và các liên kết chứng từ có sẵn. Xác nhận với chủ nghiệp vụ quyền kiêm nhiệm Purchase/POS. Thao tác ghi chỉ thuộc kịch bản được duyệt riêng.
2. Mở một chuỗi cung ứng hiện có và một phiếu Date Check legacy, đối chiếu lô, chứng từ nguồn, trạng thái và lượng lịch sử. Khi có minh chứng thật, thử mở cùng liên kết bằng tài khoản có quyền và tài khoản ngoài phạm vi. Khi có lịch hoặc tồn cách ly thật, đối chiếu KPI và drill-down đúng bản ghi. Không cần mở lại 11 tab.
3. Trên Chrome có cửa sổ, dùng Tab → Enter để mở wizard đã kiểm, Tab qua ô/thao tác và Escape để đóng. Ghi nhận nút nhận lại focus. Không xác nhận wizard hay tạo chứng từ.
4. Xác nhận chính sách thất thoát hoặc chấp nhận chính thức hoãn nhánh OPS-01. Chỉ chốt W10-TEST khi các mục bắt buộc ở trên có bằng chứng đạt hoặc người dùng chấp nhận rõ từng giới hạn. DEV hiện chạy .0.3, chưa có lý do nâng cấp lại. Việc triển khai tiếp theo hoặc DEMO cần quyết định riêng.

Source Add-on trong worktree cách ly `18557800ccb671637f24c94a09788e763005f225` giống source Add-on tại `6ff49c1` theo Git diff. Bằng chứng mới lưu ngoài Git tại `%TEMP%\gs25-w10-consolidated`. Bằng chứng rollout và fingerprint lưu tại `C:\Users\PC\GS25-Backups\dashboard-final-20261213-084927`. 15 ca ORM mục tiêu chạy lại đạt trên bản .0.3. DEV chỉ truy vấn và dùng bằng chứng quan sát đã lưu. Không tạo fixture hoặc thay đổi Cron/quyền/dữ liệu DEV, không truy cập DEMO, không sửa source.
