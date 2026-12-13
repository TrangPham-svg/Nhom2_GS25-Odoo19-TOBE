# Sổ vấn đề và sửa lỗi

AUDIT-02/03/04 mở các mục dưới đây. Mức ưu tiên được giữ nguyên. **TESTED ISOLATED** xác nhận đúng phạm vi ghi trong bảng; bằng chứng không thay thế nghiệm thu DEV. Ca mã mới trong cột nghiệm thu nằm ở [kế hoạch kiểm thử](08_TESTING_PLAN.md), kết quả đã chạy ở [sổ bằng chứng](11_TESTING_RESULTS.md).

| Mã | Ưu tiên | Quyết định, module | Tiến độ | Gói và phụ thuộc | Nghiệm thu, ca hoặc bằng chứng | Rủi ro hoặc blocker |
| --- | --- | --- | --- | --- | --- | --- |
| FIX-01 | P0 | RP-01 · RP/POS; A03-04, A04-07 | IMPLEMENTED, TESTED ISOLATED | W10-RP01; W10-DEPLOY cho dữ liệu cũ | A01–E06, lịch sử không giảm tồn, hai loại chống trùng, khóa sau xác nhận | POS-007/008 chưa phân loại trên DEV. |
| FIX-02 | P0 | RC-01/04 · RC, RP; RP18, A03-06 | **PARTIAL** | W10-RC01/RC01B; Inventory chuẩn | RC01 fixture 13/11/2, đếm lại, tiến độ riêng; RC01B hiệu chỉnh xuất ghi thừa qua chứng từ gốc | Thất thoát đã xác minh **BLOCKED** do thiếu vị trí tổn thất và thẩm quyền ghi giảm tồn trung chuyển; đề xuất **DEFERRED** khỏi triển khai tuần 10. Hồ sơ DEV nằm ngoài phạm vi. |
| FIX-03 | P0 | RP-02 · RP/Inventory; A03-09, A04-D3 | IMPLEMENTED, TESTED ISOLATED | W10-CORE01; W10-DC/TEST hồi quy | CORE01 A–D; Min–Max riêng, loại trừ một lần, dự báo chuẩn giữ nguyên | Kiểm lại khi DC cách ly theo vị trí. |
| FIX-04 | P0 | RC-05, RP-02 · RC/Inventory; A03-09, A04-D3 | IMPLEMENTED, TESTED ISOLATED | W10-CORE01; W10-DC/TEST hồi quy | CORE01 E/I; tồn kệ đủ điều kiện, giữ chỗ, điều chuyển đến/đi và FEFO | Loại hàng cách ly DC khỏi nguồn sau liên thông. |
| FIX-05 | P0 | RP-03 · RP/RC/DW | **TESTED ISOLATED** | CORE01 kiểm lúc đặt; RP02 kiểm trước xuất và bàn giao | ORM, backorder 30/25/23, race, Chrome DW/NVT và upgrade | Chờ nghiệm thu. Tuyến nhập ghép nhiều nguồn không thể định danh riêng được chặn để đối chiếu. |
| FIX-06 | P0 | SEC-04 · Inventory, RP/RC/DC; A03-12, AUDIT-04 C | PARTIAL | W10-SEC | Có bộ lọc kho và chốt thao tác cho chứng từ, quant, điều chuyển, kiểm kê và báo cáo tồn. Kiểm kê NVT/DW dùng Inventory chuẩn. | Còn cần nghiệm thu toàn bộ lối đi Inventory chuẩn; quản lý NVT vẫn có thể điều chuyển nội bộ trong kho ngoài tuyến kệ/cách ly để phục vụ đối soát. |
| FIX-07 | P1 | SEC-03 · DC, tài khoản DW; A03-12, AUDIT-04 C | TESTED ISOLATED | W10-SEC; bảo toàn DC-023 | Chặn tài khoản kho tổng mở phiếu, dòng đếm, báo cáo và tệp Date Check khi vẫn còn nhóm Date Check. Tác giả và lịch sử fixture được giữ. | Chưa thay đổi nhóm trên tài khoản thật. |
| FIX-08 | P1 | SEC-01/04/05 · Purchase/POS/Product; A03-12, AUDIT-04 C | PARTIAL | W10-SEC | Backend GS25 chỉ cấp luồng POS CSV cho quản lý và chặn vai trò tác nghiệp sửa dữ liệu gốc sản phẩm. | Purchase/POS chuẩn chưa cài trong DB cách ly. Quyền hiệu lực của tài khoản thật chờ xác minh khi triển khai. |
| FIX-09 | P1 | DC-01/03, SEC-05 · DC/OdooBot | TESTED ISOLATED | W10-DC | ORM xác minh người phụ trách, liên kết phiếu và chống nhắc lịch trùng | Chờ nghiệm thu DEV. |
| FIX-10 | P1 | DC-02/04, SEC-04 · DC/Inventory | TESTED ISOLATED | W10-DC | Cùng tổng 10 nhưng lệch theo vị trí; giữ phiên bản và mã; đối soát stock move hoàn tất từ điều chuyển nội bộ hoặc Inventory Adjustment chuẩn | Chờ nghiệm thu DEV; rà ma trận quyền toàn hệ thống tại W10-SEC. |
| FIX-11 | P1 | RC-02, SEC-05 · RC/attachment/chatter | **TESTED ISOLATED** | W10-RC02, W10-SEC và W10-TEST | Kiểm HTTP sáu vai trò và ẩn danh cho video Receiving trước/sau chuyển hồ sơ và tệp Date Check. Hồi quy giữ quyền chứng từ nguồn, chặn token công khai và thông báo sai quyền. | Chờ nghiệm thu với tài khoản thật trên DEV. |
| FIX-12 | P1 | RP-02, RC-05 · RP/RC/POS | IMPLEMENTED, TESTED ISOLATED | W10-CORE01; W10-DC/TEST hồi quy | CORE01 A/F/G; FEFO cả có/không có kệ, hết hạn, thiếu HSD, cách ly và lượng chờ loại bỏ | Quy tắc mới của DC phải đi qua logic chung. |

Trạng thái FIX-02 chỉ chuyển sau khi xử lý và kiểm đủ cả hai nhánh. FIX-05 đã kiểm thử cách ly theo phạm vi DW – NVT và chờ nghiệm thu.

### Đối chiếu W10-TEST

| FIX | Trạng thái sau kiểm thử | Căn cứ |
| --- | --- | --- |
| FIX-01 | TESTED ISOLATED | Hồi quy đủ, tải lịch sử 1.000–50.000, chống trùng checksum và giao dịch không tăng/giảm tồn. POS-007/008 thật vẫn chờ phân loại. |
| FIX-02 | PARTIAL | INT-01 giữ đúng lượng trung chuyển. Race hiệu chỉnh xuất ghi thừa PASS. Nhánh xác nhận thất thoát vẫn BLOCKED về chính sách vị trí và thẩm quyền. |
| FIX-03 | TESTED ISOLATED | INT-01 kích hoạt Min–Max từ số bán và kiểm forecast sau QC. Hồi quy CORE01 qua reservation và cách ly. |
| FIX-04 | TESTED ISOLATED | Hồi quy quy tắc kệ, batch snapshot và RC9 200 định mức. |
| FIX-05 | TESTED ISOLATED | DW/OUT, NVT/IN, bàn giao đồng thời và các ca backorder. |
| FIX-06 | PARTIAL | Hồi quy kiểm kê, xuất dữ liệu, cấm ghi tồn trực tiếp và cấm vượt tuyến chứng từ. Còn nghiệm thu các lối đi Inventory chuẩn trên DEV. |
| FIX-07 | TESTED ISOLATED | DW kiêm nhóm Date Check bị chặn qua ORM, dashboard và URL tệp. Fixture DC-023 trong baseline diễn tập giữ nguyên. |
| FIX-08 | PARTIAL | Quyền model native xác minh trong bản có cài Purchase/POS. Inventory User có quyền đọc PO/POS chuẩn. Nhóm kiêm nhiệm mới cấp tạo tương ứng. POS CSV vẫn chỉ quản lý GS25. Nhóm hiệu lực trên tài khoản thật chờ nghiệm thu. |
| FIX-09 | TESTED ISOLATED | Hồi quy Date Check nhắc lịch, OdooBot, chống gửi lặp. |
| FIX-10 | TESTED ISOLATED | Kiểm đếm theo vị trí và giữ phiên bản/điều chỉnh chuẩn. INT-01 và race kiểm giữ chỗ trước khi cách ly. |
| FIX-11 | TESTED ISOLATED | Ma trận HTTP và hồi quy quyền chứng từ nguồn. |
| FIX-12 | TESTED ISOLATED | POS chỉ xuất từ kệ khi có cấu hình. Bộ hồi quy đủ và ca POS/kệ/Date Check trên PostgreSQL. |

### Đối chiếu sau triển khai DEV tuần 10

| Mục | Trạng thái | Bằng chứng và phần còn lại |
| --- | --- | --- |
| FIX-02 | PARTIAL, nhánh thất thoát BLOCKED | SL-00001 giữ nguyên trạng thái và fingerprint. Vị trí tổn thất và thẩm quyền ghi giảm tồn trung chuyển vẫn chờ quyết định nghiệp vụ. |
| FIX-06 | PARTIAL | Sáu tài khoản DEV đã được kiểm tra qua ORM. Quant NVT và DW tuân thủ phạm vi kho đã gán. Còn nghiệm thu các lối đi Inventory chuẩn và quyền thực thi. |
| FIX-07 | TESTED ISOLATED, smoke DEV giới hạn | Tài khoản kho tổng vẫn có nhóm Date Check User. Backend từ chối dashboard Date Check của tài khoản này. Còn nghiệm thu menu, phiếu và liên kết trực tiếp bằng Chrome. |
| FIX-08 | PARTIAL | Đã đối chiếu ACL hiệu lực của sáu tài khoản trên Inventory, Purchase và POS chuẩn. Còn nghiệm thu record rules, menu và thao tác thực tế theo vai trò. |
| FIX-11 | TESTED ISOLATED | DEV không có tệp Receiving gắn cờ video kiểm đếm hoặc minh chứng QC để chạy lại ca HTTP theo vai trò. Còn nghiệm thu liên kết tệp với tài khoản thật. |
| UX-STD | PARTIAL | Chrome có cửa sổ đã mở được trang đăng nhập DEV. Ca khôi phục focus sau khi đóng wizard cần phiên đăng nhập thật. |

### Bổ sung theo nghiệm thu dashboard DEV

| Mã | Trạng thái | Căn cứ |
| --- | --- | --- |
| DEV-RP-01 | FIXED SOURCE | Scoped window dùng cấu hình báo cáo gốc với domain động. Bản vá bỏ định danh điều hướng của action gốc để tránh phục hồi cửa sổ qua ID chỉ chứa domain mặc định. Chờ nghiệm thu bản vá trên DEV. |
| GS25-0007 | ĐÚNG NGHIỆP VỤ | 30 đơn vị còn vật lý tại NVT/Tồn kho, cả 30 thuộc lô GS25-SW-TEST-NL05 đã hết hạn. Tồn đủ điều kiện và khả dụng đều bằng 0. |

FIX-02, FIX-06, FIX-08, FIX-11 và UX-STD giữ nguyên trạng thái. Nhánh thất thoát vận chuyển của FIX-02 vẫn BLOCKED.

### Dashboard Refinement sau nâng cấp DEV

- DEV-RP-01 đã triển khai trên DEV. Chrome với tài khoản quản trị xác nhận kỳ 01–13/12/2026 giữ 5 dòng qua List, Pivot, tải lại và List, đồng thời menu trực tiếp giữ bộ lọc mặc định. Nghiệm thu thủ công DEV vẫn chờ người dùng.
- FIX-02, FIX-06, FIX-08 và UX-STD giữ PARTIAL. FIX-11 giữ TESTED ISOLATED. Nhánh ghi giảm thất thoát vận chuyển giữ BLOCKED.
