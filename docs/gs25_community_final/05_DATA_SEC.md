# DATA-01 và SEC-01 · ERD và phân quyền

## DATA-01 · ERD nghiệp vụ

Các sơ đồ hiển thị khóa nghiệp vụ và quan hệ chính. Odoo ORM gán PK `id` cho model persistent. Mũi tên luồng cung ứng suy từ graph stock move, không biểu diễn một khóa FK trực tiếp DW/OUT → NVT/IN. Bảng nối có thể do ORM sinh, còn bảng wizard lưu tạm và báo cáo `_auto=False` là nguồn đọc. [DATA-02 · Từ điển đủ các trường khai báo](DATA_02_TU_DIEN_TRUONG.md)

### Bổ sung và bán hàng

```mermaid
erDiagram
    COMPANY ||--o{ WAREHOUSE : owns
    COMPANY ||--o{ PROPOSAL : scopes
    WAREHOUSE ||--o{ PROPOSAL : receives
    PRODUCT ||--o{ ORDERPOINT : configured
    WAREHOUSE ||--o{ ORDERPOINT : locates
    PROPOSAL ||--o{ PROPOSAL_LINE : contains
    PRODUCT ||--o{ PROPOSAL_LINE : identifies
    ORDERPOINT o|--o{ PROPOSAL_LINE : snapshots
    PROPOSAL o|--o{ PICKING : supplies
    PICKING o|--o{ MOVE : groups
    PROPOSAL_LINE o|--o{ MOVE : traces
    MOVE ||--o{ MOVE_LINE : allocates
    LOT o|--o{ MOVE_LINE : identifies
    POS_IMPORT ||--o{ POS_LINE : loads
    PRODUCT o|--o{ POS_LINE : resolves
```

`PROPOSAL/PROPOSAL_LINE` = `gs25.replenishment.proposal/.line`. `ORDERPOINT` = `stock.warehouse.orderpoint`. `POS_IMPORT/POS_LINE` = `gs25.pos.sale.import/.line`. `PICKING/MOVE/MOVE_LINE/LOT` tương ứng `stock.picking`, `stock.move`, `stock.move.line`, `stock.lot`. Unique DX line theo `(proposal_id, product_id)`, POS chống trùng bản ghi đã xác nhận bằng unique index có điều kiện theo `(company_id, sale_key)`. Đợt POS `stock` có thể sinh picking, đợt lịch sử giữ nguồn đối chiếu riêng.

### Tiếp nhận, ngoại lệ và cách ly

```mermaid
erDiagram
    PICKING ||--o{ COUNT_LINE : snapshots
    MOVE_LINE_SOURCE o|--o{ COUNT_LINE : references
    COUNT_LINE ||--o{ QUALITY_LINE : checks
    QUALITY_LINE ||--o{ QC_REASON_ALLOCATION : explains
    PICKING ||--o{ EXCEPTION : records
    EXCEPTION ||--o{ EXCEPTION_LINE : contains
    COUNT_LINE o|--o{ EXCEPTION_LINE : supports
    QUALITY_LINE o|--o{ EXCEPTION_LINE : supports
    EXCEPTION_LINE ||--o{ RESOLUTION_PLAN : resolves
    EXCEPTION ||--o{ EXCEPTION_EVENT : logs
    WAREHOUSE ||--o{ SHELF_LAYOUT : operates
    SHELF_LAYOUT ||--o{ SHELF_RULE : defines
```

`COUNT_LINE/QUALITY_LINE` = `gs25.receiving.count.line/quality.line`, có revision. Mỗi dòng đếm có thể có nhiều phiên QC, unique `(count_line_id, revision)`. `QC_REASON_ALLOCATION` = `gs25.receiving.quality.reason.allocation`. `EXCEPTION/EXCEPTION_LINE/EXCEPTION_EVENT/RESOLUTION_PLAN` là `gs25.receiving.exception`, `.exception.line`, `.exception.event` và `.exception.plan`. Cấu hình gốc cách ly nằm ở `gs25.receiving.quarantine.config`. Chứng từ phụ thuộc vào lượng đã giao, nguồn thực, phê duyệt và xử lý. `SHELF_LAYOUT/SHELF_RULE` = `gs25.receiving.shelf.layout/shelf.rule`.

### Date Check

```mermaid
erDiagram
    COMPANY ||--o{ SCHEDULE : scopes
    SCHEDULE o|--o{ VISIT : records
    SCHEDULE o|--o{ DC_RECORD : schedules
    PRODUCT ||--o{ LOT : tracks
    LOT ||--o{ DC_RECORD : checks
    DC_RECORD ||--o{ INSPECTION_LINE : snapshots
    LOCATION ||--o{ INSPECTION_LINE : identifies
    DC_RECORD o|--o{ DC_SCRAP : writes
    DC_RECORD o|--o{ DC_TRANSFER : quarantines
    LOT ||--o{ EXPIRY_NOTICE : notifies
    LOCATION ||--o{ QUANT : stores
    LOT o|--o{ QUANT : traces
```

`SCHEDULE/VISIT/DC_RECORD/INSPECTION_LINE/EXPIRY_NOTICE` = namespace `gs25.date.check`, lần lượt `schedule`, `visit`, `record`, `inspection.line` và `expiry.notice`. `DC_SCRAP` là `stock.scrap`, `DC_TRANSFER` là `stock.picking` và `QUANT` là `stock.quant`. Phiếu mới lưu phiên theo vị trí, phương án duyệt, số giữ vật lý, đã ghi và đã giải phóng. Wizard quyết định, thực hiện, hủy hoặc xử lý là model tạm. Dashboard không thêm thực thể giao dịch kho.

### Nhóm trường cần trình bày khi bảo vệ

| Nhóm | Trường và ràng buộc chính | Giải thích tài liệu |
|---|---|---|
| Định mức | `product_min_qty`, `product_max_qty`, `gs25_pack_qty`, `gs25_minmax_method`, `gs25_cycle_days`, `gs25_safety_stock`, `gs25_safety_stock_set` | Quy tắc theo SKU/kho, trigger GS25 manual. |
| DX | `warehouse_id`, `requested_by_id`, `state`, `line_ids`; tồn vật lý/đủ điều kiện/khả dụng, forecast, đề xuất, duyệt, `replenishment_basis` | Giữ thời điểm tính, lý do và nguồn. Một SKU mỗi DX. |
| POS | `purpose`, `file_data`, `sale_datetime`, `sale_key`, `is_processed`, `is_historical_confirmed` | Khóa giao dịch chống trùng, mục đích riêng, chứng từ xuất khi cập nhật. |
| Kiểm đếm/QC | `revision`, `source_move_line_id`, `shipped_qty`, `counted_qty`, `is_counted`; `accepted_qty`, `rejected_qty`, `verification_qty` và `failed_qty` | Phân biệt số 0 đã đếm, chưa đếm và kết quả phiên cũ. |
| Ngoại lệ | `count_line_id`, `quality_line_id`, `overlap_status`, `overlap_qty`, `executed_qty` | Theo dõi phần trùng đã xác minh và lượng thực hiện. |
| Date Check | `lot_id`, `inspection_revision`, `location_id`, `system_qty`, `counted_qty`; `decision_action`/`decision_quantity`, `hold_report_qty`/`hold_post_qty`, `next_check_date` | Kiểm theo vị trí/phiên, tách báo vật lý và sổ kho. |
| Báo cáo | View `gs25.receiving.report.*`, model dashboard provider, action/domain | Dữ liệu đọc và drill-down theo phạm vi, giữ số đếm và lượng. |

[Trích xuất toàn bộ trường, kiểu, điều kiện và ràng buộc](DATA_02_TU_DIEN_TRUONG.md)

## SEC-01 · Ma trận vai trò và phân quyền

Cột là vai trò nghiệp vụ, quyền hiệu lực còn phụ thuộc nhóm module, công ty, kho, record rule, trạng thái, revision và ACL Odoo. CHT là quản lý theo từng Add-on. Admin hệ thống và Stock Manager là hai nhóm chuẩn khác nhau. Tài khoản Admin kiểm thử có quyền đọc/thao tác tương ứng với các nhóm đang được gán. Thành viên `base.group_system` được miễn phân loại scope GS25 DW/NVT trong `_gs25_inventory_role` nhưng các method nghiệp vụ vẫn kiểm nhóm cần thiết.

| Nghiệp vụ | NVT | Cửa hàng trưởng | DW | Admin hệ thống / quyền Inventory |
|---|---|---|---|---|
| DX, định mức và POS | Xem phạm vi NVT, lập/gửi/sửa hoặc xóa nháp khi đủ điều kiện, không xem chi tiết POS theo ACL GS25 | Điều chỉnh, duyệt, trả, từ chối, hủy và đặt khi đủ điều kiện. Nhóm RP quản lý được cấu hình định mức và xử lý POS | Form gốc đọc DX `ordered` trong phạm vi, không có widget/lệnh DX | Theo nhóm GS25 hiệu lực và chốt nghiệp vụ. Quyền quản trị hệ thống tự nó không thay quyết định duyệt |
| DW/OUT | Đọc chứng từ liên quan trong quyền | Đọc chuỗi cung ứng, tác nghiệp DW cần nhóm/đúng kho | Tiếp nhận yêu cầu, soạn/kiểm/xuất bàn giao trong phạm vi DW khi quyền và điều kiện đủ | Stock User/Manager có quyền Odoo theo nhóm, vẫn cần cổng GS25 với chứng từ có nguồn DX |
| NVT/IN, đếm, QC, nhập/lưu | Tiếp nhận, đếm, QC, nhập/lưu khi đúng scope, phiên và chốt nghiệp vụ | Cùng quyền người dùng và các tác vụ quản lý như yêu cầu mở lại theo method | Đọc nguồn/phần được chuyển theo phạm vi, không thao tác phiên NVT | Quyền Inventory gốc không cho phép bỏ qua QC/provenance. Các tác vụ theo quyền nhóm Receiving |
| SL/KĐ và phương án | Ghi nhận đúng công việc và miền được cấp | Chuyển/duyệt/thực hiện trong thẩm quyền và trạng thái | Phản hồi/ghi phần thuộc DW khi hồ sơ đã chuyển và action cho phép | Tài khoản phiên có quyền theo nhóm thực, chốt policy và phiên |
| Date Check | Lập snapshot/đếm/gửi hoặc báo thực hiện phiếu thuộc quyền. Ghi lượt bình thường | Duyệt, trả đếm lại, hủy và xác nhận theo state. Ghi kho/Scrap cần quyền Inventory | Không tác nghiệp hoặc ghi DC ở NVT | Có ACL báo cáo Date Check cho Admin; yêu cầu nhóm DC quản lý và Inventory khi ghi theo workflow |
| Dashboard/báo cáo | Quyền đọc báo cáo theo từng action; ca âm Dashboard đúng tài khoản đã thử | Các Dashboard theo Add-on và scope hiện hành | Quyền báo cáo/chứng từ kho tổng theo scope; ca âm Dashboard đã thử | Theo điều kiện provider, ACL, domain và nhóm thực của tài khoản |

- Nhóm DW được xét trước nhóm NVT với tài khoản nghiệp vụ kiêm nhóm. Quản lý RP yêu cầu vai trò hiệu lực khác DW. Domain có cả công ty/kho và các liên kết chứng từ được chấp nhận.
- ACL cấp quyền model, record rule giới hạn bản ghi, method kiểm quyền, state, phiên và khóa. UI sử dụng cùng các lệnh hợp lệ. Khử trùng nút DX theo renderer phạm vi form và cho phép form gốc khi widget không sẵn sàng.
- Quyền quản lý kho chuẩn Odoo (`stock.group_stock_manager`) khác quyền quản trị hệ thống và nhóm nghiệp vụ GS25. Các thao tác vào quant, stock move hoặc Scrap có đường tác nghiệp được bảo vệ. Kiểm chứng Chrome bốn vai trò tại freeze là PASS trong các ca đã chạy. Ca kiêm nhóm nhiều công ty và đầy đủ quyền tệp vẫn PARTIAL.

[Quy tắc vai trò và scope](../../custom_addons/gs25_replenishment/models/access_scope.py#L28) · [ACL Replenishment](../../custom_addons/gs25_replenishment/security/ir.model.access.csv) · [Receiving Security](../../custom_addons/gs25_receiving/security/security.xml) · [ACL Date Check](../../custom_addons/gs25_date_check/security/ir.model.access.csv) · [Ma trận nghiệm thu](04_NGHIEM_THU_VA_FREEZE.md)
