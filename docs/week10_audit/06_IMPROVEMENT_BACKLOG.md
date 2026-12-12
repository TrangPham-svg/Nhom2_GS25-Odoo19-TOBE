# Backlog cải tiến tuần 10

23 mã dưới đây liên kết tới các mục cùng mã trong [quyết định nghiệp vụ](05_BUSINESS_DECISIONS.md). Các thiết kế đều là **APPROVED DESIGN**. Cột tiến độ ghi trạng thái source/kiểm thử riêng. Chưa có bản tuần 10 ở trạng thái **DEPLOYED DEV** hoặc **ACCEPTED DEV**. Ca chưa chạy được ghi là dự kiến trong [kế hoạch kiểm thử](08_TESTING_PLAN.md), bằng chứng đã có lưu ở [kết quả](11_TESTING_RESULTS.md).

| Mã quyết định | Module, phạm vi | Tiến độ | Gói và phụ thuộc | Nghiệm thu và ca/bằng chứng | Rủi ro hoặc việc còn mở |
| --- | --- | --- | --- | --- | --- |
| RP-01 | RP · nhập POS và báo cáo sản lượng | TESTED ISOLATED | W10-RP01; dữ liệu POS, W10-DEPLOY | A01–E06; hai mục đích, đúng tồn/khóa/chống trùng | POS-007/008 chờ phân loại trên DEV có phê duyệt. |
| RP-02 | RP/RC, tích hợp DC · nhu cầu và nguồn | TESTED ISOLATED cho CORE01; PARTIAL liên thông DC | W10-CORE01; W10-DC, W10-TEST | CORE01 A–I; dự báo, reservation, thiếu DW và hồi quy cách ly DC | Không đổi forecast chuẩn; DC hiện chỉ được đọc quyết định loại bỏ. |
| RP-03 | RP/RC · DW/OUT và bàn giao | PARTIAL | W10-RP02; nguồn CORE01, chốt chứng từ gốc khi liên quan RC01B | RP02-01/02; FEFO, HSD, nhiều lô, người/thời điểm bàn giao | Kiểm khi đặt đã có. Kiểm khi xuất và checklist còn mở. |
| RC-01 | RC/RP · tiếp nhận và sai lệch | PARTIAL / hai nhánh BLOCKED | W10-RC01, W10-RC01B; Inventory chuẩn | Fixture 13/11/2; RC01B-01/02 dự kiến | Chứng từ xuất thừa/thất thoát, vị trí và thẩm quyền chưa chốt. |
| RC-02 | RC · kiểm đếm, video, đính kèm | PARTIAL | W10-RC02; W10-SEC cho quyền tệp | RC02-01/02; đếm 0, phiên bản, tải và đọc đúng vai trò | Dung lượng, trường hợp thiếu video, thiết bị quét cần khảo sát. |
| RC-03 | RC · QC và hồ sơ KĐ | PARTIAL | W10-RC02; RC01 và cấu hình HSD | RC02-03; ba nhóm lượng, nhiều lô, truy vết KĐ | RC01 chỉ tách hiển thị theo phân loại hiện hành. |
| RC-04 | RC, RP/DC · cách ly và phương án | TESTED ISOLATED trong RC01 | W10-RC01; RC01B/SEC và liên thông DC | 173 ORM theo phạm vi hồi quy, ca trả từng phần, Scrap/giải phóng và cạnh tranh | Xử lý tồn gốc theo RC-01; quyền tổng thể theo SEC-02/04. |
| RC-05 | RC/RP · bổ sung kệ | TESTED ISOLATED | W10-CORE01; hồi quy sau W10-DC | CORE01 E/I; FEFO, giữ chỗ, chuyển đang thực hiện, thao tác NV | Cách ly mới của DC cần kiểm lại nhu cầu và nguồn. |
| DC-01 | DC · định kỳ, cảnh báo và nhắc lại | PARTIAL ở baseline | W10-DC; SEC-03/05 | DC-01; lịch và nhận đúng người, mở hồ sơ được, kiểm chống trùng | Chưa có bằng chứng lịch định kỳ theo thiết kế mới. |
| DC-02 | DC/Inventory · kiểm đếm theo vị trí | PARTIAL ở baseline | W10-DC; CORE01, SEC-04 | DC-02; snapshot, lệch vị trí/lượng, lịch sử và giữ mã | Chốt thao tác Inventory chuẩn và thẩm quyền khi có lệch. |
| DC-03 | DC · phương án cuối và thông báo | PARTIAL ở baseline | W10-DC; DC-02, SEC-03 | DC-03; nhân viên gửi không đề xuất, quản lý quyết định có lý do, báo đúng người | Giữ nguyên phương án gốc và dữ liệu lịch sử đã duyệt. |
| DC-04 | DC/RC/Inventory · cách ly và thực hiện | PARTIAL ở baseline | W10-DC; RC-04, CORE01, SEC-03/04 | DC-04 và INT-01; chuyển cách ly, chứng từ, chống trùng RC/DC | Tích hợp nguồn cách ly và kiểm cạnh tranh sau thay đổi. |
| DC-05 | DC/RC · báo cáo và liên thông | PARTIAL ở baseline | W10-DC, W10-REPORT; DC-01–04 | DC-05 và RPT-04; tồn bán/cách ly, lượng và tiến độ đúng | Giữ ba báo cáo và đọc nguồn chung. |
| UX-STD | RP/RC/DC · màn hình nghiệp vụ | PARTIAL, có UI baseline và RC01 | W10-UX, thay tên đợt kế hoạch W10-UX01; luồng và quyền đã chốt | UX-01; Chrome theo vai trò, bàn phím, nhãn, trạng thái và màn hình nhỏ | Dùng action/filter trước khi cân nhắc màn hình mới. |
| UX-RPT-01 | RP/RC/DC · quy chuẩn Dashboard/báo cáo | PENDING | W10-REPORT; SEC-05, dữ liệu nghiệp vụ ổn định | RPT-01; OWL/Odoo 19, ngày, nhãn trạng thái, UoM và drill-down | Phân biệt snapshot/kỳ, không phát sinh công thức riêng. |
| UX-RPT-02 | RP · Dashboard và 4 báo cáo | PENDING dashboard | W10-REPORT; RP-01/02/03, SEC-01/05 | RPT-02; ba vùng Dashboard và đối chiếu POS, nhu cầu, bàn giao | Chỉ tiêu bàn giao chờ RP-03. |
| UX-RPT-03 | RC · Dashboard 4 tab, 8 báo cáo | PENDING dashboard | W10-REPORT; RC-01–05, SEC-02/05 | RPT-03; tám báo cáo, giữ XML ID/model/field/mã | Giữ thuật ngữ Ngoại lệ; thời hạn là cấu hình mô phỏng. |
| UX-RPT-04 | DC/RC · Dashboard 4 tab và 3 báo cáo | PENDING dashboard | W10-REPORT; DC-01–05, SEC-03/05 | RPT-04; ba tên cũ, lịch và nguồn cách ly RC/DC | Calendar phụ thuộc model lịch. |
| SEC-01 | RP/Inventory · NV/QL NVT, DW và POS | PENDING ma trận mục tiêu | W10-SEC; RP-01/03, SEC-04 | SEC-01; menu, create/read/write, POS và DW bị hạn chế | Không áp thêm quyền hoặc đánh đồng đọc chéo với thao tác. |
| SEC-02 | RC/Inventory · Intake, QC, ngoại lệ và kệ | PARTIAL trong RC01, PENDING ma trận | W10-SEC; RC-01/04 và SEC-04 | SEC-02; DW không ghi QC NVT, quản lý xác nhận, giữ lịch sử hủy/xóa | Ma trận tổng thể và hai nhánh FIX-02 còn mở. |
| SEC-03 | DC/RC · quyền DC và nhóm của DW | PENDING ma trận mục tiêu | W10-SEC; DC-01–04, SEC-04 | SEC-03; kiểm từng actor, bàn giao DC-023, không gửi DW | Chưa thu nhóm Date Check User của tài khoản thực tế. |
| SEC-04 | Inventory · phạm vi kho, kiểm kê và master data | PENDING ma trận mục tiêu | W10-SEC; DC-02/04, RP-03 | SEC-04; thử đi vòng ở Inventory chuẩn, quyền đọc chéo và phê duyệt đúng kho | Rule chuẩn theo công ty; giữ quyền tác nghiệp Inventory cần thiết. |
| SEC-05 | RP/RC/DC · báo cáo, Cron, OdooBot, chứng cứ | PENDING ma trận mục tiêu | W10-SEC; FIX-11/W10-RC02; W10-REPORT hồi quy | SEC-05; menu/view/RPC, wizard, import/export, file và audit | Kiểm quyền theo đúng hồ sơ; chứng cứ DEV chưa được xác minh tại audit. |

### DATA và cấu hình

Các mã lịch sử được giữ khi có nguồn. Dòng chưa có mã dùng tham chiếu audit hoặc tên đối tượng, không tạo task trùng. Số liệu bên dưới theo [AUDIT-03](03_DATA_CONFIGURATION_AUDIT.md).

| Mã hoặc tham chiếu | Quyết định, module | Tiến độ | Gói và phụ thuộc | Nghiệm thu và minh chứng | Rủi ro hoặc việc còn mở |
| --- | --- | --- | --- | --- | --- |
| A03-04 / POS-007, POS-008 → FIX-01 | RP-01 · RP/POS | TESTED ISOLATED bằng fixture; PENDING DEV | W10-DEPLOY sau RP01 và phê duyệt thao tác | So mã/nguồn SOH, 169/207 và 173/196; xác nhận lịch sử, tồn/Sequence đối chiếu | Chưa phân loại trên DEV; không nhập hay giảm tồn lại. |
| GS25-0007 / danh mục và route | RP-02, SEC-04 · sản phẩm/Min–Max | PENDING xác minh nguồn | W10-TEST đối chiếu; W10-DEPLOY chỉ khi được phê duyệt riêng | So tên, hương vị, barcode, SOH và route dự kiến | Chưa tự đổi tên, mã, route hoặc định mức. |
| DATA-FIX-01/02 | SEC-04 · danh mục nhập nhầm | Đợt dữ liệu lịch sử; ngoài thay đổi CONSOLIDATE | Rà bảo toàn tại W10-DEPLOY nếu có phê duyệt | Biên bản dọn và số lượng AUDIT-03; giữ danh mục thật và Tiền tip | Không lặp dọn hoặc import trên DEV. |
| DATA-IMAGE-01/02 | SEC-04 · ảnh sản phẩm | Lịch sử cập nhật theo từng đợt; PENDING nguồn danh sách cuối | Dùng lại hiện trạng; chỉ xử lý đợt ảnh khi được duyệt riêng | Checklist mã/barcode/quy cách và nguồn ảnh; AUDIT-03 ghi metadata, không xác nhận từng ảnh | Metadata không đủ xác nhận đúng ảnh hoặc quyền sử dụng. |
| A03-06 / SL-00001 → FIX-02; KD-00001 | RC-01/04 · RC/Inventory | PARTIAL; hiệu chỉnh xuất ghi thừa đã có trên source | W10-RC01B; W10-TEST fixture | Giữ mã và chứng từ, dùng fixture 13/11/2; đối chiếu nguồn, lô và tồn | Thất thoát thiếu vị trí tổn thất và thẩm quyền ghi giảm. Hồ sơ thật nằm ngoài phạm vi. |
| A03-09 / 200 Min–Max và 200 định mức kệ | RP-02, RC-05 · RP/RC | TESTED ISOLATED cho logic, DEV PENDING | CORE01 → W10-TEST/DEPLOY | Đối chiếu định mức, route, công ty và lượng xuôi tuyến; CORE01 C/E | Bảo toàn cấu hình hiện hữu, không nhập lại SOH. |
| DC-008, DC-009, DC-023 / lô hết hạn | DC-02/04, SEC-03 · DC/RC | PENDING đối soát trước triển khai | W10-DC/SEC, rồi W10-TEST/DEPLOY | Bảo toàn mã, lịch sử, chủ thể; fixture hết tồn/hết hạn và cách ly | Xử lý hồ sơ thật hoặc chuyển trách nhiệm cần phê duyệt riêng. |
| A03-12 / cấu hình người dùng, Cron và thông báo | SEC-01–05 · ba module, Inventory | PENDING xác minh ma trận thực tế | W10-SEC và W10-DEPLOY | Đối chiếu vai trò, quyền kế thừa và cài đặt mô phỏng; smoke OdooBot/Cron | Giữ nguyên vai trò, Cron, route và tài khoản trong CONSOLIDATE. |

### Hợp nhất IMP/NEW và việc ngoài phạm vi

| Nguồn hoặc nhóm yêu cầu | Mã theo dõi chính | Xử lý backlog |
| --- | --- | --- |
| AUDIT-02 RP18, AUDIT-03 A03-06, RC-IMP về đối soát, trả/giao bù và lượng còn lại | FIX-02 · RC-01/04 | Dùng chung một dòng FIX. Phần source RC01 và hai nhánh RC01B được tách trạng thái, giữ lịch sử thực hiện. |
| Yêu cầu IMP/NEW về POS lịch sử, chống trùng, tồn đủ điều kiện và nguồn kệ | FIX-01/03/04/12 · RP-01/02, RC-05 | Giữ tiến độ W10-RP01/CORE01. Hồi quy DC thuộc W10-TEST, không mở công thức mới. |
| Yêu cầu IMP/NEW về chuẩn bị, xuất và bàn giao DW | FIX-05 · RP-03 | Dùng phần nguồn lúc đặt đã có. Checklist, FEFO/HSD lúc xuất và bàn giao chung W10-RP02. |
| Yêu cầu IMP/NEW về kiểm đếm, QC và minh chứng | RC-02/03 · FIX-11 | W10-RC02 xử lý quy trình/tệp; W10-SEC khảo sát quyền dùng chung. Một mã FIX-11. |
| DC-IMP-01–12 và yêu cầu nâng cao DC | DC-01–05 · FIX-09/10; SEC-03 | Giữ hủy/xóa, tồn khả dụng, mã, ba báo cáo và các kiểm soát cũ làm hồi quy. Phần công việc còn lại thuộc gói có quyết định tương ứng. |
| RP-IMP/PERM theo đề xuất cũ và yêu cầu phân quyền DW–NVT | SEC-01/02/04/05 · FIX-06–08 | Phân biệt số mã theo tài liệu gốc và theo đợt triển khai sau. Quyền mẫu, quyền điều chỉnh và menu báo cáo chỉ ở ma trận mục tiêu. |
| Yêu cầu IMP/NEW về dashboard, báo cáo, UX và chức năng ngoài hệ thống | UX-STD, UX-RPT-01–04, FUTURE-01 | Tách UX nghiệp vụ khỏi báo cáo. FUTURE-01 **DEFERRED** gồm website, ứng dụng ngoài, custom controller/API, tích hợp POS ngoài và vận chuyển ngoài. |

Các mã lịch sử xác định được từ GS25_LATEST_IMPROVEMENTS, yêu cầu nhóm 1A–1C, RC-0 và các đợt triển khai liên quan. Phạm vi đã có làm baseline hồi quy; chỉ phần chênh lệch được đưa vào gói tuần 10.

| Mã lịch sử và gốc | Việc kế thừa hoặc đối chiếu tuần 10 |
| --- | --- |
| RP-IMP-01–05 (nhóm 1A) | Mã DX, nhãn, xóa nháp, lịch sử, thông báo Cron. Giữ hồi quy vòng đời; chốt quyền trong SEC-01/05. |
| RP-IMP-06–12 (nhóm 1B) | Trả bổ sung, gửi lại, lịch sử, từ chối, hủy và chốt quyền. Giữ luồng hiện có. SEC-01 kiểm trường hợp quyền cho phép và quyền bị từ chối. |
| RP-IMP-13–18 (nhóm 1C) | Lượng duyệt, Cron, xóa dòng, UoM/tổng và giao diện tiếng Việt. UX-STD, UX-RPT-01 và SEC-05 dùng lại kết quả. |
| RP-IMP-01–07 (GS25_LATEST_IMPROVEMENTS) | Tài liệu ban đầu dùng cùng số cho nhóm quyền, PERM-01, báo cáo và quyền chạy lịch. Nối SEC-01/02/04/05 và FIX-06–08; giữ nhãn nguồn để tránh nhầm với nhóm 1A–1C. |
| DC-IMP-01–05, 08–12 | Hủy, tồn khi Scrap, menu/báo cáo, cấp mã, xóa nháp và hiển thị. Dùng làm hồi quy DC-01–05, UX-STD, UX-RPT-04. |
| DC-IMP-06/07 (GS25_LATEST_IMPROVEMENTS) | Hạng mục quyền cũ, nối SEC-03 và kiểm quyền nghiệp vụ, không áp ma trận từ kết quả cũ. |
| RC-IMP-01–10, 11–20, 21–32 (RC-A/B/C) | Giữ nền tiếp nhận; RC-01/02 cho đếm chênh lệch và phiên bản, RC-03 cho QC, FIX-02 cho phần thiếu gốc và FIX-11 cho tệp. |
| RC-IMP-33–42, 43–52, 53–64 (RC-D/E/F) | Ngoại lệ SL/KĐ, cách ly, phản hồi và phương án. RC-01/04, FIX-02 và SEC-02 giữ workflow; RC01B chỉ phần chứng từ còn mở. |
| RC-IMP-65–74 (RC-G) | Nhập/lưu kho và nguồn kệ. RC-01/04/05, CORE01, INT-01 giữ lô/HSD, tách lượng và hồi quy dự báo. |
| RC-IMP-75–90 (RC-H) | Báo cáo, thông báo, quyền, hồi quy. Nối UX-RPT-03, SEC-02/05 và INT-01, tận dụng các báo cáo và Cron baseline. |

Bảng 90 mã RC-IMP của RC-0 và tổng hợp 67 mục của AUDIT-02 là hai nguồn khác nhau. Danh mục gốc kiểm từng mã IMP/NEW của 67 mục và sổ mã NEW độc lập chưa có trong nguồn đọc được. Giữ **PENDING_SOURCE** cho các ID thiếu căn cứ, dùng mã quyết định mới đã duyệt ở trên và không suy ra ánh xạ một-một. Các mã FIX tiếp tục truy vết theo [sổ vấn đề](09_BUG_FIX_REGISTER.md).
