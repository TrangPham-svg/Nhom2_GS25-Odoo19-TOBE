# DATA-02 · Từ điển trường trích từ source ad1c57d

Bảng ghi các khai báo trực tiếp trong bốn Add-on, gồm trường nghiệp vụ, trường kế thừa, wizard và report. Nhãn hoặc tùy chọn vắng mặt trong khai báo có thể kế thừa từ trường gốc. Odoo quyết định cột vật lý từ model, kiểu trường, store và cơ chế ORM. Quan hệ One2many, trường tính toán, tập mở rộng và SQL view cần đọc theo metadata thay vì giả định mọi dòng đều có cột. Phần này không liệt kê lại các cột chuẩn chưa được Add-on khai báo.

Trong mỗi khai báo, tùy chọn được trích từ mã nguồn. Đường dẫn dẫn đến worktree baseline ở máy này. Các nhóm dữ liệu và quan hệ chính được mô tả tại [DATA-01](05_DATA_SEC.md).

## gs25_replenishment

### gs25.replenishment.proposal.line · GS25AdaptiveProposalLine

Tệp [models/adaptive_replenishment.py:121](../../custom_addons/gs25_replenishment/models/adaptive_replenishment.py#L121). Khai báo model models.Model · _inherit=gs25.replenishment.proposal.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [replenishment_basis](../../custom_addons/gs25_replenishment/models/adaptive_replenishment.py#L124) | Json | Căn cứ bổ sung | readonly=True, copy=False |

### res.company · GS25ResCompany

Tệp [models/models.py:7](../../custom_addons/gs25_replenishment/models/models.py#L7). Khai báo model models.Model · _inherit=res.company.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_store_warehouse_id](../../custom_addons/gs25_replenishment/models/models.py#L11) | Many2one | stock.warehouse · Kho cửa hàng GS25 | check_company=True, help=Kho của cửa hàng nhận hàng bổ sung. Để trống sẽ tự tìm kho có mã NVT. |
| [gs25_central_warehouse_id](../../custom_addons/gs25_replenishment/models/models.py#L19) | Many2one | stock.warehouse · Kho tổng GS25 | check_company=True, help=Kho cung ứng hàng bổ sung. Để trống sẽ tự tìm kho có mã DW. |
| [gs25_central_partner_id](../../custom_addons/gs25_replenishment/models/models.py#L26) | Many2one | res.partner · Kho tổng (nhà cung cấp mô phỏng) | help=Đối tác đại diện cho kho tổng GS25. Đơn đặt hàng điện tử được gửi đến đối tác này. |
| [gs25_sales_history_days](../../custom_addons/gs25_replenishment/models/models.py#L34) | Integer | Số ngày lấy dữ liệu bán hàng | default=7, help=Số ngày gần nhất dùng để tính sản lượng bán trung bình mỗi ngày. |
| [gs25_lead_days](../../custom_addons/gs25_replenishment/models/models.py#L40) | Integer | Thời gian giao hàng (ngày) | default=1, help=Số ngày từ khi gửi đơn đến khi kho tổng giao hàng. |
| [gs25_coverage_days](../../custom_addons/gs25_replenishment/models/models.py#L46) | Integer | Số ngày bán cần dự trữ | default=2, help=Số ngày bán hàng cần đảm bảo sau khi nhận hàng bổ sung. |
| [gs25_auto_check](../../custom_addons/gs25_replenishment/models/models.py#L52) | Boolean | Tự động kiểm tra tồn kho hằng ngày | default=True |
| [gs25_config_warning](../../custom_addons/gs25_replenishment/models/models.py#L57) | Html | Kết quả kiểm tra cấu hình | compute=_compute_gs25_config_warning, sanitize=False |

### gs25.pos.sale.import · GS25PosSaleImport

Tệp [models/pos_sale_import.py:26](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L26). Khai báo model models.Model · _name=gs25.pos.sale.import · _inherit=['mail.thread', 'gs25.replenishment.mixin'].

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [name](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L69) | Char | Mã phiếu | default=Phiếu mới, required=True, readonly=True, copy=False |
| [import_date](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L77) | Datetime | Thời điểm import | default=fields.Datetime.now, required=True, readonly=True |
| [company_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L84) | Many2one | res.company · Công ty | default=lambda self: self.env.company, required=True, readonly=True |
| [warehouse_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L92) | Many2one | stock.warehouse · Kho cửa hàng | default=lambda self: self.env.company._gs25_get_store_warehouse(), required=True, check_company=True |
| [file_data](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L100) | Binary | File dữ liệu bán hàng (CSV) | attachment=True, copy=False |
| [file_name](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L106) | Char | Tên file | copy=False |
| [file_checksum](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L111) | Char | Mã kiểm tra file | readonly=True, copy=False, index=True |
| [purpose](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L118) | Selection | POS_PURPOSES · Mục đích dữ liệu | tracking=True, copy=False |
| [state](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L125) | Selection | [('draft', 'Nháp'), ('checked', 'Đã kiểm tra dữ liệu'), ('done', 'Đã cập nhật tồn kho'), ('historical_done', 'Đã xác nhận dữ liệu lịch sử'), ('cancelled', 'Đã hủy')] · Trạng thái | default=draft, required=True, readonly=True, copy=False |
| [line_ids](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L140) | One2many | gs25.pos.sale.line · import_id · Dòng bán hàng | readonly=True, copy=False |
| [note](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L148) | Text | Ghi chú | copy=False |
| [picking_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L154) | Many2one | stock.picking · Phiếu xuất bán | readonly=True, copy=False |
| [processed_by_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L161) | Many2one | res.users · Người xác nhận | readonly=True, copy=False |
| [processed_date](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L168) | Datetime | Thời điểm xác nhận | readonly=True, copy=False |
| [line_count](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L175) | Integer | Tổng số dòng | compute=_compute_line_stats |
| [valid_count](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L180) | Integer | Dòng hợp lệ | compute=_compute_line_stats |
| [error_count](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L185) | Integer | Dòng lỗi | compute=_compute_line_stats |
| [duplicate_count](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L190) | Integer | Dòng trùng | compute=_compute_line_stats |
| [done_count](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L195) | Integer | Dòng đã ghi nhận | compute=_compute_line_stats |
| [total_quantity](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L200) | Float | Tổng số lượng hợp lệ | compute=_compute_line_stats, digits=Product Unit |
| [quantity_summary](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L206) | Char | Số lượng hợp lệ theo đơn vị | compute=_compute_line_stats |

- [_unique_name](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L33) · UNIQUE(name)

### gs25.pos.sale.line · GS25PosSaleLine

Tệp [models/pos_sale_import.py:976](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L976). Khai báo model models.Model · _name=gs25.pos.sale.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [import_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L987) | Many2one | gs25.pos.sale.import · Phiếu import | required=True, ondelete=cascade, index=True |
| [company_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L995) | Many2one | res.company | related=import_id.company_id, store=True, index=True |
| [row_number](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1002) | Integer | Dòng trong file | readonly=True |
| [receipt_ref](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1003) | Char | Mã hóa đơn | readonly=True |
| [line_no](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1004) | Char | Số dòng hóa đơn | readonly=True |
| [sale_datetime](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1005) | Datetime | Thời gian bán | readonly=True |
| [product_code](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1006) | Char | Mã sản phẩm | readonly=True |
| [product_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1008) | Many2one | product.product · Sản phẩm | readonly=True, index=True |
| [purpose](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1015) | Selection | — | related=import_id.purpose, store=True |
| [product_categ_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1017) | Many2one | Nhóm sản phẩm | related=product_id.categ_id, store=True |
| [uom_id](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1023) | Many2one | uom.uom · Đơn vị | related=product_id.uom_id, store=True |
| [quantity](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1030) | Float | Số lượng bán | digits=Product Unit, readonly=True |
| [sale_key](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1036) | Char | Khóa dòng bán hàng | readonly=True, index=True |
| [is_processed](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1042) | Boolean | Đã ghi nhận tồn kho | readonly=True, default=False, index=True |
| [is_historical_confirmed](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1049) | Boolean | Đã xác nhận lịch sử | readonly=True, default=False |
| [state](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1055) | Selection | [('valid', 'Hợp lệ'), ('error', 'Lỗi'), ('duplicate', 'Trùng'), ('done', 'Đã ghi nhận')] · Kết quả | default=valid, readonly=True |
| [message](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L1067) | Char | Thông báo | readonly=True |

- [_unique_confirmed_sale_key](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L982) · (company_id, sale_key) WHERE is_processed IS TRUE OR is_historical_confirmed IS TRUE

### gs25.replenishment.proposal · GS25ReplenishmentProposal

Tệp [models/replenishment_proposal.py:13](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L13). Khai báo model models.Model · _name=gs25.replenishment.proposal · _inherit=['mail.thread', 'gs25.replenishment.mixin'].

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [name](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L28) | Char | Mã phiếu | readonly=True, copy=False |
| [proposal_date](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L71) | Datetime | Thời điểm kiểm tra tồn | default=fields.Datetime.now, required=True, readonly=True |
| [company_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L78) | Many2one | res.company · Công ty | default=lambda self: self.env.company, required=True, readonly=True |
| [warehouse_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L86) | Many2one | stock.warehouse · Kho cửa hàng | required=True, readonly=True |
| [location_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L93) | Many2one | stock.location · Vị trí tồn kho | related=warehouse_id.lot_stock_id, store=True |
| [requested_by_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L100) | Many2one | res.users · Người lập đề xuất | default=lambda self: self.env.user, required=True, readonly=True |
| [source](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L108) | Selection | [('manual', 'Nhân viên kiểm tra'), ('cron', 'Hệ thống tự động')] · Nguồn đề xuất | default=manual, required=True, readonly=True |
| [state](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L119) | Selection | [('draft', 'Nháp'), ('waiting', 'Chờ quản lý duyệt'), ('approved', 'Đã duyệt'), ('ordered', 'Đã tạo đơn đặt hàng'), ('rejected', 'Bị từ chối'), ('cancelled', 'Đã hủy')] · Trạng thái | default=draft, required=True, readonly=True, copy=False, tracking=True |
| [line_ids](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L136) | One2many | gs25.replenishment.proposal.line · proposal_id · Sản phẩm đề xuất | copy=False |
| [note](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L143) | Text | Ghi chú của nhân viên | copy=False |
| [sales_history_days](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L149) | Integer | Số ngày lấy dữ liệu bán | readonly=True |
| [lead_days](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L154) | Integer | Thời gian giao hàng (ngày) | readonly=True |
| [coverage_days](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L159) | Integer | Số ngày bán cần dự trữ | readonly=True |
| [submitted_date](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L165) | Datetime | Thời điểm gửi duyệt lần đầu | readonly=True, copy=False |
| [resubmitted_date](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L171) | Datetime | Thời điểm gửi lại gần nhất | readonly=True, copy=False |
| [returned_by_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L177) | Many2one | res.users · Người trả bổ sung gần nhất | readonly=True, copy=False |
| [returned_date](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L181) | Datetime | Thời điểm trả bổ sung gần nhất | readonly=True, copy=False |
| [return_reason](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L185) | Text | Lý do trả bổ sung gần nhất | readonly=True, copy=False |
| [approved_by_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L189) | Many2one | res.users · Quản lý duyệt | readonly=True, copy=False |
| [approved_date](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L196) | Datetime | Thời điểm duyệt | readonly=True, copy=False |
| [rejected_by_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L202) | Many2one | res.users · Quản lý từ chối | readonly=True, copy=False |
| [rejected_date](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L209) | Datetime | Thời điểm từ chối | readonly=True, copy=False |
| [reject_reason](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L215) | Text | Lý do từ chối | readonly=True, copy=False |
| [cancelled_by_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L221) | Many2one | res.users · Người hủy | readonly=True, copy=False |
| [cancelled_date](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L225) | Datetime | Thời điểm hủy | readonly=True, copy=False |
| [cancel_reason](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L229) | Text | Lý do hủy | readonly=True, copy=False |
| [manager_note](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L233) | Text | Ghi chú của quản lý | copy=False |
| [picking_ids](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L239) | One2many | stock.picking · gs25_proposal_id · Chứng từ cung ứng | readonly=True |
| [move_ids](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L244) | One2many | stock.move · gs25_proposal_id · Dịch chuyển cung ứng | readonly=True |
| [line_count](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L250) | Integer | Số sản phẩm | compute=_compute_totals |
| [total_suggested_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L255) | Float | Tổng SL đề xuất chưa tách đơn vị | compute=_compute_totals, digits=Product Unit |
| [total_approved_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L261) | Float | Tổng SL xem xét chưa tách đơn vị | compute=_compute_totals, digits=Product Unit |
| [suggested_qty_summary](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L267) | Char | Tổng SL đề xuất | compute=_compute_qty_summaries |
| [planned_qty_summary](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L270) | Char | Tổng SL dự kiến duyệt | compute=_compute_qty_summaries |
| [approved_qty_summary](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L273) | Char | Tổng SL đã duyệt | compute=_compute_qty_summaries |
| [show_approved_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L276) | Boolean | — | compute=_compute_show_approved_qty |
| [adjusted_line_count](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L278) | Integer | Số dòng quản lý điều chỉnh | compute=_compute_totals |
| [can_edit_draft](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L331) | Boolean | — | compute=_compute_permissions |
| [can_remove_lines](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L332) | Boolean | — | compute=_compute_can_remove_lines |
| [can_review](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L333) | Boolean | — | compute=_compute_permissions |
| [can_cancel](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L334) | Boolean | — | compute=_compute_permissions |
| [can_order](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L335) | Boolean | — | compute=_compute_permissions |
| [can_delete_draft](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L336) | Boolean | — | compute=_compute_can_delete_draft |

- [_unique_name](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L20) · UNIQUE(name)

### gs25.replenishment.proposal.line · GS25ReplenishmentProposalLine

Tệp [models/replenishment_proposal.py:1086](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1086). Khai báo model models.Model · _name=gs25.replenishment.proposal.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [proposal_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1096) | Many2one | gs25.replenishment.proposal · Phiếu đề xuất | required=True, ondelete=cascade, index=True |
| [proposal_state](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1104) | Selection | Trạng thái phiếu | related=proposal_id.state, store=True |
| [company_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1110) | Many2one | — | related=proposal_id.company_id, store=True |
| [proposal_date](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1115) | Datetime | Ngày đề xuất | related=proposal_id.proposal_date, store=True |
| [product_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1121) | Many2one | product.product · Sản phẩm | required=True, readonly=True, index=True |
| [uom_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1129) | Many2one | uom.uom · Đơn vị | related=product_id.uom_id |
| [product_search_name](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1135) | Char | — | related=product_id.name, compute_sudo=False |
| [product_search_code](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1136) | Char | — | related=product_id.default_code, compute_sudo=False |
| [product_search_barcode](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1137) | Char | — | related=product_id.barcode, compute_sudo=False |
| [orderpoint_id](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1139) | Many2one | stock.warehouse.orderpoint · Mức tồn áp dụng | readonly=True, ondelete=set null |
| [qualified_snapshot](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1147) | Boolean | Đã tính tồn đủ điều kiện | readonly=True |
| [on_hand_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1148) | Float | Tồn vật lý | digits=Product Unit, readonly=True |
| [eligible_on_hand_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1149) | Float | Tồn đủ điều kiện | digits=Product Unit, readonly=True |
| [eligible_available_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1150) | Float | Khả dụng đủ điều kiện | digits=Product Unit, readonly=True |
| [ineligible_on_hand_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1151) | Float | Tồn không đủ điều kiện | digits=Product Unit, readonly=True |
| [incoming_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1152) | Float | Sắp nhập | digits=Product Unit, readonly=True |
| [outgoing_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1153) | Float | Sắp xuất | digits=Product Unit, readonly=True |
| [forecast_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1154) | Float | Tồn dự báo | digits=Product Unit, readonly=True |
| [min_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1155) | Float | Tồn tối thiểu | digits=Product Unit, readonly=True |
| [max_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1156) | Float | Tồn tối đa | digits=Product Unit, readonly=True |
| [pack_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1157) | Float | Bội số đặt | digits=Product Unit, readonly=True |
| [avg_daily_sales](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1158) | Float | Bán TB/ngày | digits=Product Unit, readonly=True |
| [suggested_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1165) | Float | SL đề xuất | digits=Product Unit, readonly=True |
| [approved_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1172) | Float | SL xem xét | digits=Product Unit |
| [planned_qty_display](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1177) | Char | SL dự kiến duyệt | compute=_compute_approval_qty_display |
| [approved_qty_display](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1180) | Char | SL đã duyệt | compute=_compute_approval_qty_display |
| [adjust_reason](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1194) | Char | Lý do điều chỉnh | — |
| [is_adjusted](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1196) | Boolean | Đã điều chỉnh | compute=_compute_is_adjusted, store=True |
| [source_available_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1202) | Float | Khả dụng kho tổng | digits=Product Unit, readonly=True |
| [source_shortage_qty](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1205) | Float | Thiếu nguồn kho tổng | digits=Product Unit, readonly=True |
| [move_ids](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1207) | One2many | stock.move · gs25_proposal_line_id · Dịch chuyển hàng | readonly=True |
| [supply_move_ids](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1261) | One2many | stock.move · gs25_proposal_line_id · Dịch chuyển cung ứng | readonly=True |

- [_unique_product](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L1091) · UNIQUE(proposal_id, product_id)

### stock.warehouse.orderpoint · GS25StockWarehouseOrderpoint

Tệp [models/stock_orderpoint.py:9](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L9). Khai báo model models.Model · _inherit=stock.warehouse.orderpoint.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_is_replenishment](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L13) | Boolean | Áp dụng đặt hàng GS25 | default=False, copy=False, help=Mức tồn được dùng để phát hiện sản phẩm cần bổ sung và lập phiếu đề xuất đặt hàng GS25. |
| [gs25_pack_qty](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L21) | Float | Bội số đặt hàng | digits=Product Unit, default=1.0, help=ĐVT tồn kho. Dùng để làm tròn trong chế độ thích ứng và tham chiếu trong chế độ cố định. |
| [gs25_note](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L28) | Char | Ghi chú GS25 | — |
| [gs25_minmax_method](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L30) | Selection | [('fixed', 'Min–Max cố định'), ('adaptive', 'Min–Max thích ứng')] · Phương pháp Min–Max | required=True, default=fixed |
| [gs25_cycle_days](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L34) | Integer | Chu kỳ đặt hàng (ngày) | — |
| [gs25_safety_stock](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L35) | Float | Tồn an toàn | digits=Product Unit |
| [gs25_safety_stock_set](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L36) | Boolean | Đã thiết lập tồn an toàn | help=Đánh dấu khi đã chọn lượng tồn an toàn, kể cả khi chọn 0. |

### stock.warehouse · StockWarehouse

Tệp [models/stock_picking.py:20](../../custom_addons/gs25_replenishment/models/stock_picking.py#L20). Khai báo model models.Model · _inherit=stock.warehouse.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_store_scope](../../custom_addons/gs25_replenishment/models/stock_picking.py#L23) | Boolean | — | compute=_compute_gs25_store_scope, store=True |
| [gs25_central_scope](../../custom_addons/gs25_replenishment/models/stock_picking.py#L24) | Boolean | — | compute=_compute_gs25_store_scope, store=True |

### stock.picking · StockPicking

Tệp [models/stock_picking.py:35](../../custom_addons/gs25_replenishment/models/stock_picking.py#L35). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_proposal_id](../../custom_addons/gs25_replenishment/models/stock_picking.py#L38) | Many2one | gs25.replenishment.proposal · Phiếu đề xuất GS25 | readonly=True, index=True, check_company=True, ondelete=restrict |
| [gs25_dispatch_received_by](../../custom_addons/gs25_replenishment/models/stock_picking.py#L46) | Many2one | res.users · Người tiếp nhận | readonly=True, copy=False |
| [gs25_dispatch_received_at](../../custom_addons/gs25_replenishment/models/stock_picking.py#L47) | Datetime | Tiếp nhận lúc | readonly=True, copy=False |
| [gs25_dispatch_checked_by](../../custom_addons/gs25_replenishment/models/stock_picking.py#L48) | Many2one | res.users · Người kiểm tra | readonly=True, copy=False |
| [gs25_dispatch_checked_at](../../custom_addons/gs25_replenishment/models/stock_picking.py#L49) | Datetime | Kiểm tra lúc | readonly=True, copy=False |
| [gs25_dispatch_handed_by](../../custom_addons/gs25_replenishment/models/stock_picking.py#L50) | Many2one | res.users · Người bàn giao | readonly=True, copy=False |
| [gs25_dispatch_handed_at](../../custom_addons/gs25_replenishment/models/stock_picking.py#L51) | Datetime | Bàn giao lúc | readonly=True, copy=False |
| [gs25_dispatch_carrier](../../custom_addons/gs25_replenishment/models/stock_picking.py#L52) | Char | Đơn vị vận chuyển | readonly=True, copy=False |
| [gs25_dispatch_signature](../../custom_addons/gs25_replenishment/models/stock_picking.py#L53) | Char | — | readonly=True, copy=False |
| [gs25_check_items](../../custom_addons/gs25_replenishment/models/stock_picking.py#L54) | Boolean | Đã kiểm tra sản phẩm và số lượng | copy=False |
| [gs25_check_lots](../../custom_addons/gs25_replenishment/models/stock_picking.py#L55) | Boolean | Đã kiểm tra lô và hạn sử dụng | copy=False |
| [gs25_check_packaging](../../custom_addons/gs25_replenishment/models/stock_picking.py#L56) | Boolean | Bao bì đạt yêu cầu | copy=False |
| [gs25_check_ready](../../custom_addons/gs25_replenishment/models/stock_picking.py#L57) | Boolean | Hàng đã sẵn sàng bàn giao | copy=False |
| [gs25_dispatch_needs_lots](../../custom_addons/gs25_replenishment/models/stock_picking.py#L58) | Boolean | — | compute=_compute_gs25_dispatch_workflow |
| [gs25_dispatch_workflow](../../custom_addons/gs25_replenishment/models/stock_picking.py#L59) | Boolean | — | compute=_compute_gs25_dispatch_workflow |
| [gs25_dispatch_operator](../../custom_addons/gs25_replenishment/models/stock_picking.py#L60) | Boolean | — | compute=_compute_gs25_dispatch_workflow |
| [gs25_dispatch_progress](../../custom_addons/gs25_replenishment/models/stock_picking.py#L61) | Selection | [('request', 'Chờ tiếp nhận'), ('preparing', 'Đang chuẩn bị'), ('checked', 'Đã kiểm tra'), ('handed', 'Đã bàn giao'), ('legacy', 'Đã xuất trước khi ghi nhận bàn giao'), ('cancel', 'Đã hủy')] · Tiến độ cung ứng | compute=_compute_gs25_dispatch_workflow |

### stock.move · StockMove

Tệp [models/stock_picking.py:327](../../custom_addons/gs25_replenishment/models/stock_picking.py#L327). Khai báo model models.Model · _inherit=stock.move.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_proposal_id](../../custom_addons/gs25_replenishment/models/stock_picking.py#L330) | Many2one | gs25.replenishment.proposal · Phiếu đề xuất GS25 | readonly=True, index=True, check_company=True, ondelete=restrict |
| [gs25_proposal_line_id](../../custom_addons/gs25_replenishment/models/stock_picking.py#L339) | Many2one | gs25.replenishment.proposal.line · Dòng đề xuất GS25 | readonly=True, index=True, ondelete=restrict |

### gs25.replenishment.lifecycle.wizard · GS25ReplenishmentLifecycleWizard

Tệp [wizard/proposal_lifecycle_wizard.py:5](../../custom_addons/gs25_replenishment/wizard/proposal_lifecycle_wizard.py#L5). Khai báo model models.TransientModel · _name=gs25.replenishment.lifecycle.wizard.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [proposal_id](../../custom_addons/gs25_replenishment/wizard/proposal_lifecycle_wizard.py#L9) | Many2one | gs25.replenishment.proposal · Phiếu đề xuất | required=True, readonly=True |
| [operation](../../custom_addons/gs25_replenishment/wizard/proposal_lifecycle_wizard.py#L13) | Selection | [('return', 'Trả bổ sung'), ('cancel', 'Hủy phiếu')] · Thao tác | required=True, readonly=True |
| [suggested_qty_summary](../../custom_addons/gs25_replenishment/wizard/proposal_lifecycle_wizard.py#L17) | Char | — | related=proposal_id.suggested_qty_summary |
| [reason](../../custom_addons/gs25_replenishment/wizard/proposal_lifecycle_wizard.py#L18) | Text | Lý do | required=True |

### gs25.replenishment.reject.wizard · GS25ReplenishmentRejectWizard

Tệp [wizard/reject_proposal_wizard.py:6](../../custom_addons/gs25_replenishment/wizard/reject_proposal_wizard.py#L6). Khai báo model models.TransientModel · _name=gs25.replenishment.reject.wizard.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [proposal_id](../../custom_addons/gs25_replenishment/wizard/reject_proposal_wizard.py#L11) | Many2one | gs25.replenishment.proposal · Phiếu đề xuất | required=True, readonly=True |
| [line_count](../../custom_addons/gs25_replenishment/wizard/reject_proposal_wizard.py#L18) | Integer | Số sản phẩm | related=proposal_id.line_count |
| [total_suggested_qty](../../custom_addons/gs25_replenishment/wizard/reject_proposal_wizard.py#L23) | Float | — | related=proposal_id.total_suggested_qty |
| [suggested_qty_summary](../../custom_addons/gs25_replenishment/wizard/reject_proposal_wizard.py#L27) | Char | — | related=proposal_id.suggested_qty_summary |
| [reject_reason](../../custom_addons/gs25_replenishment/wizard/reject_proposal_wizard.py#L32) | Text | Lý do từ chối | required=True |

## gs25_receiving

### gs25.receiving.exception.plan · ReceivingExceptionPlan

Tệp [models/exception_plan.py:8](../../custom_addons/gs25_receiving/models/exception_plan.py#L8). Khai báo model models.Model · _name=gs25.receiving.exception.plan.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [line_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L12) | Many2one | gs25.receiving.exception.line · Dòng ngoại lệ | required=True, index=True, ondelete=restrict |
| [case_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L14) | Many2one | Hồ sơ nguồn | related=line_id.exception_id, compute_sudo=False |
| [product_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L15) | Many2one | Sản phẩm | related=line_id.product_id, compute_sudo=False |
| [lot_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L16) | Many2one | Lô hàng | related=line_id.lot_id, compute_sudo=False |
| [form_title](../../custom_addons/gs25_receiving/models/exception_plan.py#L17) | Char | Tên phương án | compute=_compute_form_title |
| [method](../../custom_addons/gs25_receiving/models/exception_plan.py#L18) | Selection | [('return', 'Trả kho tổng'), ('replace', 'Giao hàng thay thế'), ('scrap', 'Tiêu hủy'), ('recheck', 'Kiểm tra lại'), ('release', 'Giải phóng hàng chờ xác minh'), ('reconcile', 'Đối soát sai lệch'), ('makeup', 'Giao bù hàng thiếu'), ('hold', 'Tiếp tục chờ xác minh')] · Phương án | required=True |
| [quantity](../../custom_addons/gs25_receiving/models/exception_plan.py#L24) | Float | Số lượng đề xuất | required=True, digits=Product Unit |
| [uom_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L25) | Many2one | Đơn vị | related=line_id.uom_id |
| [note](../../custom_addons/gs25_receiving/models/exception_plan.py#L26) | Text | Ghi chú | — |
| [state](../../custom_addons/gs25_receiving/models/exception_plan.py#L27) | Selection | [('proposed', 'Đề xuất'), ('agreed', 'Đã thống nhất'), ('executing', 'Đang thực hiện'), ('executed', 'Đã thực hiện')] · Tiến độ | default=proposed, required=True, readonly=True |
| [executed_qty](../../custom_addons/gs25_receiving/models/exception_plan.py#L31) | Float | Số lượng thực hiện | readonly=True, digits=Product Unit |
| [remaining_plan_qty](../../custom_addons/gs25_receiving/models/exception_plan.py#L32) | Float | Số lượng còn phải xử lý | compute=_compute_remaining_plan_qty, digits=Product Unit |
| [execution_picking_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L34) | Many2one | stock.picking · Chứng từ thực hiện | readonly=True, ondelete=restrict |

### gs25.receiving.quarantine.config · ReceivingQuarantineConfig

Tệp [models/exception_plan.py:136](../../custom_addons/gs25_receiving/models/exception_plan.py#L136). Khai báo model models.Model · _name=gs25.receiving.quarantine.config.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [company_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L142) | Many2one | res.company · Công ty | required=True, default=lambda self: self.env.company |
| [root_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L144) | Many2one | stock.location · NVT/Cách ly | required=True, ondelete=restrict, check_company=True |
| [rejected_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L146) | Many2one | stock.location · Hàng không đạt | required=True, ondelete=restrict, check_company=True |
| [verification_id](../../custom_addons/gs25_receiving/models/exception_plan.py#L148) | Many2one | stock.location · Hàng chờ xác minh | required=True, ondelete=restrict, check_company=True |

- [_unique_company](../../custom_addons/gs25_receiving/models/exception_plan.py#L151) · UNIQUE(company_id)

### gs25.receiving.exception · ReceivingException

Tệp [models/exception_resolution.py:33](../../custom_addons/gs25_receiving/models/exception_resolution.py#L33). Khai báo model models.Model · _inherit=gs25.receiving.exception.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [state](../../custom_addons/gs25_receiving/models/exception_resolution.py#L36) | Selection | — | selection_add=[('verifying', 'DW đang xác minh'), ('awaiting_info', 'NVT cần bổ sung'), ('answered', 'Đã phản hồi, chờ NVT thống nhất'), ('handling', 'Đang xử lý phương án'), ('closed', 'Đã hoàn tất')], ondelete={state: 'set default' for state in ('verifying', 'awaiting_info', 'answered', 'handling', 'closed')} |
| [response_version](../../custom_addons/gs25_receiving/models/exception_resolution.py#L41) | Integer | Phiên bản phản hồi | default=1, readonly=True |
| [resolution_version](../../custom_addons/gs25_receiving/models/exception_resolution.py#L42) | Integer | Phiên bản thao tác | readonly=True |
| [resolution_event_ids](../../custom_addons/gs25_receiving/models/exception_resolution.py#L43) | One2many | gs25.receiving.exception.event · case_id · Lịch sử xác minh và thực hiện | readonly=True |
| [dw_received_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L46) | Datetime | DW tiếp nhận lúc | readonly=True |
| [dw_responded_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L47) | Datetime | DW phản hồi lúc | readonly=True |
| [agreed_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L48) | Datetime | Thống nhất lúc | readonly=True |
| [execution_started_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L49) | Datetime | Bắt đầu thực hiện lúc | readonly=True |
| [closed_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L50) | Datetime | Hoàn tất lúc | readonly=True |
| [closed_by](../../custom_addons/gs25_receiving/models/exception_resolution.py#L51) | Many2one | res.users · Người đóng hồ sơ | readonly=True |
| [response_due_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L52) | Datetime | Hạn phản hồi | readonly=True |
| [resolution_due_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L53) | Datetime | Hạn xử lý | readonly=True |
| [overdue](../../custom_addons/gs25_receiving/models/exception_resolution.py#L54) | Boolean | Quá hạn | compute=_compute_rc4_overdue |
| [ready_to_close](../../custom_addons/gs25_receiving/models/exception_resolution.py#L55) | Boolean | Đủ điều kiện đóng | compute=_compute_rc4_ready |
| [can_open_resolution_plans](../../custom_addons/gs25_receiving/models/exception_resolution.py#L56) | Boolean | — | compute=_compute_resolution_plan_navigation |
| [can_act_on_resolution_plans](../../custom_addons/gs25_receiving/models/exception_resolution.py#L57) | Boolean | — | compute=_compute_resolution_plan_navigation |

### gs25.receiving.exception.event · ReceivingExceptionEvent

Tệp [models/exception_resolution.py:283](../../custom_addons/gs25_receiving/models/exception_resolution.py#L283). Khai báo model models.Model · _name=gs25.receiving.exception.event.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [case_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L288) | Many2one | gs25.receiving.exception · Hồ sơ | required=True, index=True, ondelete=restrict |
| [plan_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L289) | Many2one | gs25.receiving.exception.plan · Phương án | ondelete=restrict |
| [operation](../../custom_addons/gs25_receiving/models/exception_resolution.py#L290) | Selection | list(EVENT_LABELS.items()) · Sự kiện | required=True |
| [actor_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L291) | Many2one | res.users · Người thực hiện | readonly=True, required=True |
| [note](../../custom_addons/gs25_receiving/models/exception_resolution.py#L292) | Text | Nội dung | required=True |
| [response_version](../../custom_addons/gs25_receiving/models/exception_resolution.py#L293) | Integer | Phiên bản phản hồi | readonly=True |
| [operation_version](../../custom_addons/gs25_receiving/models/exception_resolution.py#L294) | Integer | Phiên bản thao tác | readonly=True |
| [evidence_ids](../../custom_addons/gs25_receiving/models/exception_resolution.py#L295) | Many2many | ir.attachment · Bằng chứng | — |
| [inspected_qty](../../custom_addons/gs25_receiving/models/exception_resolution.py#L296) | Float | Lượng kiểm tra lại | digits=Product Unit |
| [lot_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L297) | Many2one | stock.lot · Lô đã kiểm tra | readonly=True, ondelete=restrict |
| [expiration_snapshot](../../custom_addons/gs25_receiving/models/exception_resolution.py#L298) | Datetime | HSD tại lần kiểm tra lại | readonly=True |
| [original_quality_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L299) | Many2one | gs25.receiving.quality.line · Kết quả QC gốc | readonly=True, ondelete=restrict |
| [inspection_result](../../custom_addons/gs25_receiving/models/exception_resolution.py#L301) | Selection | [('pass', 'Đạt'), ('fail', 'Không đạt')] · Kết quả mới | — |
| [ownership_verified](../../custom_addons/gs25_receiving/models/exception_resolution.py#L302) | Boolean | Đã xác minh nguồn và quyền sở hữu | — |

- [_unique_event_version](../../custom_addons/gs25_receiving/models/exception_resolution.py#L303) · UNIQUE(case_id, operation_version)

### gs25.receiving.resolution.policy · ReceivingResolutionPolicy

Tệp [models/exception_resolution.py:320](../../custom_addons/gs25_receiving/models/exception_resolution.py#L320). Khai báo model models.Model · _name=gs25.receiving.resolution.policy.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [company_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L326) | Many2one | res.company · Công ty | required=True, default=lambda self: self.env.company |
| [response_minutes](../../custom_addons/gs25_receiving/models/exception_resolution.py#L327) | Integer | Hạn phản hồi (phút, 0 = chưa cấu hình) | — |
| [resolution_minutes](../../custom_addons/gs25_receiving/models/exception_resolution.py#L328) | Integer | Hạn xử lý (phút, 0 = chưa cấu hình) | — |
| [dw_return_location_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L329) | Many2one | stock.location · Vị trí giữ hàng trả tại DW | ondelete=restrict, check_company=True |
| [allow_replacement](../../custom_addons/gs25_receiving/models/exception_resolution.py#L331) | Boolean | Cho phép giao thay thế có xác minh | — |
| [allow_makeup](../../custom_addons/gs25_receiving/models/exception_resolution.py#L332) | Boolean | Cho phép lập chuyến bổ sung thủ công theo biên bản | — |
| [scrap_approver_ids](../../custom_addons/gs25_receiving/models/exception_resolution.py#L333) | Many2many | res.users · gs25_rc4_scrap_approve_rel · Được duyệt tiêu hủy | — |
| [scrap_executor_ids](../../custom_addons/gs25_receiving/models/exception_resolution.py#L334) | Many2many | res.users · gs25_rc4_scrap_execute_rel · Được thực hiện tiêu hủy | — |
| [release_approver_ids](../../custom_addons/gs25_receiving/models/exception_resolution.py#L335) | Many2many | res.users · gs25_rc4_release_approve_rel · Được duyệt giải phóng | — |
| [release_executor_ids](../../custom_addons/gs25_receiving/models/exception_resolution.py#L336) | Many2many | res.users · gs25_rc4_release_execute_rel · Được thực hiện giải phóng | — |

- [_unique_company](../../custom_addons/gs25_receiving/models/exception_resolution.py#L337) · UNIQUE(company_id)
- [_positive_deadlines](../../custom_addons/gs25_receiving/models/exception_resolution.py#L338) · CHECK(response_minutes >= 0 AND resolution_minutes >= 0)

### gs25.receiving.exception.line · ReceivingExceptionLine

Tệp [models/exception_resolution.py:343](../../custom_addons/gs25_receiving/models/exception_resolution.py#L343). Khai báo model models.Model · _inherit=gs25.receiving.exception.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [can_respond_rc4](../../custom_addons/gs25_receiving/models/exception_resolution.py#L346) | Boolean | — | compute=_compute_rc4_can_respond |
| [agreed_qty](../../custom_addons/gs25_receiving/models/exception_resolution.py#L347) | Float | Lượng đã thống nhất | compute=_compute_rc4_progress_quantities, digits=Product Unit |
| [in_progress_qty](../../custom_addons/gs25_receiving/models/exception_resolution.py#L349) | Float | Lượng đang thực hiện | compute=_compute_rc4_progress_quantities, digits=Product Unit |
| [original_shortage_open](../../custom_addons/gs25_receiving/models/exception_resolution.py#L351) | Boolean | Thiếu gốc còn chờ đối soát | compute=_compute_rc4_progress_quantities |
| [replenished_qty](../../custom_addons/gs25_receiving/models/exception_resolution.py#L353) | Float | Lượng giao bù đã nhập tồn bán | compute=_compute_rc4_progress_quantities, digits=Product Unit |

### gs25.receiving.exception.plan · ReceivingExceptionPlan

Tệp [models/exception_resolution.py:420](../../custom_addons/gs25_receiving/models/exception_resolution.py#L420). Khai báo model models.Model · _inherit=gs25.receiving.exception.plan.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [origin](../../custom_addons/gs25_receiving/models/exception_resolution.py#L423) | Selection | [('store', 'Cửa hàng đề xuất'), ('dw', 'Kho tổng phản hồi')] · Nguồn phương án | default=store, required=True, readonly=True |
| [response_version](../../custom_addons/gs25_receiving/models/exception_resolution.py#L425) | Integer | Phiên bản phản hồi | readonly=True |
| [state](../../custom_addons/gs25_receiving/models/exception_resolution.py#L426) | Selection | — | selection_add=[('superseded', 'Đã thay thế / cần xem lại')], ondelete={'superseded': 'set default'} |
| [agreed_by](../../custom_addons/gs25_receiving/models/exception_resolution.py#L428) | Many2one | res.users · Người thống nhất | readonly=True |
| [agreed_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L429) | Datetime | Thống nhất lúc | readonly=True |
| [started_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L430) | Datetime | Bắt đầu lúc | readonly=True |
| [executed_at](../../custom_addons/gs25_receiving/models/exception_resolution.py#L431) | Datetime | Thực hiện lúc | readonly=True |
| [verification](../../custom_addons/gs25_receiving/models/exception_resolution.py#L432) | Selection | [('unknown', 'Chưa xác định'), ('unshipped', 'Chưa xuất từ DW'), ('in_transit', 'DW đã xuất, NVT chưa nhận'), ('posted', 'Có tồn cách ly xác định'), ('document_overstated', 'DW giao thiếu, chứng từ xuất ghi thừa'), ('transport_loss', 'Đã xác minh thất thoát khi vận chuyển'), ('count_error', 'Đã xác minh sai sót kiểm đếm'), ('custody', 'Giữ vật lý, chưa đủ căn cứ ghi tồn')] · Căn cứ xác minh | readonly=True |
| [replacement_receipt_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L440) | Many2one | stock.picking · Phiếu nhận giao bổ sung / thay thế | readonly=True, ondelete=restrict |
| [execution_scrap_id](../../custom_addons/gs25_receiving/models/exception_resolution.py#L442) | Many2one | stock.scrap · Chứng từ tiêu hủy | readonly=True, ondelete=restrict |
| [can_withdraw_rc4](../../custom_addons/gs25_receiving/models/exception_resolution.py#L443) | Boolean | — | compute=_compute_rc4_withdraw |

### stock.picking · StockPicking

Tệp [models/guided_receiving_lines.py:4](../../custom_addons/gs25_receiving/models/guided_receiving_lines.py#L4). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_gw_count_ids](../../custom_addons/gs25_receiving/models/guided_receiving_lines.py#L7) | Many2many | gs25.receiving.count.line · Dòng kiểm đếm hiện hành | compute=_compute_gs25_gw_lines, groups=gs25_receiving.group_receiving_user |
| [gs25_gw_quality_ids](../../custom_addons/gs25_receiving/models/guided_receiving_lines.py#L11) | Many2many | gs25.receiving.quality.line · Dòng kiểm tra chất lượng hiện hành | compute=_compute_gs25_gw_lines, groups=gs25_receiving.group_receiving_user |

### gs25.receiving.quality.line · ReceivingQualityLine

Tệp [models/guided_receiving_lines.py:53](../../custom_addons/gs25_receiving/models/guided_receiving_lines.py#L53). Khai báo model models.Model · _inherit=gs25.receiving.quality.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_gw_quality_progress](../../custom_addons/gs25_receiving/models/guided_receiving_lines.py#L56) | Char | Tiến độ ghi nhận | compute=_compute_gs25_gw_qc_labels |
| [gs25_gw_threshold](../../custom_addons/gs25_receiving/models/guided_receiving_lines.py#L57) | Char | Ngưỡng HSD | compute=_compute_gs25_gw_qc_labels |

### gs25.replenishment.proposal · ReplenishmentProposal

Tệp [models/guided_workflow.py:10](../../custom_addons/gs25_receiving/models/guided_workflow.py#L10). Khai báo model models.Model · _inherit=gs25.replenishment.proposal.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_gw_overview](../../custom_addons/gs25_receiving/models/guided_workflow.py#L13) | Html | Tổng quan cung ứng | compute=_compute_gs25_gw_overview, compute_sudo=False, groups=gs25_receiving.group_receiving_user |
| [gs25_gw_supply_summary](../../custom_addons/gs25_receiving/models/guided_workflow.py#L17) | Char | Tiến độ cung ứng | compute=_compute_gs25_gw_overview, compute_sudo=False, groups=gs25_receiving.group_receiving_user |
| [gs25_gw_has_receipts](../../custom_addons/gs25_receiving/models/guided_workflow.py#L22) | Boolean | — | compute=_compute_gs25_gw_overview, compute_sudo=False, groups=gs25_receiving.group_receiving_user |

### stock.picking · StockPicking

Tệp [models/guided_workflow.py:283](../../custom_addons/gs25_receiving/models/guided_workflow.py#L283). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_gw_intake_step](../../custom_addons/gs25_receiving/models/guided_workflow.py#L286) | Char | Ghi nhận NVT/IN | compute=_compute_gs25_gw_steps, compute_sudo=False |
| [gs25_gw_storage_step](../../custom_addons/gs25_receiving/models/guided_workflow.py#L287) | Char | Lưu kho NVT/STOR | compute=_compute_gs25_gw_steps, compute_sudo=False |
| [gs25_gw_next_step](../../custom_addons/gs25_receiving/models/guided_workflow.py#L288) | Char | Việc tiếp theo | compute=_compute_gs25_gw_steps, compute_sudo=False |
| [gs25_gw_receiving_panel](../../custom_addons/gs25_receiving/models/guided_workflow.py#L290) | Html | — | compute=_compute_gs25_gw_receiving_panel, compute_sudo=False, groups=gs25_receiving.group_receiving_user |
| [gs25_gw_count_complete](../../custom_addons/gs25_receiving/models/guided_workflow.py#L294) | Boolean | — | compute=_compute_gs25_gw_receiving_panel, compute_sudo=False |
| [gs25_gw_quality_complete](../../custom_addons/gs25_receiving/models/guided_workflow.py#L295) | Boolean | — | compute=_compute_gs25_gw_receiving_panel, compute_sudo=False |
| [gs25_gw_can_prepare_quality](../../custom_addons/gs25_receiving/models/guided_workflow.py#L296) | Boolean | — | compute=_compute_gs25_gw_receiving_panel, compute_sudo=False |

### stock.picking · StockPicking

Tệp [models/picking_exception.py:5](../../custom_addons/gs25_receiving/models/picking_exception.py#L5). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_exception_ids](../../custom_addons/gs25_receiving/models/picking_exception.py#L8) | One2many | gs25.receiving.exception · picking_id | readonly=True, copy=False |
| [gs25_exception_count](../../custom_addons/gs25_receiving/models/picking_exception.py#L9) | Integer | Hồ sơ ngoại lệ | compute=_compute_gs25_exception_count |

### gs25.receiving.expiry.policy · ReceivingExpiryPolicy

Tệp [models/quality_policy.py:4](../../custom_addons/gs25_receiving/models/quality_policy.py#L4). Khai báo model models.Model · _name=gs25.receiving.expiry.policy.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [company_id](../../custom_addons/gs25_receiving/models/quality_policy.py#L10) | Many2one | res.company · Công ty | required=True, default=lambda self: self.env.company |
| [product_id](../../custom_addons/gs25_receiving/models/quality_policy.py#L11) | Many2one | product.product · Sản phẩm | check_company=True, ondelete=cascade |
| [category_id](../../custom_addons/gs25_receiving/models/quality_policy.py#L12) | Many2one | product.category · Nhóm sản phẩm | ondelete=cascade |
| [minimum_days](../../custom_addons/gs25_receiving/models/quality_policy.py#L13) | Integer | HSD tối thiểu (ngày) | required=True |

- [_non_negative](../../custom_addons/gs25_receiving/models/quality_policy.py#L15) · CHECK(minimum_days >= 0)
- [_one_target](../../custom_addons/gs25_receiving/models/quality_policy.py#L16) · CHECK((product_id IS NOT NULL) <> (category_id IS NOT NULL))
- [_unique_product](../../custom_addons/gs25_receiving/models/quality_policy.py#L20) · UNIQUE(company_id, product_id)
- [_unique_category](../../custom_addons/gs25_receiving/models/quality_policy.py#L21) · UNIQUE(company_id, category_id)

### gs25.receiving.quality.reason · ReceivingQualityReason

Tệp [models/quality_policy.py:43](../../custom_addons/gs25_receiving/models/quality_policy.py#L43). Khai báo model models.Model · _name=gs25.receiving.quality.reason.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [name](../../custom_addons/gs25_receiving/models/quality_policy.py#L47) | Char | Nguyên nhân | required=True, translate=True |
| [active](../../custom_addons/gs25_receiving/models/quality_policy.py#L48) | Boolean | — | default=True |

### stock.picking · StockPicking

Tệp [models/receipt_stock.py:40](../../custom_addons/gs25_receiving/models/receipt_stock.py#L40). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_inventory_receipt_id](../../custom_addons/gs25_receiving/models/receipt_stock.py#L43) | Many2one | stock.picking · Phiếu tiếp nhận nguồn | readonly=True, copy=False, index=True, ondelete=restrict |
| [gs25_inventory_destination](../../custom_addons/gs25_receiving/models/receipt_stock.py#L47) | Selection | [('store', 'Lưu kho'), ('quarantine', 'Cách ly')] · Mục đích điều chuyển | readonly=True, copy=False |
| [gs25_inventory_transfer_ids](../../custom_addons/gs25_receiving/models/receipt_stock.py#L50) | One2many | stock.picking · gs25_inventory_receipt_id · Chứng từ lưu kho và cách ly | readonly=True, copy=False |
| [gs25_inventory_posted_by](../../custom_addons/gs25_receiving/models/receipt_stock.py#L54) | Many2one | res.users · Người ghi nhận nhập | readonly=True, copy=False |
| [gs25_inventory_posted_at](../../custom_addons/gs25_receiving/models/receipt_stock.py#L55) | Datetime | Thời điểm ghi nhận nhập | readonly=True, copy=False |
| [gs25_can_finish_intake](../../custom_addons/gs25_receiving/models/receipt_stock.py#L56) | Boolean | — | compute=_compute_gs25_inventory_actions |
| [gs25_can_finish_store](../../custom_addons/gs25_receiving/models/receipt_stock.py#L57) | Boolean | — | compute=_compute_gs25_inventory_actions |
| [gs25_inventory_detail](../../custom_addons/gs25_receiving/models/receipt_stock.py#L58) | Html | Chi tiết hàng điều chuyển | compute=_compute_gs25_inventory_detail |
| [gs25_intake_kind](../../custom_addons/gs25_receiving/models/receipt_stock.py#L59) | Selection | [('store', 'Ghi nhận nhập kho'), ('both', 'Ghi nhận nhập và cách ly'), ('quarantine', 'Ghi nhận cách ly'), ('physical', 'Giữ vật lý, chưa ghi tồn'), ('blocked', 'Kiểm tra điều kiện ghi nhận')] | compute=_compute_gs25_intake_kind |

### stock.move.line · StockMoveLine

Tệp [models/receipt_stock.py:646](../../custom_addons/gs25_receiving/models/receipt_stock.py#L646). Khai báo model models.Model · _inherit=stock.move.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_receiving_quality_id](../../custom_addons/gs25_receiving/models/receipt_stock.py#L649) | Many2one | gs25.receiving.quality.line · Dòng QC nguồn | readonly=True, copy=False, index=True, ondelete=restrict |

### gs25.receiving.quality.line · ReceivingQualityLine

Tệp [models/receipt_stock.py:690](../../custom_addons/gs25_receiving/models/receipt_stock.py#L690). Khai báo model models.Model · _inherit=gs25.receiving.quality.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_sale_qty](../../custom_addons/gs25_receiving/models/receipt_stock.py#L693) | Float | Đủ căn cứ nhập bán | readonly=True, digits=Product Unit |
| [gs25_quarantine_qty](../../custom_addons/gs25_receiving/models/receipt_stock.py#L694) | Float | Đã chuyển tồn cách ly | readonly=True, digits=Product Unit |
| [gs25_unposted_qty](../../custom_addons/gs25_receiving/models/receipt_stock.py#L695) | Float | Giữ vật lý, chưa ghi tồn | readonly=True, digits=Product Unit |

### gs25.receiving.exception.line · ReceivingExceptionLine

Tệp [models/receipt_stock.py:704](../../custom_addons/gs25_receiving/models/receipt_stock.py#L704). Khai báo model models.Model · _inherit=gs25.receiving.exception.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [isolation_picking_id](../../custom_addons/gs25_receiving/models/receipt_stock.py#L707) | Many2one | stock.picking · Chứng từ điều chuyển cách ly | readonly=True, copy=False, ondelete=restrict |
| [posted_isolation_qty](../../custom_addons/gs25_receiving/models/receipt_stock.py#L710) | Float | Lượng đã chuyển tồn cách ly | readonly=True, digits=Product Unit |

### ir.attachment · ReceivingAttachment

Tệp [models/receiving_evidence.py:9](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L9). Khai báo model models.Model · _inherit=ir.attachment.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_count_video](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L12) | Boolean | — | copy=False, readonly=True |
| [gs25_quality_evidence](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L13) | Boolean | — | copy=False, readonly=True |

### stock.picking · ReceivingPickingEvidence

Tệp [models/receiving_evidence.py:90](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L90). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_count_video_ids](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L93) | Many2many | ir.attachment · gs25_picking_count_video_rel · picking_id · Video kiểm đếm | readonly=True, copy=False |
| [gs25_can_add_count_video](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L97) | Boolean | — | compute=_compute_gs25_can_add_count_video |
| [gs25_count_progress](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L98) | Char | Tiến độ kiểm đếm | compute=_compute_gs25_count_progress |

### CASE · ReceivingExceptionEvidence

Tệp [models/receiving_evidence.py:164](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L164). Khai báo model models.Model · _inherit=CASE.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_submitted_video_ids](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L167) | Many2many | ir.attachment · gs25_exception_count_video_rel · exception_id · Video kiểm đếm đã gửi | readonly=True, copy=False |
| [gs25_submitted_qc_ids](../../custom_addons/gs25_receiving/models/receiving_evidence.py#L171) | Many2many | ir.attachment · gs25_exception_qc_evidence_rel · exception_id · Minh chứng QC đã gửi | readonly=True, copy=False |

### gs25.receiving.exception · ReceivingException

Tệp [models/receiving_exception.py:35](../../custom_addons/gs25_receiving/models/receiving_exception.py#L35). Khai báo model models.Model · _name=gs25.receiving.exception · _inherit=['mail.thread'].

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [name](../../custom_addons/gs25_receiving/models/receiving_exception.py#L41) | Char | Mã hồ sơ | readonly=True, copy=False, index=True |
| [kind](../../custom_addons/gs25_receiving/models/receiving_exception.py#L42) | Selection | [('sl', 'Sai lệch số lượng'), ('kd', 'Hàng không đạt')] · Loại hồ sơ | required=True, readonly=True, index=True |
| [picking_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L44) | Many2one | stock.picking · Phiếu nhập / chuyến nhận | required=True, readonly=True, ondelete=restrict, index=True |
| [proposal_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L46) | Many2one | gs25.replenishment.proposal · Đề xuất | readonly=True, ondelete=restrict |
| [dispatch_ids](../../custom_addons/gs25_receiving/models/receiving_exception.py#L47) | Many2many | stock.picking · Phiếu xuất DW | readonly=True |
| [company_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L48) | Many2one | — | related=picking_id.company_id, store=True, index=True |
| [store_warehouse_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L49) | Many2one | stock.warehouse · Cửa hàng | readonly=True, ondelete=restrict |
| [central_warehouse_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L50) | Many2one | stock.warehouse · Kho tổng | readonly=True, ondelete=restrict |
| [owner_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L51) | Many2one | res.users · Người phụ trách | readonly=True |
| [state](../../custom_addons/gs25_receiving/models/receiving_exception.py#L52) | Selection | [('draft', 'Bản nháp'), ('submitted', 'Chờ quản lý xác nhận'), ('supplement', 'Cần bổ sung'), ('confirmed', 'Đã xác nhận'), ('sent_dw', 'Chờ phản hồi kho tổng'), ('cancelled', 'Đã hủy')] · Trạng thái | default=draft, required=True, readonly=True, index=True |
| [revision](../../custom_addons/gs25_receiving/models/receiving_exception.py#L56) | Integer | Phiên bản hồ sơ | readonly=True |
| [count_revision](../../custom_addons/gs25_receiving/models/receiving_exception.py#L57) | Integer | Lần kiểm đếm | readonly=True |
| [quality_revision](../../custom_addons/gs25_receiving/models/receiving_exception.py#L58) | Integer | Lần QC | readonly=True |
| [line_ids](../../custom_addons/gs25_receiving/models/receiving_exception.py#L59) | One2many | gs25.receiving.exception.line · exception_id · Chi tiết và lịch sử | — |
| [first_submitted_at](../../custom_addons/gs25_receiving/models/receiving_exception.py#L60) | Datetime | Gửi lần đầu | readonly=True, copy=False |
| [last_submitted_by](../../custom_addons/gs25_receiving/models/receiving_exception.py#L61) | Many2one | res.users · Người gửi gần nhất | readonly=True |
| [confirmed_by](../../custom_addons/gs25_receiving/models/receiving_exception.py#L62) | Many2one | res.users · Người xác nhận | readonly=True |
| [confirmed_at](../../custom_addons/gs25_receiving/models/receiving_exception.py#L63) | Datetime | Xác nhận lúc | readonly=True |
| [forwarded_by](../../custom_addons/gs25_receiving/models/receiving_exception.py#L64) | Many2one | res.users · Người chuyển DW | readonly=True |
| [forwarded_at](../../custom_addons/gs25_receiving/models/receiving_exception.py#L65) | Datetime | Chuyển DW lúc | readonly=True |
| [cancelled_by](../../custom_addons/gs25_receiving/models/receiving_exception.py#L66) | Many2one | res.users · Người hủy | readonly=True |
| [cancelled_at](../../custom_addons/gs25_receiving/models/receiving_exception.py#L67) | Datetime | Hủy lúc | readonly=True |
| [cancel_reason](../../custom_addons/gs25_receiving/models/receiving_exception.py#L68) | Text | Lý do hủy | readonly=True |
| [supplement_reason](../../custom_addons/gs25_receiving/models/receiving_exception.py#L69) | Text | Lý do yêu cầu bổ sung | readonly=True, copy=False |
| [supplement_request](../../custom_addons/gs25_receiving/models/receiving_exception.py#L70) | Text | Yêu cầu bổ sung của quản lý | compute=_compute_supplement_request |
| [verified_recount_pending](../../custom_addons/gs25_receiving/models/receiving_exception.py#L71) | Boolean | Đang kiểm đếm lại theo đối soát | readonly=True, copy=False |
| [verified_recount_revision](../../custom_addons/gs25_receiving/models/receiving_exception.py#L72) | Integer | Lần đếm lại đã đối soát | readonly=True, copy=False |
| [submission_history](../../custom_addons/gs25_receiving/models/receiving_exception.py#L73) | Json | — | readonly=True, copy=False |
| [can_edit](../../custom_addons/gs25_receiving/models/receiving_exception.py#L74) | Boolean | — | compute=_compute_actions |
| [can_submit](../../custom_addons/gs25_receiving/models/receiving_exception.py#L75) | Boolean | — | compute=_compute_submit_actions |
| [missing_submission_reason](../../custom_addons/gs25_receiving/models/receiving_exception.py#L76) | Boolean | — | compute=_compute_submit_actions |
| [can_manage](../../custom_addons/gs25_receiving/models/receiving_exception.py#L77) | Boolean | — | compute=_compute_actions |
| [can_cancel](../../custom_addons/gs25_receiving/models/receiving_exception.py#L78) | Boolean | — | compute=_compute_actions |
| [stale](../../custom_addons/gs25_receiving/models/receiving_exception.py#L79) | Boolean | Kết quả nguồn đã lỗi thời | compute=_compute_actions |

- [_unique_receipt_kind](../../custom_addons/gs25_receiving/models/receiving_exception.py#L81) · UNIQUE(picking_id, kind)
- [_unique_name](../../custom_addons/gs25_receiving/models/receiving_exception.py#L82) · UNIQUE(name)

### gs25.receiving.exception.line · ReceivingExceptionLine

Tệp [models/receiving_exception.py:409](../../custom_addons/gs25_receiving/models/receiving_exception.py#L409). Khai báo model models.Model · _name=gs25.receiving.exception.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [exception_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L415) | Many2one | gs25.receiving.exception · Hồ sơ | required=True, ondelete=restrict, index=True, readonly=True |
| [revision](../../custom_addons/gs25_receiving/models/receiving_exception.py#L417) | Integer | Phiên bản | required=True, readonly=True |
| [count_line_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L418) | Many2one | gs25.receiving.count.line · Dòng kiểm đếm | required=True, readonly=True, ondelete=restrict |
| [quality_line_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L420) | Many2one | gs25.receiving.quality.line · Dòng QC | readonly=True, ondelete=restrict |
| [source_move_line_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L421) | Many2one | Dòng xuất nguồn | related=count_line_id.source_move_line_id |
| [kind](../../custom_addons/gs25_receiving/models/receiving_exception.py#L422) | Selection | [('shortage', 'Thiếu hàng'), ('excess', 'Thừa hàng'), ('wrong', 'Sai sản phẩm'), ('extra', 'Hàng ngoài danh sách'), ('quality', 'Không đạt hoặc chờ xác minh')] · Ngoại lệ | required=True, readonly=True |
| [product_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L426) | Many2one | product.product · Sản phẩm | required=True, readonly=True, ondelete=restrict |
| [expected_product_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L427) | Many2one | Sản phẩm dự kiến | related=count_line_id.expected_product_id |
| [uom_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L428) | Many2one | uom.uom · Đơn vị ngoại lệ | required=True, readonly=True, ondelete=restrict |
| [expected_uom_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L429) | Many2one | Đơn vị DW xuất | related=count_line_id.expected_uom_id |
| [lot_id](../../custom_addons/gs25_receiving/models/receiving_exception.py#L430) | Many2one | stock.lot · Lô đã xác minh | readonly=True, ondelete=restrict |
| [observed_lot](../../custom_addons/gs25_receiving/models/receiving_exception.py#L431) | Char | Lô quan sát | readonly=True |
| [expiration_snapshot](../../custom_addons/gs25_receiving/models/receiving_exception.py#L432) | Datetime | HSD tại lúc QC | readonly=True |
| [ordered_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L433) | Float | Đặt trên DX | related=count_line_id.ordered_qty |
| [dx_unshipped_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L434) | Float | Lượng DX chưa bàn giao | related=count_line_id.dx_unshipped_qty |
| [shipped_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L435) | Float | DW xuất theo chứng từ chuyến | related=count_line_id.shipped_qty |
| [counted_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L436) | Float | NVT thực đếm | related=count_line_id.counted_qty |
| [accepted_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L437) | Float | QC đạt dự kiến | related=quality_line_id.accepted_qty |
| [failed_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L438) | Float | Không đạt | related=quality_line_id.failed_qty |
| [verification_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L439) | Float | Chờ xác minh | related=quality_line_id.verification_qty |
| [quantity](../../custom_addons/gs25_receiving/models/receiving_exception.py#L440) | Float | Số lượng ngoại lệ | required=True, readonly=True, digits=Product Unit |
| [recorded_by](../../custom_addons/gs25_receiving/models/receiving_exception.py#L441) | Many2one | res.users · Người ghi nhận kết quả nguồn | readonly=True |
| [recorded_at](../../custom_addons/gs25_receiving/models/receiving_exception.py#L442) | Datetime | Thời điểm ghi nhận | readonly=True |
| [split_quality_reason_ids](../../custom_addons/gs25_receiving/models/receiving_exception.py#L443) | Many2many | gs25.receiving.quality.reason · Nguyên nhân theo nhóm QC | readonly=True |
| [quality_reason_ids](../../custom_addons/gs25_receiving/models/receiving_exception.py#L445) | Many2many | gs25.receiving.quality.reason · Lý do QC | compute=_compute_quality_reason_ids, compute_sudo=True |
| [source_note](../../custom_addons/gs25_receiving/models/receiving_exception.py#L447) | Text | Ghi chú của kết quả nguồn | readonly=True |
| [source_evidence_ids](../../custom_addons/gs25_receiving/models/receiving_exception.py#L448) | Many2many | Tệp bằng chứng QC | related=quality_line_id.evidence_ids |
| [reason](../../custom_addons/gs25_receiving/models/receiving_exception.py#L449) | Char | Lý do hồ sơ | — |
| [manager_supplement_request](../../custom_addons/gs25_receiving/models/receiving_exception.py#L450) | Text | Yêu cầu bổ sung của quản lý | related=exception_id.supplement_request, compute_sudo=False |
| [note](../../custom_addons/gs25_receiving/models/receiving_exception.py#L452) | Text | Giải trình bổ sung | — |
| [evidence_ids](../../custom_addons/gs25_receiving/models/receiving_exception.py#L453) | Many2many | ir.attachment · Tệp bằng chứng bổ sung | — |
| [hold_kind](../../custom_addons/gs25_receiving/models/receiving_exception.py#L454) | Selection | [('rejected', 'Hàng không đạt'), ('verify', 'Hàng chờ xác minh')] · Loại cách ly | readonly=True |
| [isolated_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L456) | Float | Đã tách riêng vật lý | readonly=True, digits=Product Unit |
| [isolated_by](../../custom_addons/gs25_receiving/models/receiving_exception.py#L457) | Many2one | res.users · Người tách riêng | readonly=True |
| [isolated_at](../../custom_addons/gs25_receiving/models/receiving_exception.py#L458) | Datetime | Thời điểm tách riêng | readonly=True |
| [isolated_note](../../custom_addons/gs25_receiving/models/receiving_exception.py#L459) | Text | Ghi chú cách ly | readonly=True |
| [isolation_evidence_ids](../../custom_addons/gs25_receiving/models/receiving_exception.py#L460) | Many2many | ir.attachment · gs25_exception_isolation_attachment_rel · line_id · Bằng chứng cách ly | readonly=True |
| [stock_isolation_state](../../custom_addons/gs25_receiving/models/receiving_exception.py#L464) | Selection | [('pending', 'Chưa ghi nhận tồn Odoo'), ('done', 'Đã điều chuyển tồn')] · Điều chuyển cách ly | default=pending, readonly=True |
| [overlap_status](../../custom_addons/gs25_receiving/models/receiving_exception.py#L466) | Selection | [('none', 'Không liên quan SL'), ('pending', 'Cần xác minh phần trùng'), ('verified', 'Đã xác minh phần trùng')] · Đối chiếu với SL | readonly=True, default=none |
| [overlap_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L470) | Float | Lượng trùng đã xác minh | readonly=True, digits=Product Unit |
| [plan_ids](../../custom_addons/gs25_receiving/models/receiving_exception.py#L471) | One2many | gs25.receiving.exception.plan · line_id · Phương án đề xuất | — |
| [allocated_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L472) | Float | Đã phân bổ phương án | compute=_compute_quantities, digits=Product Unit |
| [unallocated_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L473) | Float | Chưa phân bổ | compute=_compute_quantities, digits=Product Unit |
| [executed_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L474) | Float | Đã thực hiện | compute=_compute_quantities, digits=Product Unit |
| [remaining_qty](../../custom_addons/gs25_receiving/models/receiving_exception.py#L475) | Float | Còn phải xử lý | compute=_compute_quantities, digits=Product Unit |
| [can_edit](../../custom_addons/gs25_receiving/models/receiving_exception.py#L476) | Boolean | — | compute=_compute_line_actions |
| [can_isolate](../../custom_addons/gs25_receiving/models/receiving_exception.py#L477) | Boolean | — | compute=_compute_line_actions |
| [can_adjust_isolation](../../custom_addons/gs25_receiving/models/receiving_exception.py#L478) | Boolean | — | compute=_compute_line_actions |
| [can_plan](../../custom_addons/gs25_receiving/models/receiving_exception.py#L479) | Boolean | — | compute=_compute_line_actions |
| [can_view_plans](../../custom_addons/gs25_receiving/models/receiving_exception.py#L480) | Boolean | — | compute=_compute_line_actions |
| [reason_missing](../../custom_addons/gs25_receiving/models/receiving_exception.py#L481) | Boolean | Thiếu lý do bắt buộc | compute=_compute_reason_missing |

- [_unique_source_bucket](../../custom_addons/gs25_receiving/models/receiving_exception.py#L493) · (exception_id, revision, count_line_id, COALESCE(hold_kind, ''))

### gs25.receiving.dispatch.allocation · ReceivingDispatchAllocation

Tệp [models/receiving_line.py:15](../../custom_addons/gs25_receiving/models/receiving_line.py#L15). Khai báo model models.Model · _name=gs25.receiving.dispatch.allocation.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [source_move_line_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L20) | Many2one | stock.move.line | required=True, ondelete=restrict |
| [allocated_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L21) | Float | — | digits=Product Unit, required=True |

- [_unique_source](../../custom_addons/gs25_receiving/models/receiving_line.py#L23) · UNIQUE(source_move_line_id)

### gs25.receiving.count.line · ReceivingCountLine

Tệp [models/receiving_line.py:48](../../custom_addons/gs25_receiving/models/receiving_line.py#L48). Khai báo model models.Model · _name=gs25.receiving.count.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [picking_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L60) | Many2one | stock.picking · Phiếu tiếp nhận | required=True, ondelete=restrict, index=True |
| [company_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L61) | Many2one | — | related=picking_id.company_id, store=True |
| [revision](../../custom_addons/gs25_receiving/models/receiving_line.py#L62) | Integer | Lần kiểm đếm | readonly=True, required=True |
| [receipt_move_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L63) | Many2one | stock.move · Dòng nhập | readonly=True, ondelete=restrict |
| [source_move_line_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L64) | Many2one | stock.move.line · Dòng xuất | readonly=True, ondelete=restrict |
| [dispatch_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L65) | Many2one | Phiếu xuất | related=source_move_line_id.picking_id |
| [source_lot_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L66) | Many2one | stock.lot · Lô kho tổng xuất | readonly=True, ondelete=restrict |
| [source_expiration](../../custom_addons/gs25_receiving/models/receiving_line.py#L67) | Datetime | HSD tại lúc tiếp nhận | readonly=True |
| [expected_product_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L68) | Many2one | product.product · Sản phẩm dự kiến | readonly=True, ondelete=restrict |
| [expected_product_code](../../custom_addons/gs25_receiving/models/receiving_line.py#L69) | Char | Mã sản phẩm | related=expected_product_id.default_code |
| [actual_product_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L70) | Many2one | product.product · Sản phẩm thực nhận | required=True, check_company=True, ondelete=restrict |
| [uom_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L71) | Many2one | uom.uom · Đơn vị thực nhận | readonly=True, required=True, ondelete=restrict |
| [expected_uom_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L72) | Many2one | uom.uom · Đơn vị dự kiến | readonly=True, ondelete=restrict |
| [ordered_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L73) | Float | Số lượng đã đặt trên DX | readonly=True, digits=Product Unit |
| [shipped_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L74) | Float | DW xuất theo chứng từ chuyến | readonly=True, digits=Product Unit |
| [counted_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L75) | Float | Số lượng thực đếm | digits=Product Unit |
| [dx_unshipped_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L76) | Float | Lượng DX chưa bàn giao | compute=_compute_dx_unshipped_qty, digits=Product Unit |
| [is_counted](../../custom_addons/gs25_receiving/models/receiving_line.py#L78) | Boolean | Đã kiểm đếm | default=False |
| [note](../../custom_addons/gs25_receiving/models/receiving_line.py#L79) | Text | Ghi chú | — |
| [difference_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L80) | Float | Chênh lệch | compute=_compute_difference, store=True, digits=Product Unit |
| [result](../../custom_addons/gs25_receiving/models/receiving_line.py#L81) | Selection | [('pending', 'Chưa đếm'), ('matched', 'Khớp'), ('shortage', 'Thiếu'), ('excess', 'Thừa'), ('wrong', 'Sai sản phẩm'), ('extra', 'Ngoài danh sách'), ('not_received', 'Ngoài danh sách, không thực nhận')] · Kết quả | compute=_compute_difference, store=True |
| [counted_by](../../custom_addons/gs25_receiving/models/receiving_line.py#L86) | Many2one | res.users · Người xác nhận | readonly=True, copy=False |
| [counted_at](../../custom_addons/gs25_receiving/models/receiving_line.py#L87) | Datetime | Ngày xác nhận | readonly=True, copy=False |
| [can_edit](../../custom_addons/gs25_receiving/models/receiving_line.py#L88) | Boolean | — | compute=_compute_can_edit |

### gs25.receiving.quality.line · ReceivingQualityLine

Tệp [models/receiving_line.py:243](../../custom_addons/gs25_receiving/models/receiving_line.py#L243). Khai báo model models.Model · _name=gs25.receiving.quality.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [count_line_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L253) | Many2one | gs25.receiving.count.line · Dòng kiểm đếm | required=True, ondelete=restrict |
| [picking_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L254) | Many2one | Phiếu tiếp nhận | related=count_line_id.picking_id, store=True, index=True |
| [company_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L255) | Many2one | — | related=count_line_id.company_id, store=True |
| [revision](../../custom_addons/gs25_receiving/models/receiving_line.py#L256) | Integer | Lần kiểm tra | readonly=True, required=True |
| [product_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L257) | Many2one | Sản phẩm | related=count_line_id.actual_product_id |
| [uom_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L258) | Many2one | Đơn vị | related=count_line_id.uom_id |
| [counted_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L259) | Float | Số lượng thực nhận | related=count_line_id.counted_qty |
| [lot_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L260) | Many2one | Lô kho tổng xuất | related=count_line_id.source_lot_id |
| [lot_check](../../custom_addons/gs25_receiving/models/receiving_line.py#L261) | Selection | [('pending', 'Chưa xác minh'), ('match', 'Khớp lô'), ('missing', 'Thiếu lô'), ('wrong', 'Sai lô'), ('na', 'Không áp dụng')] · Xác minh lô | default=pending, required=True |
| [observed_lot](../../custom_addons/gs25_receiving/models/receiving_line.py#L265) | Char | Mã lô quan sát | — |
| [expiration_snapshot](../../custom_addons/gs25_receiving/models/receiving_line.py#L266) | Datetime | HSD khi xác nhận | readonly=True |
| [minimum_shelf_life_days](../../custom_addons/gs25_receiving/models/receiving_line.py#L267) | Integer | Ngưỡng HSD áp dụng (ngày) | readonly=True |
| [remaining_shelf_life_days](../../custom_addons/gs25_receiving/models/receiving_line.py#L268) | Integer | HSD còn lại (ngày) | readonly=True |
| [packaging](../../custom_addons/gs25_receiving/models/receiving_line.py#L269) | Selection | [('ok', 'Đạt'), ('issue', 'Có lỗi')] · Bao bì | — |
| [seal](../../custom_addons/gs25_receiving/models/receiving_line.py#L270) | Selection | [('ok', 'Đạt'), ('issue', 'Có lỗi'), ('na', 'Không áp dụng')] · Tem, niêm phong | — |
| [condition](../../custom_addons/gs25_receiving/models/receiving_line.py#L271) | Selection | [('ok', 'Đạt'), ('issue', 'Có lỗi')] · Tình trạng hàng | — |
| [storage](../../custom_addons/gs25_receiving/models/receiving_line.py#L272) | Selection | [('ok', 'Đạt'), ('issue', 'Có lỗi'), ('na', 'Không áp dụng')] · Điều kiện bảo quản | — |
| [accepted_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L273) | Float | Số lượng đạt | digits=Product Unit |
| [rejected_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L274) | Float | Số lượng không đạt hoặc chờ xác minh | digits=Product Unit |
| [explicit_split](../../custom_addons/gs25_receiving/models/receiving_line.py#L275) | Boolean | — | readonly=True |
| [explicit_verification_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L276) | Float | — | readonly=True, digits=Product Unit |
| [failed_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L277) | Float | Không đạt | compute=_compute_qc_quantity_split, readonly=False, digits=Product Unit |
| [verification_qty](../../custom_addons/gs25_receiving/models/receiving_line.py#L278) | Float | Chờ xác minh | compute=_compute_qc_quantity_split, readonly=False, digits=Product Unit |
| [reason_ids](../../custom_addons/gs25_receiving/models/receiving_line.py#L280) | Many2many | gs25.receiving.quality.reason · Nguyên nhân | — |
| [reason_allocation_ids](../../custom_addons/gs25_receiving/models/receiving_line.py#L281) | One2many | gs25.receiving.quality.reason.allocation · quality_id · Phân bổ nguyên nhân | — |
| [note](../../custom_addons/gs25_receiving/models/receiving_line.py#L283) | Text | Ghi chú và bằng chứng quan sát | — |
| [evidence_ids](../../custom_addons/gs25_receiving/models/receiving_line.py#L284) | Many2many | ir.attachment · Tệp bằng chứng | — |
| [checked_by](../../custom_addons/gs25_receiving/models/receiving_line.py#L285) | Many2one | res.users · Người xác nhận | readonly=True |
| [checked_at](../../custom_addons/gs25_receiving/models/receiving_line.py#L286) | Datetime | Ngày xác nhận | readonly=True |
| [result](../../custom_addons/gs25_receiving/models/receiving_line.py#L287) | Selection | [('pending', 'Chưa kiểm tra'), ('passed', 'Đạt toàn bộ'), ('partial', 'Đạt một phần'), ('failed', 'Không đạt toàn bộ')] · Kết quả | compute=_compute_result |
| [result_display](../../custom_addons/gs25_receiving/models/receiving_line.py#L291) | Selection | [('pending', 'Chưa kiểm tra'), ('passed', 'Đạt toàn bộ'), ('partial', 'Đạt một phần'), ('failed', 'Không đạt toàn bộ'), ('verification', 'Chờ xác minh')] · Kết quả | compute=_compute_result_display |
| [can_edit](../../custom_addons/gs25_receiving/models/receiving_line.py#L295) | Boolean | — | compute=_compute_can_edit |
| [source_expiration](../../custom_addons/gs25_receiving/models/receiving_line.py#L296) | Datetime | HSD lúc tiếp nhận | related=count_line_id.source_expiration |
| [expiry_status](../../custom_addons/gs25_receiving/models/receiving_line.py#L297) | Selection | [('ok', 'Đủ điều kiện HSD'), ('expired', 'Đã hết hạn'), ('short', 'Dưới ngưỡng tiếp nhận'), ('missing', 'Thiếu HSD'), ('different', 'HSD khác lúc tiếp nhận'), ('na', 'Không áp dụng')] · Điều kiện HSD | compute=_compute_expiry_status |

- [_unique_revision](../../custom_addons/gs25_receiving/models/receiving_line.py#L343) · UNIQUE(count_line_id, revision)

### gs25.receiving.quality.reason.allocation · QualityReasonAllocation

Tệp [models/receiving_line.py:570](../../custom_addons/gs25_receiving/models/receiving_line.py#L570). Khai báo model models.Model · _name=gs25.receiving.quality.reason.allocation.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [quality_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L575) | Many2one | gs25.receiving.quality.line | required=True, ondelete=restrict, index=True |
| [company_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L576) | Many2one | — | related=quality_id.company_id, store=True |
| [bucket](../../custom_addons/gs25_receiving/models/receiving_line.py#L577) | Selection | [('rejected', 'Không đạt'), ('verify', 'Chờ xác minh')] · Nhóm kết quả | required=True |
| [reason_id](../../custom_addons/gs25_receiving/models/receiving_line.py#L579) | Many2one | gs25.receiving.quality.reason · Nguyên nhân | required=True, ondelete=restrict |
| [quantity](../../custom_addons/gs25_receiving/models/receiving_line.py#L580) | Float | Số lượng | required=True, digits=Product Unit |

- [_one_reason](../../custom_addons/gs25_receiving/models/receiving_line.py#L582) · UNIQUE(quality_id, bucket, reason_id)

### gs25.receiving.resolution.policy · ReceivingResolutionPolicy

Tệp [models/receiving_reminder.py:8](../../custom_addons/gs25_receiving/models/receiving_reminder.py#L8). Khai báo model models.Model · _inherit=gs25.receiving.resolution.policy.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [sla_reminder_lead_minutes](../../custom_addons/gs25_receiving/models/receiving_reminder.py#L11) | Integer | Nhắc trước hạn SLA (phút, 0 = chỉ nhắc đến hoặc quá hạn) | — |
| [quarantine_reminder_minutes](../../custom_addons/gs25_receiving/models/receiving_reminder.py#L12) | Integer | Nhắc tồn cách ly sau (phút, 0 = tắt) | — |

- [_nonnegative_reminder_minutes](../../custom_addons/gs25_receiving/models/receiving_reminder.py#L14) · CHECK(sla_reminder_lead_minutes >= 0 AND quarantine_reminder_minutes >= 0)

### gs25.receiving.reminder · ReceivingReminder

Tệp [models/receiving_reminder.py:20](../../custom_addons/gs25_receiving/models/receiving_reminder.py#L20). Khai báo model models.Model · _name=gs25.receiving.reminder.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [key](../../custom_addons/gs25_receiving/models/receiving_reminder.py#L25) | Char | — | required=True |
| [signature](../../custom_addons/gs25_receiving/models/receiving_reminder.py#L26) | Char | — | required=True |

- [_unique_key](../../custom_addons/gs25_receiving/models/receiving_reminder.py#L27) · UNIQUE(key)

### gs25.receiving.report · ReceivingReport

Tệp [models/receiving_report.py:12](../../custom_addons/gs25_receiving/models/receiving_report.py#L12). Khai báo model models.AbstractModel · _name=gs25.receiving.report · _auto=False.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [company_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L18) | Many2one | res.company · Công ty | — |
| [warehouse_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L19) | Many2one | stock.warehouse · Cửa hàng | — |

### gs25.receiving.report.receipt · ReceiptReport

Tệp [models/receiving_report.py:33](../../custom_addons/gs25_receiving/models/receiving_report.py#L33). Khai báo model models.Model · _name=gs25.receiving.report.receipt · _inherit=gs25.receiving.report · _auto=False.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [picking_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L51) | Many2one | stock.picking · Phiếu nhập | — |
| [dx_name](../../custom_addons/gs25_receiving/models/receiving_report.py#L52) | Char | Mã DX | — |
| [scheduled_date](../../custom_addons/gs25_receiving/models/receiving_report.py#L53) | Datetime | Ngày dự kiến | — |
| [received_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L54) | Datetime | Tiếp nhận lúc | — |
| [done_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L55) | Datetime | Hoàn tất chứng từ nhập | — |
| [received_by](../../custom_addons/gs25_receiving/models/receiving_report.py#L56) | Many2one | res.users · Người tiếp nhận | — |
| [posted_by](../../custom_addons/gs25_receiving/models/receiving_report.py#L57) | Many2one | res.users · Người ghi nhận nhập | — |
| [state](../../custom_addons/gs25_receiving/models/receiving_report.py#L58) | Selection | _selection('stock.picking', 'state') · Trạng thái phiếu kho | — |
| [receiving_state](../../custom_addons/gs25_receiving/models/receiving_report.py#L59) | Selection | _selection('stock.picking', 'gs25_receiving_state') · Tiến độ tiếp nhận | — |
| [count_state](../../custom_addons/gs25_receiving/models/receiving_report.py#L60) | Selection | — | related=picking_id.gs25_count_state, compute_sudo=False |
| [quality_state](../../custom_addons/gs25_receiving/models/receiving_report.py#L61) | Selection | — | related=picking_id.gs25_quality_state, compute_sudo=False |
| [receipt_count](../../custom_addons/gs25_receiving/models/receiving_report.py#L62) | Integer | Số phiếu nhập | — |
| [sl_count](../../custom_addons/gs25_receiving/models/receiving_report.py#L63) | Integer | Số phiếu có sai lệch | — |
| [kd_count](../../custom_addons/gs25_receiving/models/receiving_report.py#L64) | Integer | Số phiếu có hàng không đạt / chờ xác minh | — |

### gs25.receiving.report.count · CountReport

Tệp [models/receiving_report.py:88](../../custom_addons/gs25_receiving/models/receiving_report.py#L88). Khai báo model models.Model · _name=gs25.receiving.report.count · _inherit=gs25.receiving.report · _auto=False.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [count_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L102) | Many2one | gs25.receiving.count.line · Dòng kiểm đếm | — |
| [picking_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L103) | Many2one | stock.picking · Phiếu nhập | — |
| [dispatch_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L104) | Many2one | — | related=count_id.dispatch_id, compute_sudo=False |
| [lot_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L105) | Many2one | — | related=count_id.source_lot_id, compute_sudo=False |
| [counted_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L106) | Datetime | Xác nhận kiểm đếm lúc | — |
| [revision](../../custom_addons/gs25_receiving/models/receiving_report.py#L107) | Integer | Lần kiểm đếm | aggregator=None |
| [is_current](../../custom_addons/gs25_receiving/models/receiving_report.py#L108) | Boolean | Phiên bản hiện hành | — |
| [expected_product_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L109) | Many2one | — | related=count_id.expected_product_id, compute_sudo=False |
| [product_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L110) | Many2one | product.product · Sản phẩm thực nhận | — |
| [expected_uom_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L111) | Many2one | — | related=count_id.expected_uom_id, compute_sudo=False |
| [uom_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L112) | Many2one | uom.uom · Đơn vị thực nhận | — |
| [ordered_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L113) | Float | Đặt trên DX (tham chiếu) | related=count_id.ordered_qty, compute_sudo=False, aggregator=None |
| [shipped_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L115) | Float | — | related=count_id.shipped_qty, compute_sudo=False, aggregator=None |
| [counted_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L116) | Float | — | related=count_id.counted_qty, compute_sudo=False, aggregator=None |
| [result](../../custom_addons/gs25_receiving/models/receiving_report.py#L117) | Selection | _selection('gs25.receiving.count.line', 'result') · Kết quả kiểm đếm | — |
| [shortage_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L118) | Float | Thiếu (đơn vị dự kiến) | digits=Product Unit, aggregator=None |
| [excess_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L119) | Float | Thừa | digits=Product Unit, aggregator=None |
| [wrong_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L120) | Float | Giao sai | digits=Product Unit, aggregator=None |
| [extra_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L121) | Float | Ngoài danh sách | digits=Product Unit, aggregator=None |
| [case_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L122) | Many2one | gs25.receiving.exception · Hồ sơ SL | — |
| [case_state](../../custom_addons/gs25_receiving/models/receiving_report.py#L123) | Selection | — | related=case_id.state, compute_sudo=False |
| [case_revision](../../custom_addons/gs25_receiving/models/receiving_report.py#L124) | Integer | Phiên bản hồ sơ SL | aggregator=None |

### gs25.receiving.report.quality · QualityReport

Tệp [models/receiving_report.py:150](../../custom_addons/gs25_receiving/models/receiving_report.py#L150). Khai báo model models.Model · _name=gs25.receiving.report.quality · _inherit=gs25.receiving.report · _auto=False.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [quality_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L165) | Many2one | gs25.receiving.quality.line · Dòng QC | — |
| [picking_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L166) | Many2one | stock.picking · Phiếu nhập | — |
| [product_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L167) | Many2one | product.product · Sản phẩm | — |
| [uom_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L168) | Many2one | uom.uom · Đơn vị | — |
| [lot_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L169) | Many2one | — | related=quality_id.lot_id, compute_sudo=False |
| [observed_lot](../../custom_addons/gs25_receiving/models/receiving_report.py#L170) | Char | — | related=quality_id.observed_lot, compute_sudo=False |
| [expiration](../../custom_addons/gs25_receiving/models/receiving_report.py#L171) | Datetime | — | related=quality_id.expiration_snapshot, compute_sudo=False |
| [checked_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L172) | Datetime | Xác nhận QC lúc | — |
| [checked_by](../../custom_addons/gs25_receiving/models/receiving_report.py#L173) | Many2one | — | related=quality_id.checked_by, compute_sudo=False |
| [revision](../../custom_addons/gs25_receiving/models/receiving_report.py#L174) | Integer | Lần QC | aggregator=None |
| [is_current](../../custom_addons/gs25_receiving/models/receiving_report.py#L175) | Boolean | Phiên bản hiện hành | — |
| [inspected_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L176) | Float | Đã kiểm tra | digits=Product Unit, aggregator=None |
| [accepted_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L177) | Float | Đạt | digits=Product Unit, aggregator=None |
| [rejected_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L178) | Float | Không đạt | digits=Product Unit, aggregator=None |
| [pending_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L179) | Float | Chờ xác minh | digits=Product Unit, aggregator=None |
| [result_display](../../custom_addons/gs25_receiving/models/receiving_report.py#L180) | Selection | — | related=quality_id.result_display, compute_sudo=False |
| [reason_ids](../../custom_addons/gs25_receiving/models/receiving_report.py#L181) | Many2many | — | related=quality_id.reason_ids, compute_sudo=False |
| [case_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L182) | Many2one | gs25.receiving.exception · Hồ sơ KĐ | — |

### gs25.receiving.report.quality.rate · QualityRateReport

Tệp [models/receiving_report.py:210](../../custom_addons/gs25_receiving/models/receiving_report.py#L210). Khai báo model models.Model · _name=gs25.receiving.report.quality.rate · _inherit=gs25.receiving.report · _auto=False.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [month](../../custom_addons/gs25_receiving/models/receiving_report.py#L219) | Date | Tháng QC (giờ Việt Nam) | — |
| [product_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L220) | Many2one | product.product · Sản phẩm | — |
| [uom_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L221) | Many2one | uom.uom · Đơn vị | — |
| [inspected_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L222) | Float | Đã kiểm tra | digits=Product Unit, aggregator=None |
| [accepted_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L223) | Float | Đạt | digits=Product Unit, aggregator=None |
| [acceptance_rate](../../custom_addons/gs25_receiving/models/receiving_report.py#L224) | Float | Tỷ lệ đạt (%) | digits=(16, 2), aggregator=None |

### gs25.receiving.report.exception · ExceptionReport

Tệp [models/receiving_report.py:238](../../custom_addons/gs25_receiving/models/receiving_report.py#L238). Khai báo model models.Model · _name=gs25.receiving.report.exception · _inherit=gs25.receiving.report · _auto=False.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [line_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L252) | Many2one | gs25.receiving.exception.line · Nghĩa vụ | — |
| [case_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L253) | Many2one | gs25.receiving.exception · Hồ sơ SL/KĐ | — |
| [kind](../../custom_addons/gs25_receiving/models/receiving_report.py#L254) | Selection | _selection('gs25.receiving.exception', 'kind') · Loại hồ sơ | — |
| [state](../../custom_addons/gs25_receiving/models/receiving_report.py#L255) | Selection | _selection('gs25.receiving.exception', 'state') · Trạng thái hồ sơ | — |
| [product_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L256) | Many2one | product.product · Sản phẩm | — |
| [lot_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L257) | Many2one | — | related=line_id.lot_id, compute_sudo=False |
| [uom_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L258) | Many2one | — | related=line_id.uom_id, compute_sudo=False |
| [forwarded_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L259) | Datetime | Chuyển DW lúc | — |
| [dw_received_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L260) | Datetime | — | related=case_id.dw_received_at, compute_sudo=False |
| [dw_responded_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L261) | Datetime | — | related=case_id.dw_responded_at, compute_sudo=False |
| [agreed_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L262) | Datetime | — | related=case_id.agreed_at, compute_sudo=False |
| [execution_started_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L263) | Datetime | — | related=case_id.execution_started_at, compute_sudo=False |
| [closed_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L264) | Datetime | — | related=case_id.closed_at, compute_sudo=False |
| [response_due_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L265) | Datetime | Hạn phản hồi | — |
| [resolution_due_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L266) | Datetime | Hạn xử lý | — |
| [overdue](../../custom_addons/gs25_receiving/models/receiving_report.py#L267) | Boolean | Quá hạn | — |
| [quantity](../../custom_addons/gs25_receiving/models/receiving_report.py#L268) | Float | — | related=line_id.quantity, compute_sudo=False, aggregator=None |
| [isolated_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L269) | Float | — | related=line_id.isolated_qty, compute_sudo=False, aggregator=None |
| [posted_isolation_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L270) | Float | — | related=line_id.posted_isolation_qty, compute_sudo=False, aggregator=None |
| [agreed_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L271) | Float | — | related=line_id.agreed_qty, compute_sudo=False, aggregator=None |
| [executed_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L272) | Float | — | related=line_id.executed_qty, compute_sudo=False, aggregator=None |
| [remaining_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L273) | Float | — | related=line_id.remaining_qty, compute_sudo=False, aggregator=None |
| [plans](../../custom_addons/gs25_receiving/models/receiving_report.py#L274) | Char | Phương án đã thống nhất | compute=_compute_progress |
| [documents](../../custom_addons/gs25_receiving/models/receiving_report.py#L275) | Char | Chứng từ thực hiện | compute=_compute_progress |

### gs25.receiving.report.quarantine · QuarantineReport

Tệp [models/receiving_report.py:302](../../custom_addons/gs25_receiving/models/receiving_report.py#L302). Khai báo model models.Model · _name=gs25.receiving.report.quarantine · _inherit=gs25.receiving.report · _auto=False.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [product_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L325) | Many2one | product.product · Sản phẩm | — |
| [location_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L326) | Many2one | stock.location · Vị trí cách ly | — |
| [lot_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L327) | Many2one | stock.lot · Lô | — |
| [expiration](../../custom_addons/gs25_receiving/models/receiving_report.py#L328) | Datetime | Hạn sử dụng của lô | — |
| [uom_id](../../custom_addons/gs25_receiving/models/receiving_report.py#L329) | Many2one | uom.uom · Đơn vị tồn | — |
| [quantity](../../custom_addons/gs25_receiving/models/receiving_report.py#L330) | Float | Tồn Odoo | digits=Product Unit, aggregator=None |
| [reserved_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L331) | Float | Giữ chỗ | digits=Product Unit, aggregator=None |
| [available_qty](../../custom_addons/gs25_receiving/models/receiving_report.py#L332) | Float | Khả dụng | digits=Product Unit, aggregator=None |
| [isolation_at](../../custom_addons/gs25_receiving/models/receiving_report.py#L333) | Datetime | Ngày cách ly có chứng từ của nghĩa vụ còn mở | — |
| [cases](../../custom_addons/gs25_receiving/models/receiving_report.py#L334) | Char | Hồ sơ KĐ/SL liên quan | — |
| [dc_sources](../../custom_addons/gs25_receiving/models/receiving_report.py#L335) | Char | Nguồn Date Check | compute=_compute_dc_sources |
| [obligations](../../custom_addons/gs25_receiving/models/receiving_report.py#L336) | Char | Còn xử lý theo hồ sơ và đơn vị | compute=_compute_obligations |

### stock.picking · StockPicking

Tệp [models/resolution_stock.py:38](../../custom_addons/gs25_receiving/models/resolution_stock.py#L38). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_resolution_plan_id](../../custom_addons/gs25_receiving/models/resolution_stock.py#L41) | Many2one | gs25.receiving.exception.plan · Phương án ngoại lệ | readonly=True, index=True, copy=False, ondelete=restrict |
| [gs25_resolution_kind](../../custom_addons/gs25_receiving/models/resolution_stock.py#L45) | Selection | [('return', 'Trả DW'), ('release', 'Giải phóng'), ('replace_out', 'Xuất thay thế'), ('replace_in', 'Nhận thay thế'), ('makeup_out', 'Xuất bổ sung'), ('makeup_in', 'Nhận bổ sung')] | readonly=True, copy=False |

### gs25.receiving.exception.plan · ReceivingExceptionPlan

Tệp [models/resolution_stock.py:143](../../custom_addons/gs25_receiving/models/resolution_stock.py#L143). Khai báo model models.Model · _inherit=gs25.receiving.exception.plan.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [supply_key](../../custom_addons/gs25_receiving/models/resolution_stock.py#L146) | Char | — | readonly=True, copy=False |
| [execution_state](../../custom_addons/gs25_receiving/models/resolution_stock.py#L147) | Selection | Trạng thái chứng từ kho | related=execution_picking_id.state |
| [can_start_stock](../../custom_addons/gs25_receiving/models/resolution_stock.py#L148) | Boolean | — | compute=_compute_rc4_stock_actions |
| [can_finish_stock](../../custom_addons/gs25_receiving/models/resolution_stock.py#L149) | Boolean | — | compute=_compute_rc4_stock_actions |
| [can_act_on_plan](../../custom_addons/gs25_receiving/models/resolution_stock.py#L150) | Boolean | — | compute=_compute_rc4_plan_navigation |
| [can_reinspect_rc4](../../custom_addons/gs25_receiving/models/resolution_stock.py#L151) | Boolean | — | compute=_compute_rc4_plan_navigation |
| [can_refresh_rc4](../../custom_addons/gs25_receiving/models/resolution_stock.py#L152) | Boolean | — | compute=_compute_rc4_plan_navigation |
| [can_verified_recount](../../custom_addons/gs25_receiving/models/resolution_stock.py#L153) | Boolean | — | compute=_compute_rc4_plan_navigation |
| [execution_guidance](../../custom_addons/gs25_receiving/models/resolution_stock.py#L154) | Text | Điều kiện thực hiện | compute=_compute_execution_guidance |

- [_unique_active_supply](../../custom_addons/gs25_receiving/models/resolution_stock.py#L256) · UNIQUE(supply_key)

### gs25.receiving.shelf.layout · ReceivingShelfLayout

Tệp [models/shelf_replenishment.py:52](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L52). Khai báo model models.Model · _name=gs25.receiving.shelf.layout.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [active](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L58) | Boolean | Hoạt động | default=True |
| [company_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L59) | Many2one | res.company · Công ty | required=True, default=lambda self: self.env.company |
| [warehouse_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L60) | Many2one | stock.warehouse · Kho cửa hàng | required=True, check_company=True, ondelete=restrict |
| [storage_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L62) | Many2one | stock.location · Kho lưu trữ | required=True, check_company=True, ondelete=restrict |
| [shelf_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L64) | Many2one | stock.location · Kệ bán hàng | required=True, check_company=True, ondelete=restrict |

- [_unique_warehouse](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L66) · UNIQUE(company_id, warehouse_id)

### gs25.receiving.shelf.rule · ReceivingShelfRule

Tệp [models/shelf_replenishment.py:113](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L113). Khai báo model models.Model · _name=gs25.receiving.shelf.rule.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [active](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L119) | Boolean | Hoạt động | default=True |
| [layout_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L120) | Many2one | gs25.receiving.shelf.layout · Vị trí lưu trữ và kệ | required=True, ondelete=restrict, index=True |
| [company_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L122) | Many2one | — | related=layout_id.company_id, store=True, index=True |
| [warehouse_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L123) | Many2one | Kho NVT | related=layout_id.warehouse_id, store=True |
| [storage_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L124) | Many2one | Kho lưu trữ | related=layout_id.storage_id |
| [shelf_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L125) | Many2one | Kệ bán hàng | related=layout_id.shelf_id |
| [product_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L126) | Many2one | product.product · Sản phẩm | required=True, check_company=True, ondelete=restrict |
| [product_categ_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L128) | Many2one | Danh mục sản phẩm | related=product_id.categ_id, store=True |
| [uom_id](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L129) | Many2one | uom.uom · Đơn vị định mức | required=True, ondelete=restrict |
| [minimum_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L130) | Float | Tối thiểu trên kệ | required=True |
| [target_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L131) | Float | Mục tiêu trên kệ | required=True |
| [on_shelf_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L132) | Float | Tồn vật lý trên kệ | compute=_compute_shelf_need |
| [eligible_shelf_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L133) | Float | Tồn kệ đủ điều kiện | compute=_compute_shelf_need |
| [inbound_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L134) | Float | Đang chuyển lên kệ | compute=_compute_shelf_need, search=_search_inbound_qty |
| [outbound_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L135) | Float | Cam kết rời kệ | compute=_compute_shelf_need |
| [effective_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L136) | Float | Tồn hiệu dụng | compute=_compute_shelf_need |
| [need_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L137) | Float | Nhu cầu bổ sung | compute=_compute_shelf_need, search=_search_need_qty, aggregator=None |
| [available_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L139) | Float | Tồn lưu trữ đủ điều kiện | compute=_compute_shelf_need |
| [transfer_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L140) | Float | Có thể chuyển | compute=_compute_shelf_need, search=_search_transfer_qty, aggregator=None |
| [remaining_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L142) | Float | Thiếu sau đề xuất | compute=_compute_shelf_need, search=_search_remaining_qty |
| [lot_preview](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L143) | Text | Lô dự kiến và lý do loại | compute=_compute_shelf_need |
| [can_create_shelf](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L144) | Boolean | Có thể lập phiếu | compute=_compute_shelf_need |
| [shelf_need_result](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L145) | Selection | [('none', 'Không cần bổ sung'), ('full', 'Có thể điều chuyển đủ'), ('partial', 'Có thể điều chuyển một phần'), ('shortage', 'Thiếu hàng lưu trữ')] · Kết luận bổ sung | compute=_compute_shelf_need |

- [_valid_qty](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L150) · CHECK(minimum_qty >= 0 AND target_qty >= minimum_qty)
- [_one_active_rule](../../custom_addons/gs25_receiving/models/shelf_replenishment.py#L153) · (layout_id, product_id) WHERE active

### stock.picking · StockPicking

Tệp [models/shelf_stock.py:153](../../custom_addons/gs25_receiving/models/shelf_stock.py#L153). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_store_location_id](../../custom_addons/gs25_receiving/models/shelf_stock.py#L156) | Many2one | stock.location · Đích lưu trữ đã ghi nhận | readonly=True, copy=False, ondelete=restrict |
| [gs25_shelf_rule_id](../../custom_addons/gs25_receiving/models/shelf_stock.py#L158) | Many2one | gs25.receiving.shelf.rule · Định mức bổ sung kệ | readonly=True, copy=False, index=True, ondelete=restrict |
| [gs25_shelf_source_receipt_id](../../custom_addons/gs25_receiving/models/shelf_stock.py#L160) | Many2one | stock.picking · Phiếu nhập tham chiếu | readonly=True, copy=False, ondelete=restrict |
| [gs25_shelf_created_by](../../custom_addons/gs25_receiving/models/shelf_stock.py#L162) | Many2one | res.users · Người lập phiếu kệ | readonly=True, copy=False |
| [gs25_shelf_plan](../../custom_addons/gs25_receiving/models/shelf_stock.py#L163) | Json | — | readonly=True, copy=False |
| [gs25_shelf_lots](../../custom_addons/gs25_receiving/models/shelf_stock.py#L164) | Text | Lô và lượng đã phân bổ | compute=_compute_gs25_shelf_lots |
| [gs25_shelf_product_id](../../custom_addons/gs25_receiving/models/shelf_stock.py#L165) | Many2one | Sản phẩm | related=gs25_shelf_rule_id.product_id |
| [gs25_shelf_total](../../custom_addons/gs25_receiving/models/shelf_stock.py#L166) | Float | Số lượng chuyển | compute=_compute_gs25_shelf_lots |
| [gs25_shelf_uom_id](../../custom_addons/gs25_receiving/models/shelf_stock.py#L167) | Many2one | Đơn vị định mức | related=gs25_shelf_rule_id.uom_id |
| [gs25_can_shelf_from_receipt](../../custom_addons/gs25_receiving/models/shelf_stock.py#L168) | Boolean | — | compute=_compute_gs25_can_shelf_from_receipt |

### stock.picking · StockPicking

Tệp [models/stock_picking.py:8](../../custom_addons/gs25_receiving/models/stock_picking.py#L8). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_receipt_scope](../../custom_addons/gs25_receiving/models/stock_picking.py#L11) | Boolean | — | compute=_compute_gs25_receipt_scope, store=True, index=True |
| [gs25_dispatch_ids](../../custom_addons/gs25_receiving/models/stock_picking.py#L12) | Many2many | stock.picking · gs25_receipt_dispatch_rel · receipt_id · Chứng từ xuất kho tổng | compute=_compute_gs25_receipt_scope, store=True |
| [gs25_related_receipt_ids](../../custom_addons/gs25_receiving/models/stock_picking.py#L17) | Many2many | stock.picking · gs25_receipt_dispatch_rel · dispatch_id · Chứng từ tiếp nhận liên quan | readonly=True, copy=False |
| [gs25_notified_dispatch_ids](../../custom_addons/gs25_receiving/models/stock_picking.py#L21) | Many2many | stock.picking · gs25_receipt_notified_rel · receipt_id | copy=False |
| [gs25_receipt_dx](../../custom_addons/gs25_receiving/models/stock_picking.py#L24) | Char | Mã DX | related=gs25_proposal_id.name, compute_sudo=True |
| [gs25_receipt_warehouse_id](../../custom_addons/gs25_receiving/models/stock_picking.py#L25) | Many2one | Kho nhận | related=picking_type_id.warehouse_id |
| [gs25_dispatch_warehouse_id](../../custom_addons/gs25_receiving/models/stock_picking.py#L28) | Many2one | stock.warehouse · Kho xuất | compute=_compute_gs25_dispatch_details |
| [gs25_dispatch_date](../../custom_addons/gs25_receiving/models/stock_picking.py#L31) | Datetime | Thời điểm xuất gần nhất | compute=_compute_gs25_dispatch_details |
| [gs25_dispatch_ready](../../custom_addons/gs25_receiving/models/stock_picking.py#L34) | Boolean | — | compute=_compute_gs25_dispatch_details |
| [gs25_received_by](../../custom_addons/gs25_receiving/models/stock_picking.py#L35) | Many2one | res.users · Người tiếp nhận | readonly=True, copy=False |
| [gs25_received_at](../../custom_addons/gs25_receiving/models/stock_picking.py#L36) | Datetime | Thời điểm tiếp nhận | readonly=True, copy=False |
| [gs25_handover](../../custom_addons/gs25_receiving/models/stock_picking.py#L37) | Char | Thông tin bàn giao | readonly=True, copy=False |
| [gs25_receiving_note](../../custom_addons/gs25_receiving/models/stock_picking.py#L38) | Text | Ghi chú tiếp nhận | readonly=True, copy=False |
| [gs25_receipt_attachment_ids](../../custom_addons/gs25_receiving/models/stock_picking.py#L39) | Many2many | ir.attachment · gs25_receipt_attachment_rel · receipt_id · Bằng chứng bàn giao | readonly=True, copy=False |
| [gs25_receiving_state](../../custom_addons/gs25_receiving/models/stock_picking.py#L43) | Selection | [('waiting', 'Chờ tiếp nhận'), ('counting', 'Đang kiểm đếm'), ('quality', 'Đang kiểm tra chất lượng'), ('ready', 'Chờ hoàn tất nhập kho'), ('stock_pending', 'Đã ghi nhận nhập, chờ lưu kho'), ('completed', 'Hoàn tất nhập kho')] · Tiến độ tiếp nhận | compute=_compute_gs25_receiving_state, store=True |
| [gs25_count_state](../../custom_addons/gs25_receiving/models/stock_picking.py#L49) | Selection | [('open', 'Chưa chốt'), ('confirmed', 'Đã xác nhận')] · Kiểm đếm | default=open, copy=False, readonly=True |
| [gs25_quality_state](../../custom_addons/gs25_receiving/models/stock_picking.py#L53) | Selection | [('open', 'Chưa chốt'), ('recheck', 'Cần kiểm tra lại'), ('confirmed', 'Đã xác nhận')] · Chất lượng | default=open, copy=False, readonly=True |
| [gs25_count_revision](../../custom_addons/gs25_receiving/models/stock_picking.py#L57) | Integer | Lần kiểm đếm | default=0, copy=False, readonly=True |
| [gs25_quality_revision](../../custom_addons/gs25_receiving/models/stock_picking.py#L58) | Integer | Lần kiểm tra chất lượng | default=0, copy=False, readonly=True |
| [gs25_inventory_completed](../../custom_addons/gs25_receiving/models/stock_picking.py#L59) | Boolean | — | copy=False, readonly=True |
| [gs25_count_line_ids](../../custom_addons/gs25_receiving/models/stock_picking.py#L60) | One2many | gs25.receiving.count.line · picking_id | readonly=True, copy=False |
| [gs25_quality_line_ids](../../custom_addons/gs25_receiving/models/stock_picking.py#L61) | One2many | gs25.receiving.quality.line · picking_id | readonly=True, copy=False |

### stock.picking · StockPicking

Tệp [models/workspace.py:21](../../custom_addons/gs25_receiving/models/workspace.py#L21). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_can_show_dispatch_document](../../custom_addons/gs25_receiving/models/workspace.py#L24) | Boolean | — | compute=_compute_gs25_can_show_dispatch_document, compute_sudo=False |
| [gs25_can_show_source_dispatch_document](../../custom_addons/gs25_receiving/models/workspace.py#L40) | Boolean | — | compute=_compute_gs25_can_show_source_dispatch_document, compute_sudo=False |

### gs25.receiving.exception.reason · ReceivingExceptionReason

Tệp [wizard/exception_operation.py:5](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L5). Khai báo model models.TransientModel · _name=gs25.receiving.exception.reason.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [exception_id](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L9) | Many2one | gs25.receiving.exception · Hồ sơ | required=True, readonly=True |
| [operation](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L10) | Selection | [('supplement', 'Trả bổ sung'), ('cancel', 'Hủy hồ sơ')] · Thao tác | required=True, readonly=True |
| [reason](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L12) | Text | Lý do | required=True |

### gs25.receiving.isolation · ReceivingIsolation

Tệp [wizard/exception_operation.py:20](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L20). Khai báo model models.TransientModel · _name=gs25.receiving.isolation.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [line_id](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L24) | Many2one | gs25.receiving.exception.line · Dòng KĐ | required=True, readonly=True |
| [is_adjustment](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L25) | Boolean | — | readonly=True |
| [source_qty](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L26) | Float | Số lượng không đạt | related=line_id.quantity, compute_sudo=False |
| [previous_qty](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L27) | Float | Đã ghi cách ly | related=line_id.isolated_qty, compute_sudo=False |
| [quantity](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L28) | Float | Tổng lượng đã tách riêng | required=True, digits=Product Unit |
| [note](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L29) | Text | Ghi chú hoặc căn cứ xác minh | — |
| [overlap_status](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L30) | Selection | Đối chiếu SL | related=line_id.overlap_status |
| [overlap_known](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L31) | Boolean | Đã xác minh lượng giao nhau với SL | — |
| [overlap_qty](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L32) | Float | Lượng giao nhau | digits=Product Unit |
| [evidence_ids](../../custom_addons/gs25_receiving/wizard/exception_operation.py#L33) | Many2many | ir.attachment · Tệp bằng chứng cách ly | — |

### gs25.receiving.operation · ReceivingOperation

Tệp [wizard/receiving_operation.py:5](../../custom_addons/gs25_receiving/wizard/receiving_operation.py#L5). Khai báo model models.TransientModel · _name=gs25.receiving.operation.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [picking_id](../../custom_addons/gs25_receiving/wizard/receiving_operation.py#L9) | Many2one | stock.picking · Phiếu tiếp nhận | required=True, readonly=True |
| [operation](../../custom_addons/gs25_receiving/wizard/receiving_operation.py#L10) | Selection | [('start', 'Bắt đầu tiếp nhận'), ('recount', 'Yêu cầu kiểm đếm lại'), ('quality', 'Yêu cầu kiểm tra chất lượng lại'), ('count_video', 'Thêm video kiểm đếm')] · Thao tác | required=True, readonly=True |
| [handover](../../custom_addons/gs25_receiving/wizard/receiving_operation.py#L15) | Char | Thông tin bàn giao | — |
| [note](../../custom_addons/gs25_receiving/wizard/receiving_operation.py#L16) | Text | Ghi chú hoặc lý do | — |
| [attachment_ids](../../custom_addons/gs25_receiving/wizard/receiving_operation.py#L17) | Many2many | ir.attachment · Bằng chứng bàn giao | — |

### gs25.receiving.resolution.wizard · ReceivingResolutionWizard

Tệp [wizard/resolution_wizard.py:10](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L10). Khai báo model models.TransientModel · _name=gs25.receiving.resolution.wizard.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [case_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L14) | Many2one | gs25.receiving.exception · Hồ sơ | required=True, readonly=True |
| [line_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L15) | Many2one | gs25.receiving.exception.line · Dòng ngoại lệ | readonly=True |
| [plan_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L16) | Many2one | gs25.receiving.exception.plan · Phương án | readonly=True |
| [operation](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L17) | Selection | list(EVENT_LABELS.items()) · Thao tác | required=True, readonly=True |
| [version](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L18) | Integer | Phiên bản thao tác | readonly=True |
| [note](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L19) | Text | Nội dung và căn cứ | — |
| [note_required](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L20) | Boolean | — | compute=_compute_confirmation_requirements |
| [evidence_required](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L21) | Boolean | — | compute=_compute_confirmation_requirements |
| [summary_line_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L22) | Many2one | gs25.receiving.exception.line | compute=_compute_confirmation_line |
| [summary_product_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L23) | Many2one | Sản phẩm | related=summary_line_id.product_id, compute_sudo=False |
| [summary_lot_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L24) | Many2one | Lô hàng | related=summary_line_id.lot_id, compute_sudo=False |
| [summary_qty](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L25) | Float | Số lượng phương án | related=plan_id.quantity, compute_sudo=False, digits=Product Unit |
| [summary_uom_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L26) | Many2one | Đơn vị tính | related=summary_line_id.uom_id, compute_sudo=False |
| [source_picking_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L27) | Many2one | Phiếu nhập nguồn | related=case_id.picking_id, compute_sudo=False |
| [execution_picking_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L28) | Many2one | Chứng từ thực hiện | related=plan_id.execution_picking_id, compute_sudo=False |
| [execution_scrap_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L30) | Many2one | Chứng từ tiêu hủy | related=plan_id.execution_scrap_id, compute_sudo=False |
| [replacement_receipt_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L31) | Many2one | Phiếu nhận giao bổ sung / thay thế | related=plan_id.replacement_receipt_id, compute_sudo=False |
| [method](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L33) | Selection | — | related=plan_id.method, readonly=True |
| [proposed_method](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L34) | Selection | Phương án DW phản hồi | selection=lambda self: self.env['gs25.receiving.exception.plan']._fields['method'].selection |
| [quantity](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L38) | Float | Số lượng | digits=Product Unit |
| [verification](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L39) | Selection | Căn cứ xác minh | selection=lambda self: self.env['gs25.receiving.exception.plan']._fields['verification'].selection, default=unknown |
| [inspection_result](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L43) | Selection | [('pass', 'Đạt'), ('fail', 'Không đạt')] · Kết quả kiểm tra lại | — |
| [ownership_verified](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L44) | Boolean | Đã xác minh nguồn và quyền sở hữu | — |
| [evidence_ids](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L45) | Many2many | ir.attachment · Bằng chứng | — |
| [response_line_ids](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L46) | One2many | gs25.receiving.response.wizard.line · wizard_id · Phương án theo dòng ngoại lệ | — |
| [response_source_ids](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L49) | Many2many | gs25.receiving.exception.line | compute=_compute_response_context |
| [response_plan_ids](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L52) | Many2many | gs25.receiving.exception.plan · Phương án đã lưu | compute=_compute_response_context |

### gs25.receiving.response.wizard.line · ReceivingResponseWizardLine

Tệp [wizard/resolution_wizard.py:151](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L151). Khai báo model models.TransientModel · _name=gs25.receiving.response.wizard.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [wizard_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L155) | Many2one | gs25.receiving.resolution.wizard | required=True, ondelete=cascade |
| [line_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L156) | Many2one | gs25.receiving.exception.line · Dòng ngoại lệ | required=True |
| [product_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L157) | Many2one | Sản phẩm | related=line_id.product_id, compute_sudo=False |
| [lot_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L158) | Many2one | Lô hàng | related=line_id.lot_id, compute_sudo=False |
| [exception_qty](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L159) | Float | Số lượng ngoại lệ | related=line_id.quantity, compute_sudo=False |
| [uom_id](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L160) | Many2one | Đơn vị | related=line_id.uom_id, compute_sudo=False |
| [proposed_method](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L161) | Selection | Phương án | selection=lambda self: self.env['gs25.receiving.exception.plan']._fields['method'].selection |
| [quantity](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L165) | Float | Số lượng xử lý | digits=Product Unit |
| [verification](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L166) | Selection | Căn cứ xác minh | selection=lambda self: self.env['gs25.receiving.exception.plan']._fields['verification'].selection, default=unknown, required=True |
| [note](../../custom_addons/gs25_receiving/wizard/resolution_wizard.py#L170) | Text | Nội dung và căn cứ | — |

### gs25.receiving.shelf.preview · ReceivingShelfPreview

Tệp [wizard/shelf_preview.py:5](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L5). Khai báo model models.TransientModel · _name=gs25.receiving.shelf.preview.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [rule_id](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L9) | Many2one | gs25.receiving.shelf.rule | required=True, readonly=True, ondelete=cascade |
| [product_id](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L10) | Many2one | product.product · Sản phẩm | readonly=True |
| [uom_id](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L11) | Many2one | uom.uom · Đơn vị tính | readonly=True |
| [uom_label](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L12) | Char | Đơn vị tính | readonly=True |
| [storage_id](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L13) | Many2one | stock.location · Kho lưu trữ nguồn | readonly=True |
| [shelf_id](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L14) | Many2one | stock.location · Kệ bán hàng đích | readonly=True |
| [transfer_qty](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L15) | Float | Số lượng đề xuất chuyển | readonly=True, digits=Product Unit |
| [lot_preview](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L16) | Text | Phân bổ theo lô FEFO | readonly=True |
| [preview_values](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L17) | Json | — | readonly=True |
| [receipt_id](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L18) | Integer | — | readonly=True |
| [picking_id](../../custom_addons/gs25_receiving/wizard/shelf_preview.py#L19) | Many2one | stock.picking | readonly=True, ondelete=set null |

### gs25.receiving.stock.operation · ReceivingStockOperation

Tệp [wizard/stock_operation.py:4](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L4). Khai báo model models.TransientModel · _name=gs25.receiving.stock.operation.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [picking_id](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L8) | Many2one | stock.picking · Phiếu nhập | required=True, readonly=True |
| [count_revision](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L9) | Integer | Phiên bản kiểm đếm | readonly=True |
| [quality_revision](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L10) | Integer | Phiên bản QC | readonly=True |
| [layout_fingerprint](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L11) | Char | — | readonly=True |
| [allocation_fingerprint](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L12) | Char | — | readonly=True |
| [summary](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L13) | Text | Phân bổ theo dòng và lô | readonly=True |
| [allocation_table](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L14) | Html | Phân bổ theo dòng và lô | readonly=True |
| [intake_kind](../../custom_addons/gs25_receiving/wizard/stock_operation.py#L15) | Selection | [('store', 'Nhập kho'), ('both', 'Nhập và cách ly'), ('quarantine', 'Cách ly')] | readonly=True |

## gs25_date_check

### gs25.date.check.record · GS25DateCheckRecord

Tệp [models/date_check_record.py:9](../../custom_addons/gs25_date_check/models/date_check_record.py#L9). Khai báo model models.Model · _name=gs25.date.check.record · _inherit=['mail.thread'].

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [name](../../custom_addons/gs25_date_check/models/date_check_record.py#L23) | Char | Mã phiếu | readonly=True, copy=False |
| [company_id](../../custom_addons/gs25_date_check/models/date_check_record.py#L36) | Many2one | res.company · Công ty | readonly=True, index=True |
| [lot_id](../../custom_addons/gs25_date_check/models/date_check_record.py#L38) | Many2one | stock.lot · Số lô | required=True, ondelete=restrict, check_company=True |
| [product_id](../../custom_addons/gs25_date_check/models/date_check_record.py#L46) | Many2one | product.product · Sản phẩm | related=lot_id.product_id, readonly=True, store=True |
| [expiration_date](../../custom_addons/gs25_date_check/models/date_check_record.py#L54) | Datetime | Ngày hết hạn | related=lot_id.expiration_date, readonly=True |
| [check_date](../../custom_addons/gs25_date_check/models/date_check_record.py#L60) | Datetime | Ngày kiểm tra | default=fields.Datetime.now, required=True |
| [checker_id](../../custom_addons/gs25_date_check/models/date_check_record.py#L66) | Many2one | res.users · Người kiểm tra | default=lambda self: self.env.user, required=True |
| [checked_quantity](../../custom_addons/gs25_date_check/models/date_check_record.py#L73) | Float | Số lượng kiểm tra | required=True, default=0 |
| [quality_result](../../custom_addons/gs25_date_check/models/date_check_record.py#L80) | Selection | [('good', 'Đạt yêu cầu'), ('bad', 'Không đạt yêu cầu')] · Kết quả kiểm tra | required=False, default=False, copy=False |
| [proposed_action](../../custom_addons/gs25_date_check/models/date_check_record.py#L91) | Selection | [('priority_sale', 'Ưu tiên bán'), ('monitor', 'Tiếp tục theo dõi'), ('remove', 'Đề xuất loại bỏ')] · Đề xuất xử lý | required=False, default=False, copy=False |
| [state](../../custom_addons/gs25_date_check/models/date_check_record.py#L103) | Selection | [('draft', 'Nháp'), ('waiting', 'Chờ quản lý xác nhận'), ('approved', 'Đã xác nhận'), ('done', 'Đã xử lý'), ('cancelled', 'Đã hủy')] · Trạng thái | default=draft, required=True, copy=False |
| [has_been_submitted](../../custom_addons/gs25_date_check/models/date_check_record.py#L117) | Boolean | Đã từng gửi xác nhận | readonly=True, copy=False |
| [note](../../custom_addons/gs25_date_check/models/date_check_record.py#L123) | Text | Ghi chú | copy=False |
| [return_reason](../../custom_addons/gs25_date_check/models/date_check_record.py#L129) | Text | Lý do yêu cầu bổ sung | copy=False |
| [returned_by_id](../../custom_addons/gs25_date_check/models/date_check_record.py#L134) | Many2one | res.users · Quản lý trả lại | readonly=True, copy=False |
| [returned_date](../../custom_addons/gs25_date_check/models/date_check_record.py#L141) | Datetime | Thời điểm trả lại | readonly=True, copy=False |
| [cancel_reason](../../custom_addons/gs25_date_check/models/date_check_record.py#L148) | Text | Lý do hủy | readonly=True, copy=False |
| [cancelled_by_id](../../custom_addons/gs25_date_check/models/date_check_record.py#L149) | Many2one | res.users · Người hủy | readonly=True, copy=False |
| [cancelled_date](../../custom_addons/gs25_date_check/models/date_check_record.py#L150) | Datetime | Thời điểm hủy | readonly=True, copy=False |
| [processed_by_id](../../custom_addons/gs25_date_check/models/date_check_record.py#L151) | Many2one | res.users · Người xử lý | readonly=True, copy=False |
| [processed_date](../../custom_addons/gs25_date_check/models/date_check_record.py#L152) | Datetime | Thời điểm xử lý | readonly=True, copy=False |
| [processed_quantity](../../custom_addons/gs25_date_check/models/date_check_record.py#L153) | Float | Số lượng xử lý | readonly=True, copy=False |
| [processing_note](../../custom_addons/gs25_date_check/models/date_check_record.py#L154) | Text | Ghi chú xử lý | readonly=True, copy=False |
| [next_check_date](../../custom_addons/gs25_date_check/models/date_check_record.py#L155) | Datetime | Kiểm tra lại lúc | readonly=True, copy=False |
| [scrap_ids](../../custom_addons/gs25_date_check/models/date_check_record.py#L156) | Many2many | stock.scrap · gs25_date_check_scrap_rel · record_id · Phiếu Scrap | readonly=True, copy=False, groups=stock.group_stock_user |
| [can_edit_draft](../../custom_addons/gs25_date_check/models/date_check_record.py#L168) | Boolean | — | compute=_compute_draft_permissions |
| [can_delete_draft](../../custom_addons/gs25_date_check/models/date_check_record.py#L169) | Boolean | — | compute=_compute_draft_permissions |
| [can_cancel](../../custom_addons/gs25_date_check/models/date_check_record.py#L170) | Boolean | — | compute=_compute_cancel_permission |

- [_unique_name](../../custom_addons/gs25_date_check/models/date_check_record.py#L17) · UNIQUE(name)

### gs25.date.check.expiry.notice · GS25ExpiryNotice

Tệp [models/expiry_warning.py:12](../../custom_addons/gs25_date_check/models/expiry_warning.py#L12). Khai báo model models.Model · _name=gs25.date.check.expiry.notice.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [company_id](../../custom_addons/gs25_date_check/models/expiry_warning.py#L17) | Many2one | res.company | required=True, ondelete=cascade |
| [location_id](../../custom_addons/gs25_date_check/models/expiry_warning.py#L18) | Many2one | stock.location | required=True, ondelete=cascade |
| [lot_id](../../custom_addons/gs25_date_check/models/expiry_warning.py#L19) | Many2one | stock.lot | required=True, ondelete=cascade |
| [expiration_date](../../custom_addons/gs25_date_check/models/expiry_warning.py#L20) | Datetime | — | required=True |
| [stage](../../custom_addons/gs25_date_check/models/expiry_warning.py#L21) | Selection | EXPIRY_STAGES | required=True |
| [user_id](../../custom_addons/gs25_date_check/models/expiry_warning.py#L22) | Many2one | res.users | required=True, ondelete=cascade |

- [_unique_notice](../../custom_addons/gs25_date_check/models/expiry_warning.py#L24) · UNIQUE(company_id, location_id, lot_id, expiration_date, stage, user_id)

### gs25.date.check.record · DateCheckExecution

Tệp [models/inspection_execution.py:18](../../custom_addons/gs25_date_check/models/inspection_execution.py#L18). Khai báo model models.Model · _inherit=gs25.date.check.record.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [quarantine_kind](../../custom_addons/gs25_date_check/models/inspection_execution.py#L21) | Selection | QUARANTINE · Nhóm cách ly | readonly=True, copy=False |
| [quarantine_reported_at](../../custom_addons/gs25_date_check/models/inspection_execution.py#L22) | Datetime | Báo cách ly lúc | readonly=True, copy=False |
| [quarantine_reported_by_id](../../custom_addons/gs25_date_check/models/inspection_execution.py#L23) | Many2one | res.users · Người cách ly vật lý | readonly=True, copy=False |
| [quarantine_picking_ids](../../custom_addons/gs25_date_check/models/inspection_execution.py#L24) | One2many | stock.picking · gs25_date_check_id · Điều chuyển DC | readonly=True, copy=False, groups=stock.group_stock_user |
| [quarantine_posted_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L26) | Float | Đã ghi tồn cách ly | compute=_compute_execution_totals |
| [quarantine_physical_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L27) | Float | Đã cách ly vật lý | compute=_compute_execution_totals |
| [quarantine_unposted_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L28) | Float | Cách ly chưa ghi sổ | compute=_compute_execution_totals |
| [released_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L29) | Float | Đã giải phóng | readonly=True, copy=False |
| [physically_processed_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L30) | Float | Đã thực hiện thực tế | readonly=True, copy=False |
| [execution_reported_by_id](../../custom_addons/gs25_date_check/models/inspection_execution.py#L31) | Many2one | res.users · Người báo thực hiện | readonly=True, copy=False |
| [execution_reported_at](../../custom_addons/gs25_date_check/models/inspection_execution.py#L32) | Datetime | Báo thực hiện lúc | readonly=True, copy=False |
| [execution_report_note](../../custom_addons/gs25_date_check/models/inspection_execution.py#L33) | Text | Kết quả thực hiện | readonly=True, copy=False |
| [confirmed_by_id](../../custom_addons/gs25_date_check/models/inspection_execution.py#L34) | Many2one | res.users · Người xác nhận kết quả | readonly=True, copy=False |
| [confirmed_at](../../custom_addons/gs25_date_check/models/inspection_execution.py#L35) | Datetime | Xác nhận kết quả lúc | readonly=True, copy=False |
| [inventory_posted_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L36) | Float | Số lượng đã ghi sổ xử lý | readonly=True, copy=False |
| [remaining_action_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L37) | Float | Còn phải xử lý | compute=_compute_execution_totals |
| [reconciled_at](../../custom_addons/gs25_date_check/models/inspection_execution.py#L38) | Datetime | Đối soát lúc | readonly=True, copy=False |
| [reconciled_by_id](../../custom_addons/gs25_date_check/models/inspection_execution.py#L39) | Many2one | res.users · Người xác nhận đối soát | readonly=True, copy=False |
| [reconciliation_note](../../custom_addons/gs25_date_check/models/inspection_execution.py#L40) | Text | Căn cứ đối soát | readonly=True, copy=False |
| [reconciliation_move_ids](../../custom_addons/gs25_date_check/models/inspection_execution.py#L41) | Many2many | stock.move · gs25_dc_reconciliation_move_rel · record_id · Điều chỉnh tồn đã đối soát | readonly=True, copy=False, groups=stock.group_stock_user |

### gs25.date.check.inspection.line · DateCheckInspectionHold

Tệp [models/inspection_execution.py:451](../../custom_addons/gs25_date_check/models/inspection_execution.py#L451). Khai báo model models.Model · _inherit=gs25.date.check.inspection.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [hold_input_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L454) | Float | Lượng tách vật lý | — |
| [hold_report_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L455) | Float | Đã báo cách ly | readonly=True |
| [hold_post_qty](../../custom_addons/gs25_date_check/models/inspection_execution.py#L456) | Float | Đã ghi tồn cách ly | readonly=True |
| [hold_editable](../../custom_addons/gs25_date_check/models/inspection_execution.py#L457) | Boolean | — | compute=_compute_hold_editable |

### gs25.date.check.execution · DateCheckExecutionWizard

Tệp [models/inspection_execution.py:490](../../custom_addons/gs25_date_check/models/inspection_execution.py#L490). Khai báo model models.TransientModel · _name=gs25.date.check.execution.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [record_id](../../custom_addons/gs25_date_check/models/inspection_execution.py#L494) | Many2one | gs25.date.check.record | required=True, readonly=True |
| [operation](../../custom_addons/gs25_date_check/models/inspection_execution.py#L495) | Selection | [('quarantine', 'Cách ly vật lý'), ('report', 'Báo cáo thực hiện'), ('reconcile', 'Đối soát tồn'), ('release', 'Giải phóng cách ly')] | required=True, readonly=True |
| [revision](../../custom_addons/gs25_date_check/models/inspection_execution.py#L499) | Integer | — | readonly=True |
| [kind](../../custom_addons/gs25_date_check/models/inspection_execution.py#L500) | Selection | QUARANTINE · Nhóm cách ly | — |
| [quantity](../../custom_addons/gs25_date_check/models/inspection_execution.py#L501) | Float | Lượng thực hiện lũy kế | — |
| [note](../../custom_addons/gs25_date_check/models/inspection_execution.py#L502) | Text | Nội dung và căn cứ | required=True |
| [move_ids](../../custom_addons/gs25_date_check/models/inspection_execution.py#L503) | Many2many | stock.move · Dòng điều chuyển/kiểm kê đã hoàn tất | groups=stock.group_stock_user |

### stock.picking · DateCheckPicking

Tệp [models/inspection_execution.py:519](../../custom_addons/gs25_date_check/models/inspection_execution.py#L519). Khai báo model models.Model · _inherit=stock.picking.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_date_check_id](../../custom_addons/gs25_date_check/models/inspection_execution.py#L525) | Many2one | gs25.date.check.record · Phiếu Date Check | readonly=True, copy=False, index=True, ondelete=restrict, check_company=True |
| [gs25_date_check_stock_kind](../../custom_addons/gs25_date_check/models/inspection_execution.py#L527) | Selection | [('quarantine', 'Cách ly DC'), ('release', 'Giải phóng DC')] · Nghiệp vụ Date Check | readonly=True, copy=False |

### stock.scrap · DateCheckScrap

Tệp [models/inspection_execution.py:562](../../custom_addons/gs25_date_check/models/inspection_execution.py#L562). Khai báo model models.Model · _inherit=stock.scrap.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_date_check_id](../../custom_addons/gs25_date_check/models/inspection_execution.py#L565) | Many2one | gs25.date.check.record · Phiếu Date Check | readonly=True, copy=False, index=True, ondelete=restrict, check_company=True |

### stock.lot · DateCheckLotReporting

Tệp [models/inspection_reporting.py:8](../../custom_addons/gs25_date_check/models/inspection_reporting.py#L8). Khai báo model models.Model · _inherit=stock.lot.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_dc_quarantine_qty](../../custom_addons/gs25_date_check/models/inspection_reporting.py#L11) | Float | Tồn cách ly NVT | compute=_compute_dc_stock_report, search=_search_dc_quarantine_qty |
| [gs25_dc_stock_positions](../../custom_addons/gs25_date_check/models/inspection_reporting.py#L14) | Char | Vị trí và số lượng | compute=_compute_dc_stock_report |
| [gs25_dc_days_remaining](../../custom_addons/gs25_date_check/models/inspection_reporting.py#L15) | Integer | Ngày HSD còn lại | compute=_compute_dc_days_remaining |
| [gs25_monitor_owner_id](../../custom_addons/gs25_date_check/models/inspection_reporting.py#L16) | Many2one | res.users · Người kiểm tra lại | readonly=True, copy=False |
| [gs25_monitor_completed_at](../../custom_addons/gs25_date_check/models/inspection_reporting.py#L17) | Datetime | Đã kiểm tra lại lúc | readonly=True, copy=False |

### gs25.date.check.schedule · DateCheckSchedule

Tệp [models/inspection_schedule.py:10](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L10). Khai báo model models.Model · _name=gs25.date.check.schedule · _inherit=mail.thread.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [name](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L17) | Char | Công việc | required=True |
| [company_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L18) | Many2one | res.company | required=True, default=lambda self: self.env.company, readonly=True |
| [active](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L19) | Boolean | — | default=True |
| [assignee_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L20) | Many2one | res.users · Người phụ trách | required=True |
| [product_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L21) | Many2one | product.product · Sản phẩm | check_company=True |
| [category_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L22) | Many2one | product.category · Danh mục | — |
| [location_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L23) | Many2one | stock.location · Vị trí kiểm tra | check_company=True |
| [next_due_at](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L24) | Datetime | Lịch thực hiện | required=True, default=fields.Datetime.now, index=True |
| [repeat_count](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L25) | Integer | Chu kỳ | required=True, default=1 |
| [repeat_unit](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L26) | Selection | [('days', 'Ngày'), ('weeks', 'Tuần'), ('months', 'Tháng')] · Đơn vị chu kỳ | default=weeks, required=True |
| [last_checked_at](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L28) | Datetime | Lần thực hiện gần nhất | readonly=True, copy=False |
| [last_checked_by_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L29) | Many2one | res.users · Người thực hiện gần nhất | readonly=True, copy=False |
| [notified_due_at](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L30) | Datetime | — | readonly=True, copy=False |
| [due_state](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L31) | Selection | [('upcoming', 'Sắp đến'), ('due', 'Đến hạn hôm nay'), ('late', 'Quá hạn')] · Tình trạng | compute=_compute_due_state |

- [_positive_repeat](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L35) · CHECK(repeat_count > 0)

### gs25.date.check.visit · DateCheckVisit

Tệp [models/inspection_schedule.py:135](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L135). Khai báo model models.Model · _name=gs25.date.check.visit.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [schedule_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L141) | Many2one | gs25.date.check.schedule · Lịch kiểm tra | ondelete=restrict |
| [company_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L142) | Many2one | res.company | required=True, readonly=True |
| [lot_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L143) | Many2one | stock.lot · Lô đã kiểm | ondelete=restrict |
| [product_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L144) | Many2one | product.product · Sản phẩm trong phạm vi | readonly=True |
| [category_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L145) | Many2one | product.category · Danh mục trong phạm vi | readonly=True |
| [location_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L146) | Many2one | stock.location · Vị trí trong phạm vi | readonly=True |
| [due_at](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L147) | Datetime | Lịch dự kiến | readonly=True |
| [expected_due_at](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L148) | Datetime | Mốc lịch lúc mở | — |
| [checked_at](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L149) | Datetime | Thực hiện lúc | readonly=True, required=True |
| [checked_by_id](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L150) | Many2one | res.users · Người thực hiện | readonly=True, required=True |
| [note](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L151) | Text | Kết quả và phạm vi đã kiểm tra | required=True |

### stock.lot · GS25StockLot

Tệp [models/models.py:6](../../custom_addons/gs25_date_check/models/models.py#L6). Khai báo model models.Model · _inherit=stock.lot.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [gs25_expiry_status](../../custom_addons/gs25_date_check/models/models.py#L11) | Selection | Trạng thái hạn sử dụng GS25 | selection=[('no_date', 'Chưa có hạn sử dụng'), ('normal', 'Còn hạn'), ('near_expiry', 'Cận hạn'), ('expired', 'Hết hạn')], compute=_compute_gs25_expiry_status, search=_search_gs25_expiry_status |
| [gs25_nvt_quantity](../../custom_addons/gs25_date_check/models/models.py#L25) | Float | Tồn kho Nguyễn Văn Trỗi | compute=_compute_gs25_nvt_quantity, search=_search_gs25_nvt_quantity |
| [gs25_handling_status](../../custom_addons/gs25_date_check/models/models.py#L249) | Selection | Phương án xử lý gần nhất | selection=[('none', 'Chưa xử lý'), ('priority_sale', 'Ưu tiên bán'), ('monitor', 'Đang theo dõi'), ('removed', 'Đã thực hiện loại bỏ')], default=none, readonly=True, copy=False |
| [gs25_priority_quantity](../../custom_addons/gs25_date_check/models/models.py#L264) | Float | Số lượng ưu tiên bán | default=0, readonly=True, copy=False |
| [gs25_monitor_quantity](../../custom_addons/gs25_date_check/models/models.py#L273) | Float | Số lượng cần theo dõi | default=0, readonly=True, copy=False |
| [gs25_next_check_date](../../custom_addons/gs25_date_check/models/models.py#L280) | Datetime | Thời điểm kiểm tra lại | readonly=True, copy=False |
| [gs25_reminder_sent](../../custom_addons/gs25_date_check/models/models.py#L286) | Boolean | Đã gửi nhắc lịch kiểm tra lại | default=False, readonly=True, copy=False |
| [gs25_monitor_overdue](../../custom_addons/gs25_date_check/models/models.py#L293) | Boolean | Quá hạn kiểm tra lại | compute=_compute_gs25_monitor_overdue, search=_search_gs25_monitor_overdue |
| [gs25_monitor_due_today](../../custom_addons/gs25_date_check/models/models.py#L299) | Boolean | Đến hạn hôm nay | compute=_compute_gs25_monitor_due_today, search=_search_gs25_monitor_due_today |
| [gs25_last_handling_date](../../custom_addons/gs25_date_check/models/models.py#L400) | Datetime | Thời điểm xử lý gần nhất | readonly=True, copy=False |
| [gs25_last_handling_user_id](../../custom_addons/gs25_date_check/models/models.py#L406) | Many2one | res.users · Người xử lý gần nhất | readonly=True, copy=False |
| [gs25_date_check_record_ids](../../custom_addons/gs25_date_check/models/models.py#L415) | One2many | gs25.date.check.record · lot_id · Lịch sử phiếu kiểm tra | readonly=True, copy=False |

### gs25.date.check.record · DateCheckInspection

Tệp [models/weekly_inspection.py:22](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L22). Khai báo model models.Model · _inherit=gs25.date.check.record.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [inspection_required](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L25) | Boolean | — | readonly=True, copy=False |
| [inspection_revision](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L26) | Integer | Phiên bản kiểm đếm | readonly=True, copy=False |
| [inspection_line_ids](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L27) | One2many | gs25.date.check.inspection.line · record_id · Lịch sử kiểm đếm | readonly=True, copy=False |
| [current_inspection_line_ids](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L29) | One2many | gs25.date.check.inspection.line · record_id · Kiểm đếm hiện hành | compute=_compute_inspection |
| [snapshot_total](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L31) | Float | Tổng tồn snapshot | compute=_compute_inspection |
| [counted_total](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L32) | Float | Tổng thực đếm | compute=_compute_inspection |
| [inspection_uom_name](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L33) | Char | Đơn vị kiểm đếm | related=product_id.uom_id.name |
| [inspection_status](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L34) | Selection | [('new', 'Chưa chụp tồn'), ('pending', 'Chưa đếm đủ'), ('matched', 'Khớp tồn theo vị trí'), ('difference', 'Có sai lệch cần xác minh')] · Kết quả đối chiếu | compute=_compute_inspection |
| [expiry_remaining_days](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L38) | Integer | Số ngày HSD còn lại | compute=_compute_expiry_days |
| [expiry_status](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L39) | Selection | Trạng thái HSD | related=lot_id.gs25_expiry_status |
| [barcode](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L40) | Char | Barcode | related=product_id.barcode |
| [recount_reason](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L41) | Text | Lý do yêu cầu kiểm tra lại | copy=False |
| [decision_action](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L42) | Selection | ACTIONS · Phương án cuối cùng | readonly=True, copy=False |
| [decision_quantity](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L43) | Float | Số lượng duyệt | readonly=True, copy=False |
| [decision_review_at](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L44) | Datetime | Lịch kiểm tra lại đã duyệt | readonly=True, copy=False |
| [decision_reason](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L45) | Text | Căn cứ quyết định | readonly=True, copy=False |
| [decided_by_id](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L46) | Many2one | res.users · Người duyệt | readonly=True, copy=False |
| [decided_at](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L47) | Datetime | Duyệt lúc | readonly=True, copy=False |
| [handling_action](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L48) | Selection | ACTIONS · Phương án xử lý | compute=_compute_handling_action, store=True |
| [schedule_id](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L50) | Many2one | gs25.date.check.schedule · Lịch kiểm tra liên quan | check_company=True, copy=False, ondelete=restrict |

### gs25.date.check.inspection.line · DateCheckInspectionLine

Tệp [models/weekly_inspection.py:307](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L307). Khai báo model models.Model · _name=gs25.date.check.inspection.line.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [record_id](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L312) | Many2one | gs25.date.check.record | required=True, ondelete=cascade, readonly=True |
| [company_id](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L313) | Many2one | — | related=record_id.company_id, store=True |
| [location_id](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L314) | Many2one | stock.location · Vị trí | required=True, readonly=True, ondelete=restrict |
| [location_name](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L315) | Char | Vị trí | related=location_id.complete_name |
| [inspection_uom_name](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L316) | Char | Đơn vị | related=record_id.inspection_uom_name |
| [revision](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L317) | Integer | Lần kiểm đếm | required=True, readonly=True |
| [system_qty](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L318) | Float | Tồn hệ thống | readonly=True |
| [counted_qty](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L319) | Float | Lượng thực đếm | — |
| [counted](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L320) | Boolean | Đã đếm thực tế | — |
| [snapshot_at](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L321) | Datetime | Chụp tồn lúc | readonly=True |
| [snapshot_by_id](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L322) | Many2one | res.users · Người chụp tồn | readonly=True |
| [snapshot_expiry](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L323) | Datetime | HSD ghi nhận | readonly=True |
| [reason](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L324) | Text | Lý do đếm lại | readonly=True |
| [counted_at](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L325) | Datetime | Xác nhận số đếm lúc | readonly=True |
| [counted_by_id](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L326) | Many2one | res.users · Người kiểm đếm | readonly=True |
| [difference_qty](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L327) | Float | Chênh lệch | compute=_compute_difference |
| [is_difference](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L328) | Boolean | — | compute=_compute_difference |
| [editable](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L329) | Boolean | — | compute=_compute_editable |

- [_unique_position](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L331) · UNIQUE(record_id, revision, location_id)

### gs25.date.check.decision · DateCheckDecision

Tệp [models/weekly_inspection.py:385](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L385). Khai báo model models.TransientModel · _name=gs25.date.check.decision.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [record_id](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L389) | Many2one | gs25.date.check.record | required=True, readonly=True |
| [revision](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L390) | Integer | — | readonly=True |
| [action](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L391) | Selection | ACTIONS · Phương án cuối cùng | required=True |
| [quantity](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L392) | Float | Số lượng duyệt | required=True |
| [review_at](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L393) | Datetime | Ngày kiểm tra lại | — |
| [reason](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L394) | Text | Căn cứ quyết định | — |

### gs25.date.check.cancel.wizard · GS25DateCheckCancelWizard

Tệp [wizard/cancel_date_check_wizard.py:6](../../custom_addons/gs25_date_check/wizard/cancel_date_check_wizard.py#L6). Khai báo model models.TransientModel · _name=gs25.date.check.cancel.wizard.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [record_id](../../custom_addons/gs25_date_check/wizard/cancel_date_check_wizard.py#L12) | Many2one | gs25.date.check.record · Phiếu kiểm tra | required=True, readonly=True |
| [lot_id](../../custom_addons/gs25_date_check/wizard/cancel_date_check_wizard.py#L19) | Many2one | stock.lot · Số lô | related=record_id.lot_id, readonly=True |
| [product_id](../../custom_addons/gs25_date_check/wizard/cancel_date_check_wizard.py#L26) | Many2one | product.product · Sản phẩm | related=record_id.product_id, readonly=True |
| [cancel_reason](../../custom_addons/gs25_date_check/wizard/cancel_date_check_wizard.py#L35) | Text | Lý do hủy | required=True |

### gs25.date.check.process.wizard · GS25DateCheckProcessWizard

Tệp [wizard/process_date_check_wizard.py:5](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L5). Khai báo model models.TransientModel · _name=gs25.date.check.process.wizard.

| Trường | Kiểu | Nhãn/đối số quan hệ | Thuộc tính khai báo |
|---|---|---|---|
| [record_id](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L11) | Many2one | gs25.date.check.record · Phiếu kiểm tra | required=True, readonly=True |
| [lot_id](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L18) | Many2one | stock.lot · Số lô | related=record_id.lot_id, readonly=True |
| [product_id](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L25) | Many2one | product.product · Sản phẩm | related=record_id.product_id, readonly=True |
| [expiration_date](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L32) | Datetime | Ngày hết hạn | related=record_id.expiration_date, readonly=True |
| [quality_result](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L39) | Selection | Kết quả kiểm tra | related=record_id.quality_result, readonly=True |
| [proposed_action](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L45) | Selection | Phương án đã xác nhận | related=record_id.proposed_action, readonly=True |
| [checked_quantity](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L51) | Float | Số lượng xử lý | related=record_id.checked_quantity, readonly=True |
| [nvt_quantity](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L57) | Float | Tổng tồn kho hiện tại ở NVT | compute=_compute_nvt_quantity, readonly=True |
| [scrap_available_quantity](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L69) | Float | Tồn khả dụng để loại bỏ | digits=Product Unit, compute=_compute_scrap_availability |
| [scrap_stock_status](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L75) | Selection | [('empty', 'Không có tồn khả dụng'), ('insufficient', 'Không đủ tồn khả dụng'), ('no_access', 'Cần quyền Inventory')] | compute=_compute_scrap_availability |
| [next_check_date](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L109) | Datetime | Thời điểm kiểm tra lại | — |
| [processing_note](../../custom_addons/gs25_date_check/wizard/process_date_check_wizard.py#L113) | Text | Ghi chú xử lý | — |

## gs25_dashboard

## Kiểm tra trích xuất

Có 78 khai báo lớp với 845 khai báo trường và 28 biểu thức Constraint/UniqueIndex/Index. Các lớp kế thừa cùng một model được giữ theo tệp để truy xuất được lịch sử khai báo.
