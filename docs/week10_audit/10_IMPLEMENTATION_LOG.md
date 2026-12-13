# Nhật ký triển khai

## 12/12/2026 · W10-INIT

| Hạng mục | Thực tế |
| --- | --- |
| Kiểm baseline | Xác nhận root đúng dự án, develop tại `7b196b054ac24cc05fed6d3dc0bd42b370c5151e`, upstream `origin/develop`, working tree sạch và ba manifest đúng phiên bản. |
| Nhánh | Tạo và chuyển sang `feature/week10-improvements` cục bộ từ đúng HEAD của develop. Không đặt upstream và không di chuyển đầu nhánh develop/main. |
| Tài liệu | Tạo 12 Markdown trong `docs/week10_audit/`. Tận dụng AUDIT-02/03/04 và ghi hướng AUDIT-05 được cung cấp. |
| Nguồn chờ | PENDING_SOURCE cho báo cáo gốc AUDIT-01. Chờ chi tiết AUDIT-05, gồm Date Check và phân quyền tổng thể. |
| Nghiệp vụ và triển khai | Không đổi code hoặc cấu hình. Không truy cập database, không chạy Cron/test/upgrade. Không commit hoặc push. |

## 12/12/2026 · W10-RP01

- Checkpoint W10-INIT `8e32aa2efa72c77554be97959b2e3ac2a9fb9ccf` chứa đúng 12 Markdown.
- `gs25_replenishment/__manifest__.py` tăng lên 19.0.11.0.0. `models/pos_sale_import.py` tách xác nhận lịch sử và ghi tồn, dùng chung định danh bán, khóa PostgreSQL, kiểm tra trạng thái và unique index, giữ nguyên phương thức tạo xuất kho.
- `views/pos_sale_import_views.xml` thêm chọn mục đích, nút theo trạng thái, bộ lọc và phân nhóm. Danh sách phiếu phân biệt dữ liệu chưa hoàn tất. Báo cáo List/Pivot dùng dữ liệu hợp lệ đã xác nhận và không cộng số lượng khác đơn vị.
- `migrations/19.0.11.0.0/pre-migration.py` phân loại phiếu tồn cũ dựa trên phiếu xuất kho đã hoàn tất, cùng công ty và kho. Phiếu chưa rõ mục đích chờ người dùng phân loại. Giữ mã, khóa dòng bán hàng, Sequence và chứng từ.
- `gs25_replenishment/tests/test_replenishment_flow.py` bổ sung kiểm thử phân loại, báo cáo, phân quyền và chống trùng. Hai fixture `gs25_receiving/tests/test_pos_shelf.py` và `gs25_receiving/tests/rc7_concurrency.py` khai báo mục đích ghi tồn để tiếp tục chạy luồng sản xuất hiện hành. Receiving không đổi mã chạy thực tế hoặc phiên bản.
- Nâng cấp và kiểm thử trên PostgreSQL cách ly. DEV và DEMO chưa triển khai. Source W10-RP01 chưa commit.

## 12/12/2026 · W10-CORE01

- Checkpoint W10-RP01 `eedb2274306790b44ee99519f5afc364e9cb54eb` gồm 13 file. W10-CORE01 giữ trên `feature/week10-improvements`.
- Replenishment 19.0.12.0.0 thêm `models/eligible_stock.py`, dùng phần chung trong `stock_orderpoint.py`, `replenishment_proposal.py` và `pos_sale_import.py`. View phiếu hiển thị thêm tồn đủ điều kiện và phần thiếu nguồn DW. Snapshot mới có cờ phân biệt với phiếu cũ.
- Receiving 19.0.16.0.0 mở rộng cùng phương thức trong `models/eligible_stock.py` cho vị trí cách ly, hàng trả, ngưỡng HSD và giới hạn lượng trước nhập bán. `shelf_replenishment.py`, `pos_shelf.py` và `shelf_views.xml` dùng tồn đủ điều kiện với cấu hình kệ hiện tại. Phụ thuộc Receiving → Replenishment giữ nguyên. Date Check chỉ được đọc qua quan hệ lô, công ty, trạng thái và số lượng hiện có.
- Viết ca mới về tồn DW, Min–Max, POS dự phòng, đủ điều kiện trên kệ, chênh lệch kiểm đếm/QC. Không làm lại phân quyền, dữ liệu lịch sử, báo cáo hoặc quy trình xuất DW của RP-03.
- Nâng cấp phối hợp trên fixture W10-RP01 sử dụng cơ chế tự đồng bộ schema Odoo. Không có migration dữ liệu thủ công, không tác động DEV hoặc DEMO.

## 12/12/2026 · W10-RC01

- Checkpoint W10-CORE01 `7e3f34ee22fa6909ade6ef299779eea19bebc202`. Receiving lên 19.0.17.0.0. Replenishment 19.0.12.0.0 và Date Check 19.0.10.0.0 giữ nguyên.
- `models/receiving_line.py`, `picking_exception.py`, `receiving_exception.py` phân biệt lượng DX chưa bàn giao với lượng thiếu theo chuyến và tách QC không đạt/chờ xác minh theo phân loại hiện hành.
- `models/stock_picking.py`, `exception_resolution.py`, `resolution_stock.py` và wizard hiện có dùng biên bản, phiên bản thao tác và số lượng theo từng nghĩa vụ. Giao bù không xử lý tồn trung chuyển gốc. Chỉ mở lại kiểm đếm đã chuyển DW bằng phương án xác minh sai sót đếm được quản lý thống nhất, trước ghi sổ.
- Nhân viên phụ trách chuẩn bị trả hàng và ghi kiểm tra lại. Quản lý xác nhận các chứng từ vật lý theo thẩm quyền hiện hành. Chuyến ngoại lệ lấy nguồn đủ điều kiện DW qua phần chung W10-CORE01. Các nguồn và chứng từ đã hoàn tất được giữ.
- Danh sách phương án có nút mở chi tiết rõ ràng, kiểm quyền đọc cả phương án và hồ sơ tại backend. Form hiện theo vai trò và trạng thái.
- Không đổi ACL/record rules. Phạm vi Inventory chung chuyển W10-SEC. Không tạo cách ghi sổ riêng cho mất hàng hoặc sửa chứng từ đã hoàn tất.

## 12/12/2026 · W10-CONSOLIDATE

- HEAD đầu đợt là CORE01 `7e3f34ee22fa6909ade6ef299779eea19bebc202`. Lưu riêng RC01 tại `4f89da2c4075304e29203af70165500bf90d7a41` trên `feature/week10-improvements`.
- Đối chiếu 12 tài liệu và source. Ghi 23 thiết kế đã duyệt, ma trận quyền mục tiêu, liên kết FIX/DATA/IMP/NEW, kế hoạch và ca nghiệm thu. Giữ FIX-02 và FIX-05 PARTIAL; FUTURE-01 DEFERRED; nguồn TO-BE và AUDIT-01 còn PENDING_SOURCE.
- Commit tổng hợp chỉ gồm tài liệu trong `docs/week10_audit/`. Dùng lại bằng chứng kiểm thử hiện có. DEV, DEMO và các tài khoản nằm ngoài phạm vi; W10-RC01B chờ đợt riêng.

## 12/12/2026 · W10-RC01B

- Receiving lên `19.0.18.0.0`, tái sử dụng phương án đối soát, phiên bản hồ sơ và wizard thực hiện. Replenishment và Date Check giữ nguyên source.
- Nhánh xuất ghi thừa tạo picking chuẩn từ trung chuyển về vị trí xuất gốc của DW. Picking và move liên kết chứng từ xuất bằng `return_id` và `origin_returned_move_id`. Tiến độ và lịch sử chỉ cập nhật khi Odoo đã ghi sổ đúng nguồn, lô và lượng.
- Giữ quyền nhóm hiện hành. Nhân viên DW có cả vai trò phản hồi Receiving và vai trò Kho tổng hiện có của Replenishment thực hiện chứng từ với quyền Inventory kế thừa. Quản lý NVT thống nhất phương án và đóng hồ sơ khi đủ điều kiện. Không thêm ACL, trạng thái hay menu.
- Giới hạn hiệu chỉnh ở tuyến có vị trí trả thuộc DW xác định, nguồn lô phân bổ rõ và tồn trung chuyển khả dụng. Các phân bổ nguồn không rõ, hàng có chủ sở hữu/kiện, hoặc chứng từ hiệu chỉnh còn mở phải được đối chiếu riêng. Chứng từ gốc hoàn tất và HSD giữ nguyên.
- Thất thoát đã xác minh tiếp tục **BLOCKED**; Scrap chỉ được khảo sát trên fixture, chính sách tiêu hủy hàng cách ly hiện tại không cấp thẩm quyền ghi giảm thất thoát trung chuyển. Chưa rõ nguyên nhân vẫn giữ nghĩa vụ mở.

## 12/12/2026 · W10-RP02

- Checkpoint RC01B `8258bf2e8bf9e4684fdaec346dae891a7faf8e3b`. Giữ FIX-02 PARTIAL; đề xuất đưa ghi giảm thất thoát ra khỏi phạm vi triển khai tuần 10.
- Replenishment `19.0.13.0.0`; Receiving `19.0.19.0.0`; Date Check giữ `19.0.10.0.0`. RP02 để working tree trên nhánh feature.
- Tiếp nhận, checklist, người kiểm, người bàn giao và Samsung SDS được ghi trên DW/OUT. Xác nhận xuất dùng chuyển kho chuẩn. Dòng thao tác kho giữ số lượng thực tế, lô và UoM. NVT tiếp tục kiểm đếm, QC và lưu kho độc lập.
- Kiểm FEFO lúc xác nhận từ cùng dịch vụ tồn CORE01, chỉ cộng lại lượng phiếu đang giữ khi đối chiếu khả dụng. Bản kiểm tra gắn với nội dung dòng soạn. Nếu lượng, lô, HSD hoặc tình trạng đủ điều kiện đổi, kiểm lại trước khi xuất.
- Backorder chuẩn và NVT/IN cho phần chưa gửi được liên kết riêng. NVT nhận được phần đã gửi ngay, thông báo một lần theo chuyến và quyền đọc. Chuyển giao bù của hồ sơ ngoại lệ, hiệu chỉnh xuất ghi thừa, tồn bán và ba bước Receiving tiếp tục dùng workflow đã có.

## 12/12/2026 · W10-RC02

- Checkpoint RP02 `de7d72df4bf692b81646fb390706fd481a8cfbb5`. Receiving lên `19.0.20.0.0`. RC02 để working tree trên nhánh feature.
- Danh sách kiểm đếm mở từ phiếu nhận dùng tìm kiếm, bộ lọc và chỉnh dòng chuẩn Odoo. Phiên bản hiện hành là bộ lọc mặc định. Chưa đếm và đã đếm nhận 0 vẫn hiển thị riêng.
- Tái sử dụng wizard tiếp nhận, `ir.attachment`, filestore và phục vụ tệp chuẩn Odoo. Sau khi gửi SL/KĐ, bằng chứng phù hợp thuộc hồ sơ để áp quyền DW sau khi chuyển. Phiếu và dòng nguồn giữ liên kết đến cùng attachment. Lịch sử xác nhận lưu ID tệp.
- QC giữ tổng ngoại lệ cũ để tương thích, bổ sung lượng chờ xác minh tường minh và phân bổ nguyên nhân theo nhóm. Di trú thay khóa duy nhất theo dòng nguồn/phiên bản để cho phép tách nhóm KĐ và chờ xác minh. Báo cáo dùng số phân loại mới khi có, áp quy tắc cũ cho lịch sử.
- Fixture 11/10 phân loại 7 đạt, 2 không đạt, 1 chờ xác minh. Có SL thiếu 1 và KĐ riêng theo nhóm. Nhập 7 vào tồn bán, 2 vào cách ly, giữ 1 vật lý chờ xác minh. Phần SL và phần chờ chưa đủ căn cứ vẫn nằm tại trung chuyển trên Odoo. FIX-02 và nhánh thất thoát giữ trạng thái RC01B.

## 12/12/2026 · W10-DC

- Checkpoint RC02 `770abcdaeee019dc2d19326dd344c59ad6579fb4`. Date Check `19.0.11.0.0`, Receiving `19.0.21.0.0`, Replenishment `19.0.14.0.0`. W10-DC giữ trong working tree.
- DC-A bổ sung lịch kiểm tra, lượt kiểm bình thường và snapshot từng vị trí. Đối soát dùng chứng từ chuẩn đã hoàn tất và giữ lịch sử phiên bản.
- DC-B tách quyết định của quản lý khỏi đề xuất và thực đếm. Nhân viên ghi nhận cách ly và tiến độ thực tế. Quản lý xác nhận chứng từ chuẩn trong phạm vi lô, công ty và vị trí.
- DC-C giữ các action báo cáo Date Check, bổ sung truy xuất nguồn RC/DC trong báo cáo cách ly, dùng lượng giữ đúng vị trí trong CORE01 và giữ cơ chế tương thích với phiếu cũ.

## 12/12/2026 · W10-SEC

- Checkpoint W10-DC `59939e10456b43c51f7929c5f929170bcf5cb0db`. Baseline gồm 187 ORM PASS, 5 kịch bản PostgreSQL PASS, 2 xác minh chứng từ chuẩn PASS, Chrome PASS và upgrade smoke. FIX-02 và FIX-11 giữ PARTIAL tại checkpoint.
- Phiên bản source của gói SEC là Replenishment `19.0.15.0.0`, Receiving `19.0.22.0.0` và Date Check `19.0.12.0.0`.
- W10-SEC đang nằm trong working tree. Sáu tài khoản kiểm thử là fixture. Bảng nhóm hiện trạng sử dụng chứng cứ AUDIT-04, không truy vấn hoặc đổi quyền tài khoản thật.

<details>
<summary>Danh sách file W10-SEC</summary>

- `custom_addons/gs25_date_check/__manifest__.py`
- `custom_addons/gs25_date_check/models/date_check_record.py`
- `custom_addons/gs25_date_check/models/inspection_execution.py`
- `custom_addons/gs25_date_check/models/weekly_inspection.py`
- `custom_addons/gs25_date_check/security/ir.model.access.csv`
- `custom_addons/gs25_date_check/security/security.xml`
- `custom_addons/gs25_date_check/views/date_check_report_views.xml`
- `custom_addons/gs25_date_check/views/views.xml`
- `custom_addons/gs25_receiving/__manifest__.py`
- `custom_addons/gs25_receiving/models/exception_resolution.py`
- `custom_addons/gs25_receiving/models/receiving_evidence.py`
- `custom_addons/gs25_receiving/models/receiving_exception.py`
- `custom_addons/gs25_receiving/models/resolution_stock.py`
- `custom_addons/gs25_receiving/models/stock_picking.py`
- `custom_addons/gs25_receiving/security/exception_security.xml`
- `custom_addons/gs25_receiving/security/ir.model.access.csv`
- `custom_addons/gs25_receiving/security/report_security.xml`
- `custom_addons/gs25_receiving/security/security.xml`
- `custom_addons/gs25_receiving/tests/__init__.py`
- `custom_addons/gs25_receiving/tests/test_receiving.py`
- `custom_addons/gs25_receiving/tests/test_receiving_reporting.py`
- `custom_addons/gs25_receiving/tests/test_week10_security.py`
- `custom_addons/gs25_receiving/views/receiving_report_views.xml`
- `custom_addons/gs25_receiving/views/receiving_views.xml`
- `custom_addons/gs25_replenishment/__manifest__.py`
- `custom_addons/gs25_replenishment/models/__init__.py`
- `custom_addons/gs25_replenishment/models/access_scope.py`
- `custom_addons/gs25_replenishment/models/document_access.py`
- `custom_addons/gs25_replenishment/models/models.py`
- `custom_addons/gs25_replenishment/models/pos_sale_import.py`
- `custom_addons/gs25_replenishment/models/stock_orderpoint.py`
- `custom_addons/gs25_replenishment/security/access_scope.xml`
- `custom_addons/gs25_replenishment/security/ir.model.access.csv`
- `custom_addons/gs25_replenishment/security/security.xml`
- `custom_addons/gs25_replenishment/tests/test_replenishment_flow.py`
- `custom_addons/gs25_replenishment/views/pos_sale_import_views.xml`
- `docs/week10_audit/04_SECURITY_INTEGRATION_AUDIT.md`
- `docs/week10_audit/05_BUSINESS_DECISIONS.md`
- `docs/week10_audit/07_IMPLEMENTATION_PLAN.md`
- `docs/week10_audit/09_BUG_FIX_REGISTER.md`
- `docs/week10_audit/10_IMPLEMENTATION_LOG.md`
- `docs/week10_audit/11_TESTING_RESULTS.md`

</details>

## 12/12/2026 · W10-UX

- Checkpoint W10-SEC `b8d218195b99419a2fbf45611c110c08e4dbd318`. Baseline 191 ORM PASS, Chrome và JSON-RPC PASS với sáu tài khoản fixture, upgrade smoke PASS. FIX-07 giữ TESTED ISOLATED. FIX-06, FIX-08, FIX-11 giữ PARTIAL.
- Replenishment `19.0.16.0.0`. POS hiển thị hệ quả của mục đích đã chọn trước khi xác nhận. Dòng DX làm rõ tồn khả dụng NVT, nguồn DW và thiếu nguồn. Phiếu đã đặt hàng hướng dẫn đối chiếu lượng thực xuất/thực nhận theo chứng từ. Tab bàn giao phân biệt bước checklist với bước xác nhận xuất.
- Receiving `19.0.23.0.0`. Mở rộng cột sản phẩm và lô ở danh sách đếm, phân biệt thực xuất với thực đếm, nhóm lại hộp thoại xem trước theo số lượng và vị trí. Chuẩn hóa tên hiển thị các báo cáo hiện có theo UX-RPT-03.
- Date Check `19.0.13.0.0`. Hiển thị đơn vị tính của lượng đếm, cảnh báo lô hết hạn và phần cách ly chưa ghi sổ. Nút khai cách ly chỉ xuất hiện sau khi đã đếm đủ vị trí. Nhãn lịch sử và tham chiếu phiếu trên wizard rõ hơn. Điều kiện backend và luồng legacy tiếp tục áp dụng.
- Baseline đã có tìm mã/tên/barcode và chọn nhiều dòng DX, phân luồng POS, quy trình bàn giao, kiểm đếm theo phiên bản, video, QC, bố cục chi tiết phương án và các mốc xử lý ngoại lệ, cùng lịch và lịch sử Date Check. Đợt này tái sử dụng các màn hình đó. Chuẩn hóa báo cáo chỉ sửa nhãn của dữ liệu hiện có.

| Phạm vi | File thay đổi |
| --- | --- |
| `custom_addons/gs25_replenishment/` | `__manifest__.py`, `views/pos_sale_import_views.xml`, `views/replenishment_proposal_views.xml`, `views/stock_picking_views.xml` |
| `custom_addons/gs25_receiving/` | `__manifest__.py`, `models/shelf_stock.py`, `views/receiving_views.xml`, `views/receiving_report_views.xml`, `wizard/shelf_preview_views.xml` |
| `custom_addons/gs25_date_check/` | `__manifest__.py`, `models/weekly_inspection.py`, `views/weekly_inspection_views.xml` |
| `docs/week10_audit/` | `05_BUSINESS_DECISIONS.md`, `07_IMPLEMENTATION_PLAN.md`, `08_TESTING_PLAN.md`, `10_IMPLEMENTATION_LOG.md`, `11_TESTING_RESULTS.md` |

W10-UX để trong working tree trên `feature/week10-improvements` để nghiệm thu. Hai tài liệu ERD có sẵn nằm ngoài phạm vi thay đổi. FIX-02 về thất thoát vận chuyển tiếp tục BLOCKED. Chi tiết nâng cấp, hồi quy, phân quyền và Chrome nằm trong [kết quả kiểm thử](11_TESTING_RESULTS.md#w10-ux).

### 12/12/2026 · W10-UX-CLOSEOUT

- Rà toàn bộ 16 file W10-UX trước closeout theo checkpoint W10-SEC. Giữ ba bản manifest, XML ID, luồng nghiệp vụ, quyền và nguồn báo cáo. Thêm `models/shelf_stock.py` vào phạm vi vì dòng FEFO của wizard dùng định dạng số `%g`. Dùng formatter Odoo theo locale tài khoản và độ chính xác `Product Unit`, cùng độ chính xác với trường Số lượng đề xuất chuyển. Dữ liệu phân bổ và phép tính FEFO giữ nguyên.
- Trong view phiếu Date Check, đổi nhãn Barcode và Tổng tồn snapshot thành Mã vạch và Tổng tồn lúc chụp. Ngày giờ tiếp tục dùng widget ngày giờ chuẩn theo locale và múi giờ tài khoản.
- Nâng cấp cách ly hai Add-on có thay đổi closeout và chạy lại các ca liên quan. Registry nạp thành công, 16/16 ca ORM đạt. Các phiên bản giữ nguyên vì gói W10-UX đang chờ nghiệm thu. [Bảng kiểm thử closeout](11_TESTING_RESULTS.md#w10-ux-closeout)

## 12/12/2026 · W10-REPORT

- Checkpoint W10-UX `80a7c36785b7361eaa00011822192bfc95625794`. UX-STD giữ PARTIAL và chuyển xác minh khôi phục focus sang nghiệm thu DEV. Hai tài liệu ERD sẵn có nằm ngoài scope.
- Replenishment `19.0.17.0.0`, Receiving `19.0.24.0.0` và Date Check `19.0.14.0.0`. Cả ba dùng thành phần kỹ thuật `gs25_dashboard` `19.0.1.0.0` để chia sẻ giao diện OWL và các helper ORM. Thành phần này không có menu, bảng dữ liệu hoặc ACL mới. Receiving giữ dependency nghiệp vụ hiện hữu trên Replenishment. Date Check tiếp tục cài được độc lập với hai Add-on nghiệp vụ còn lại.
- Dashboard đọc theo công ty đang chọn và quyền hiệu lực trên từng nguồn. Kỳ ngày là hai đầu mút nhập liệu theo múi giờ tài khoản, đầu cuối quy đổi UTC để lọc Datetime. Các chỉ số tồn, tình trạng lịch và ngoại lệ là snapshot. Số lượng hiển thị theo sản phẩm và UoM. Ngày kỳ hiển thị DD/MM/YYYY.
- Quyền mở dữ liệu dashboard gồm quản lý Add-on tương ứng và quản trị có quyền nguồn. Vai trò DW bị chặn ở RPC, kể cả khi kiêm nhóm quản lý. Các liên kết List/Pivot/Graph tiếp tục đi qua ACL và record rules của dữ liệu nguồn. Date Check chỉ có liên kết nguồn cách ly Receiving khi tài khoản có quyền đọc báo cáo đó.
- Khi đo snapshot kệ trên 200 định mức, nguồn đọc theo từng dòng tạo nhiều truy vấn lặp. Phần đọc báo cáo nay chuẩn bị tồn và các dịch chuyển chờ theo từng cấu hình kệ, rồi chạy lại cùng phép tính cho từng sản phẩm. Nghiệp vụ xác nhận vẫn dùng snapshot dưới khóa. Bổ sung ca đối chiếu hai cách đọc với hai sản phẩm và một phiếu đang chuyển.

| Dashboard | Mục và nguồn | Truy xuất chi tiết |
| --- | --- | --- |
| Replenishment | **Tổng quan** đếm DX theo trạng thái và dòng POS `done` đã ghi xuất hoặc xác nhận lịch sử. **Nhu cầu** dùng bộ ứng viên CORE01 hiện tại, gồm tồn vật lý, tồn đủ điều kiện, dự báo, đề xuất, nguồn DW và thiếu nguồn. **Cung ứng** dùng tiến độ DW, mốc bàn giao, NVT/IN hoàn tất, số lượng DX đề xuất/duyệt/đặt và move Done theo sản phẩm, UoM. | Báo cáo POS, báo cáo dòng DX, định mức nguồn, danh sách chứng từ kho liên kết DX. Hai lối tắt vào Nhu cầu và Cung ứng mở mục tương ứng. Bảng xem trước có giới hạn ghi tại tiêu đề. |
| Receiving | **Tiếp nhận hàng** đếm phiếu và ngoại lệ từ báo cáo receipt, kèm chi tiết kiểm đếm hiện hành. **Chất lượng hàng nhập** đếm dòng QC hiện hành theo nhóm kết quả, tỷ lệ dùng SQL View tháng trọn theo kho, sản phẩm và UoM. **Xử lý ngoại lệ** đếm hồ sơ phân biệt và quá hạn, cùng dòng tồn cách ly. **Bổ sung lên kệ** dùng các trường live của định mức và lịch sử picking Done. | Tám báo cáo sẵn có. KPI hồ sơ đếm hồ sơ phân biệt, danh sách ngoại lệ chi tiết vẫn hiển thị từng dòng nghĩa vụ. QC có thể thuộc nhiều nhóm kết quả. |
| Date Check | **Hạn sử dụng** đếm lô còn tồn bán từ quant người dùng được đọc và phân loại HSD chuẩn hiện có. **Xử lý hàng hóa** dùng thời điểm xử lý cho Done, ngày kiểm tra cho Approved, phương án cuối cùng. **Lịch kiểm tra** dùng lịch định kỳ đang hiệu lực và lô đang theo dõi còn tồn. **Hàng cách ly** dùng phạm vi vị trí cách ly Receiving, tách số lô hết hạn. | Ba báo cáo đã có, Calendar lịch định kỳ, danh sách lô và nguồn hồ sơ cách ly khi có quyền. |

| Phạm vi | File |
| --- | --- |
| `custom_addons/gs25_dashboard/` | `__init__.py`, `__manifest__.py`, `dashboard.py`, `static/src/dashboard.js`, `static/src/dashboard.xml`, `static/src/dashboard.scss` |
| Mỗi Add-on nghiệp vụ | `__manifest__.py`, `models/__init__.py`, `models/dashboard.py`, `views/dashboard_views.xml` |
| Receiving · đọc kệ và hồi quy | `models/shelf_replenishment.py`, `tests/test_receiving_shelf.py` |
| `docs/week10_audit/` | `05_BUSINESS_DECISIONS.md`, `10_IMPLEMENTATION_LOG.md`, `11_TESTING_RESULTS.md` |

Khi có phê duyệt triển khai, thêm `gs25_dashboard` vào addons path. Cài dependency và cập nhật ba Add-on bằng một tiến trình CLI trong cửa sổ bảo trì. Lệnh tương ứng đã dùng trên bản cách ly là `-i gs25_dashboard -u gs25_replenishment,gs25_receiving,gs25_date_check --no-http --max-cron-threads=0 --stop-after-init`.

## 13/12/2026 · W10-TEST

- Checkpoint W10-REPORT `db1ef58a76937266024a5eb0a95cf79f5a6ae5ce`, gồm đúng 23 file. Đối chiếu SHA-256 của 157 file Python, XML, CSV, JS và SCSS cho bốn Add-on trong container sau chuẩn hóa xuống dòng. Trùng source tại checkout.
- Giữ phiên bản Replenishment `19.0.17.0.0`, Receiving `19.0.24.0.0`, Date Check `19.0.14.0.0`, Dashboard `19.0.1.0.0`. W10-TEST sửa tài liệu và kịch bản thử ngoài repository. Source nghiệp vụ và cấu hình giữ nguyên.
- Môi trường dùng Odoo/PostgreSQL cách ly. `gs25_w10_rp01_week7` chạy hồi quy, INT-01, concurrency, tải POS và Chrome. `gs25_w10_test_upgrade` diễn tập từ source 7b196b0, `gs25_w10_test_restore` nhận bản phục hồi trước nâng cấp và `gs25_w10_test_native_acl` kiểm quyền Purchase/POS chuẩn. DEV/DEMO không được sử dụng. [Bảng kết quả](11_TESTING_RESULTS.md#w10-test)
- Ghi nhận giới hạn POS 20.000 dòng/tệp. Ca tải 50.000 dòng dùng ba tệp hợp lệ sau khi xác minh tệp vượt giới hạn bị từ chối. Khi nghiệm thu, dùng hướng dẫn chia tệp.

### Đánh giá W10-DEPLOY

**CONDITIONAL GO.** Điều kiện đã đạt trên bản cách ly gồm registry, assets, luồng liên Add-on, kiểm quyền, bảo toàn fixture legacy và khôi phục từ backup database + filestore. FIX-02 nhánh thất thoát vận chuyển giữ blocker đã duyệt và nằm ngoài phạm vi triển khai. FIX-06 và FIX-08 còn nghiệm thu quyền hiệu lực trên tài khoản thật. UX-STD giữ PARTIAL. Chưa mở cửa sổ triển khai DEV.

1. Trước khi triển khai, xác nhận cửa sổ bảo trì, phiên bản đang chạy, hash source chứa đủ bốn Add-on, image, addons path và dependency. Đóng phiên ghi và dừng riêng Odoo. Backup DB và filestore cùng mốc, giữ source/image và cấu hình tương ứng. Kiểm định dạng dump, đối chiếu checksum, kiểm đường dẫn filestore và ghi baseline chứng từ, Sequence, tồn và quyền.
2. Cho tiến trình CLI duy nhất nạp source đích. Cài mới `gs25_dashboard` và cập nhật đồng thời bằng `-i gs25_dashboard -u gs25_replenishment,gs25_receiving,gs25_date_check --no-http --max-cron-threads=0 --stop-after-init`. Odoo nạp registry theo dependency. Receiving vẫn phụ thuộc Replenishment, Date Check độc lập với hai Add-on nghiệp vụ kia.
3. Khi registry hoặc hậu kiểm thất bại, giữ Odoo trong bảo trì. Khôi phục DB và filestore cùng mốc, nạp source/image/cấu hình cũ và đối chiếu registry, tệp, fingerprint, HTTP cùng trạng thái Cron trước khi mở lại. Đã thử khôi phục sang database cách ly, chưa thử trên DEV.
4. Nghiệm thu DEV khi được duyệt. Kiểm phiên bản, registry, assets và dashboard bằng quản lý/nhân viên/DW/Admin. Đối chiếu KPI và drill-down, trật tự focus sau Escape, mở URL minh chứng đúng người, đổi công ty nếu có tài khoản kiêm nhiệm và kiểm các nhóm Inventory/Purchase/POS thực tế. Xác minh mã, lịch sử legacy, lô/HSD, chứng từ, Sequence, Min–Max, định mức kệ và trạng thái Cron. Chỉ quan sát nghiệp vụ có sẵn trong smoke. Mọi thao tác ghi cần ca nghiệm thu được phê duyệt.

File cập nhật trong W10-TEST gồm `09_BUG_FIX_REGISTER.md`, `10_IMPLEMENTATION_LOG.md` và `11_TESTING_RESULTS.md`. Dừng để duyệt trước khi stage hoặc commit W10-TEST.

### W10-DEPLOY thực tế trên DEV

- Ngày 13/12/2026, giờ Việt Nam. Bắt đầu bảo trì lúc 01:19:30, HTTP và màn hình đăng nhập mở lại lúc 01:25:15. Checkpoint `022cea174646da00f3b0ce6c0576ad56c6914921`, nhánh `feature/week10-improvements`. Đối chiếu đủ 159 file source đang mount và đúng image trước khi dừng riêng Odoo.
- Backup DEV `w10-20261213-011926` lưu trong thư mục GS25-Backups hạn chế quyền trên máy triển khai. Gồm dump PostgreSQL, filestore, source tuần 7 và tuần 10, cấu hình, image Odoo/PostgreSQL và SHA-256. Ba lần kiểm tra sau khi dừng Odoo đều không thấy kết nối client vào DEV ngoài phiên kiểm tra.
- Restore chính bộ backup vừa tạo trên PostgreSQL, mạng nội bộ và volume cách ly. Registry tuần 7 nạp thành công, 37/37 fingerprint khớp và 1.732 tệp đính kèm khớp checksum. PostgreSQL cách ly được dừng sau khi xác minh, tài nguyên và backup được giữ lại.
- Một CLI với HTTP và Cron tắt đã cài Dashboard và nâng cấp phối hợp ba Add-on, exit code 0, registry nạp thành công. Phiên bản DEV hiện tại gồm Replenishment `19.0.17.0.0`, Receiving `19.0.24.0.0`, Date Check `19.0.14.0.0`, Dashboard `19.0.1.0.0`. 37/37 fingerprint khớp trước/sau nâng cấp. Không cần rollback.
- Sau smoke trên loopback với Cron tắt, đã mở lại Odoo chính. Giữ #22 và #27 bật, #23–26 tắt. Không chạy Cron thủ công, không tạo giao dịch kiểm thử trên DEV và không thao tác DEMO. [Kết quả smoke DEV](11_TESTING_RESULTS.md#w10-deploy--smoke-dev).

## W10-REPORT · Tinh chỉnh sau nghiệm thu DEV

Checkpoint nguồn `022cea174646da00f3b0ce6c0576ad56c6914921`. Làm việc trong worktree và nhánh `feature/week10-report-refinement` để checkout đang mount trên DEV giữ nguyên. Đối chiếu action, XML ID, view được gắn, bộ lọc và nhóm mặc định ở bản tuần 7 `7b196b0`, trước W10-REPORT `80a7c36` và sau W10-REPORT `db1ef58`. Các action cũ vẫn giữ thiết kế trước đó.

| Báo cáo | Trước W10-REPORT | Sau W10-REPORT và bản tinh chỉnh |
| --- | --- | --- |
| Replenishment · Phân tích đề xuất | List, Pivot | List, Pivot |
| Replenishment · Phân tích bán hàng | Pivot, List | Pivot, List |
| Replenishment · Mức tồn kho tối thiểu | List | List |
| Replenishment · Tiến độ cung ứng | Dashboard bổ sung điểm mở List chứng từ trong W10-REPORT | Dashboard và List chứng từ giữ nguyên |
| Receiving · Tiếp nhận | List, Pivot, Graph | List, Pivot, Graph |
| Receiving · Sai lệch số lượng | List | List |
| Receiving · Chất lượng hàng nhập | List | List |
| Receiving · Tỷ lệ đạt chất lượng | List | List |
| Receiving · Ngoại lệ | List | List |
| Receiving · Tồn cách ly | List | List |
| Receiving · Nhu cầu lên kệ | List, Form | List, Form |
| Receiving · Lịch sử lên kệ | List | List |
| Date Check · Tình trạng HSD | List | List |
| Date Check · Kết quả xử lý | List, Pivot, Graph | List, Pivot, Graph |
| Date Check · Theo dõi kiểm tra lại | List | List |
| Date Check · Lịch định kỳ | List, Calendar, Form ở bản trước W10-REPORT | Bảo toàn action gốc, liên kết dashboard mở Calendar trước |

Phân tích đề xuất và bán hàng có List/Pivot. QC và tỷ lệ QC có List. Bản tinh chỉnh giữ các action này và không thêm Graph hoặc measure khi chưa có mẫu số và đơn vị phù hợp. Báo cáo tỷ lệ tiếp tục tách theo tháng trọn, kho, sản phẩm và đơn vị tính.

| Add-on | Tab | Thay đổi |
| --- | --- | --- |
| Replenishment | Tổng quan | Doughnut trạng thái phiếu, cơ cấu dòng POS theo mục đích, biểu đồ đường dòng bán hợp lệ theo kỳ. |
| Replenishment | Nhu cầu | Biểu đồ số định mức cần bổ sung và thiếu nguồn DW. Giữ bảng chi tiết tồn, dự báo và nguồn, tối đa 50 dòng. |
| Replenishment | Cung ứng | Cơ cấu tiến độ xuất DW. Gộp lượng đề xuất, duyệt và đặt theo sản phẩm, tối đa 30 sản phẩm. Bàn giao DW và nhập NVT giữ bảng và mốc riêng. |
| Receiving | Tiếp nhận | Cơ cấu trạng thái; cột so sánh số phiếu có sai lệch và có hàng không đạt hoặc chờ xác minh. |
| Receiving | Chất lượng | Cột theo kết quả QC có thể giao nhau. Báo dòng thiếu mẫu số, tiếp tục dùng tỷ lệ có trọng số trên mẫu đủ. |
| Receiving | Ngoại lệ | Cơ cấu trạng thái và KPI quá hạn riêng; giữ liên kết hồ sơ và tồn cách ly. |
| Receiving | Lên kệ | Cột so sánh các điều kiện có thể giao nhau. KPI phiếu hoàn tất tiếp tục lấy theo kỳ. |
| Date Check | Hạn sử dụng | Doughnut, số và phần trăm từng nhóm, danh sách ưu tiên tối đa 20 lô và liên kết chi tiết. |
| Date Check | Xử lý | Cơ cấu phương án cuối, biểu đồ đường theo ngày xử lý hoặc nhóm tuần/tháng, giữ các view hiện có. |
| Date Check | Lịch | Lịch quá hạn, hôm nay, sắp đến và lô kiểm lại. Liên kết Calendar và thông báo phù hợp khi trống. |
| Date Check | Cách ly | Tối đa 30 nhóm lô/vị trí có tồn. Hồ sơ nguồn chỉ hiển thị khi báo cáo Receiving đọc được bằng quyền người dùng. |

Dashboard dùng Chart.js từ bundle Odoo, bố cục tự xuống hàng, số và đơn vị rõ ràng, legend có thao tác bàn phím và giữ các liên kết nếu thư viện biểu đồ tải lỗi. Không dùng CDN. Tăng bản vá Dashboard `19.0.1.0.1`, Replenishment `19.0.17.0.1`, Receiving `19.0.24.0.1` và Date Check `19.0.14.0.1`.

Tài khoản quản trị kỹ thuật thiếu quyền đọc cấu hình kệ hoặc lịch Date Check sẽ thấy giải thích trong tab. Dữ liệu và liên kết được bảo vệ theo quyền model hiện hành.

### 13/12/2026 · W10-DEPLOY Dashboard Refinement

- Bắt đầu bảo trì lúc 07:57:55 giờ Việt Nam. Checkpoint tài liệu lần triển khai trước `43747a52e1e5025f9e34070d24239ca5d6c86893`. Merge vào `feature/week10-improvements` tại `eb7a239470f94b112eb8a2bb9269a160ce0ec942`, giữ lịch sử `59f79f2` và `508ec53`. Xung đột chỉ ở ba tài liệu audit có nội dung bổ sung cuối tệp. Đã giữ cả hai phần nội dung, xác minh 159 file source đang mount khớp bản đã kiểm thử và hai tệp ERD giữ nguyên SHA-256.
- Backup DEV `dashboard-refinement-20261213-075755` ngoài repository. Dump 10.695.060 byte, filestore 43.155.427 byte, image 921.135.104 byte. Lưu source và cấu hình cùng mốc, đủ 13 checksum SHA-256. Restore cách ly nạp registry của bản cũ, khớp 41/41 fingerprint và đọc 1.732 tệp đính kèm, 0 thiếu và 0 lệch checksum.
- Một CLI với HTTP/Cron tắt nâng cấp phối hợp Dashboard `19.0.1.0.2`, Replenishment `19.0.17.0.2`, Receiving `19.0.24.0.2` và Date Check `19.0.14.0.2`. Exit 0, registry nạp, bốn module installed và 41/41 fingerprint khớp trước/sau. Không thay đổi quyền, thông tin xác thực hoặc dữ liệu nghiệp vụ. Không rollback.
- Kết thúc bảo trì lúc 08:04:03 giờ Việt Nam. Chrome DEV và ORM smoke đạt trước khi mở Odoo chính. HTTP health và trang đăng nhập trả 200. Không restart PostgreSQL, không truy cập DEMO, không push hoặc merge vào develop/main. [Kết quả smoke](11_TESTING_RESULTS.md#w10-deploy--smoke-dashboard-refinement-trên-dev)

### DEV-RP-01 và phần bổ sung sau nghiệm thu

- Scope drill-down được giữ trong window action động cùng domain, views và search view. Bỏ `id`, `path` và `xml_id` của bản ghi action gốc. Odoo 19 dùng các định danh này để phục hồi action từ URL và có thể gọi `/web/action/load` khi action tạm không còn. Menu báo cáo chuẩn, XML ID, bộ lọc và các chế độ xem giữ nguyên.
- Hai lối vào Replenishment “Nhu cầu đặt bổ sung” và “Theo dõi tiến độ cung ứng” là client action đặt sẵn tab `need` và `supply`. Cả hai được thêm cùng W10-REPORT, không thay thế báo cáo độc lập. Giữ nguyên.
- Bổ sung cơ cấu thiếu/đủ nguồn chỉ trên nhóm định mức cần bổ sung, biểu đồ thiếu nguồn tối đa 5 sản phẩm mỗi đơn vị, và cột nhóm đề xuất–duyệt–đặt tách theo đơn vị. Tối đa 4 đơn vị cho phần biểu đồ chi tiết. Bàn giao và nhập giữ nguồn, kỳ và đơn vị riêng. Chỉ số POS ghi rõ đơn vị là dòng CSV hợp lệ.
- Receiving thêm biểu đồ tỷ lệ đọc trực tiếp từng nhóm tháng/kho/sản phẩm/đơn vị từ SQL View hiện có, không lấy trung bình các tỷ lệ. Danh sách quá hạn ưu tiên hồ sơ duy nhất, hiện tối đa 12 và giữ liên kết theo quyền. Báo cáo List ở cả ba Add-on có độ rộng ưu tiên cho cột sản phẩm hoặc lô.
- Tăng phiên bản Dashboard `19.0.1.0.2`, Replenishment `19.0.17.0.2`, Receiving `19.0.24.0.2` và Date Check `19.0.14.0.2`. Tiếp tục trên nhánh tinh chỉnh để không đổi checkout đang mount trên DEV hoặc ghi đè tài liệu W10-DEPLOY chưa commit.

### 13/12/2026 · W10-REPORT Final UX Polish

- Chốt bằng chứng người dùng kiểm trực quan 11/11 tab trên DEV. 9 tab đạt, Lịch kiểm tra và Hàng cách ly đạt empty state; trường hợp có dữ liệu trên DEV vẫn PARTIAL. Người dùng xác nhận DEV-RP-01 giữ 5 dòng qua List/Pivot/tải lại/List.
- Baseline triển khai `eb7a239470f94b112eb8a2bb9269a160ce0ec942`. Cả 159 file source đang mount khớp baseline. Tiếp tục tinh chỉnh trong worktree `feature/week10-report-refinement` đã fast-forward đến baseline để giữ nguyên checkout đang được DEV sử dụng, ba tài liệu W10-DEPLOY chưa commit và hai tài liệu ERD ngoài phạm vi.
- DASH-UX-01/03 tách trục đếm số nguyên, trục lượng hàng thập phân và trục phần trăm 0–100%. DASH-UX-02/05 gán theo ngữ nghĩa trạng thái. Tiếp nhận hoàn tất dùng xanh lá, QC dùng teal, dòng chưa phân loại dùng xám. DASH-UX-04 ưu tiên mã và tên gọn cho biểu đồ ngang, giữ tên đầy đủ trong tooltip/chi tiết.
- DASH-UX-06 mô tả kỳ KPI và tháng trọn QC theo múi giờ Việt Nam. Drill-down tỷ lệ tiếp tục dùng cùng domain tháng của SQL View. Không thay đổi mẫu số hoặc chính sách dữ liệu legacy. DASH-UX-07 giảm kích thước Doughnut và giữ layout 11 tab. DASH-UX-08 dùng badge HSD, giữ thứ tự và giới hạn 20 lô ưu tiên.
- Tăng bản vá Dashboard `19.0.1.0.3`, Replenishment `19.0.17.0.3`, Receiving `19.0.24.0.3`, Date Check `19.0.14.0.3`. Chưa triển khai DEV/DEMO. FIX-02, FIX-06, FIX-08 và UX-STD giữ PARTIAL. FIX-11 giữ TESTED ISOLATED, nhánh thất thoát vận chuyển giữ BLOCKED.

### 13/12/2026 · W10-REPORT Final DEV Deployment

- Tích hợp `18557800ccb671637f24c94a09788e763005f225` vào `feature/week10-improvements` tại `6ff49c10aedb22fffa91a7a5a62295de8ede56b8`. Giữ checkpoint DEV `eb7a239470f94b112eb8a2bb9269a160ce0ec942` trong lịch sử. Commit riêng `349e9a381951ac2f997d0a0b9385a71a583e9dc0` bảo toàn ba tài liệu W10-DEPLOY. Xử lý xung đột phần bổ sung của testing results bằng cách giữ cả hai phần. SHA-256 của hai tệp ERD giữ nguyên. 159 file Add-on đang mount khớp source bản vá.
- Bắt đầu bảo trì lúc 08:49:27 giờ Việt Nam. Backup `dashboard-final-20261213-084927` ngoài Git gồm dump 10.689.505 byte, filestore 41.625.318 byte, cấu hình, image và source trước/sau. 13 checksum hợp lệ, restore cách ly nạp registry .0.2 và đọc được 1.732 tệp. Không dừng PostgreSQL dùng chung.
- Nâng cấp phối hợp bốn Add-on trên `gs25_mis_dev` trong một CLI với HTTP và Cron tắt. Exit 0, registry nạp, Dashboard `19.0.1.0.3`, Replenishment `19.0.17.0.3`, Receiving `19.0.24.0.3`, Date Check `19.0.14.0.3` đều installed. 43/43 fingerprint khớp trước/sau, gồm chứng từ, tồn kho, lô, bộ đếm, quyền, các lịch Cron và cờ neutralization. Không tạo fixture trên DEV.
- Kết thúc bảo trì lúc 08:56:25 giờ Việt Nam. Smoke ORM, 11 tab Chrome, các drill-down và DEV-RP-01 đạt trước khi mở lại Odoo chính. HTTP health và login trả 200. PostgreSQL không restart. Không truy cập DEMO, không push, không merge develop/main.

### 13/12/2026 · W10-TEST Consolidated Regression & Final Acceptance

- Chốt bằng chứng triển khai Dashboard .0.3 trong commit tài liệu `bf8a7ce4d19f9cd0e74cfbe6c7dabbd56b922604`. Checkpoint source DEV giữ `6ff49c10aedb22fffa91a7a5a62295de8ede56b8`. Hai tài liệu ERD giữ nguyên.
- Đối chiếu checkpoint W10-TEST với DEV .0.3. Dùng lại ma trận hồi quy lõi, chạy lại 15 ca ORM mục tiêu, kiểm tải 50.000 dòng POS lịch sử và báo cáo theo thời gian trên cách ly. Đối chiếu quyền bằng ORM chỉ đọc cho sáu tài khoản DEV và kiểm lại 43/43 fingerprint đã lưu lúc triển khai.
- Chrome có cửa sổ trên cách ly tái hiện focus rơi về `BODY` sau Escape trên wizard bổ sung lên kệ. Giữ UX-STD PARTIAL. FIX-02, FIX-06, FIX-08 và FIX-11 giữ trạng thái cũ theo bằng chứng. Không thay đổi source, dữ liệu DEV, cấu hình Cron hoặc neutralization. Không truy cập DEMO.
- Lưu ma trận, trạng thái và các bước còn lại tại [12_W10_CONSOLIDATED_ACCEPTANCE.md](12_W10_CONSOLIDATED_ACCEPTANCE.md). DEV đang vận hành bản .0.3. Chưa chốt nghiệm thu tổng thể.
