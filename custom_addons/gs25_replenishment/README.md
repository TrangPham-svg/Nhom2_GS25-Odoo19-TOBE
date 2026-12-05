# GS25 – Replenishment Management

**Đề tài:** Phân tích và cải tiến quy trình quản lý hàng hóa tại GS25 chi nhánh Nguyễn Văn Trỗi.

**Nhóm 2 – Nhóm A (Đặt hàng bổ sung)** | `gs25_replenishment` | Odoo Community 19 | `19.0.3.0.0`

> Hệ thống mô phỏng phục vụ đồ án MIS, không phải hệ thống chính thức của GS25. Không kết nối trực tiếp POS hay kho tổng thực tế. Phiên bản này là source chuẩn bị tích hợp, chưa được xác nhận cài đặt hoặc chạy test thành công.

## 1. Bối cảnh và mục tiêu

AS-IS theo thông tin khảo sát đã trao đổi: POS hỗ trợ đề xuất đặt hàng dựa trên tồn kho và tiêu thụ; cửa hàng tiếp nhận hàng từ kho tổng, kiểm đếm, kiểm tra chất lượng và cập nhật hệ thống. Không coi toàn bộ AS-IS là thủ công. Cần đối chiếu BPMN và biên bản phỏng vấn cuối cùng trước khi chốt nhận xét báo cáo.

| Vấn đề cần khảo sát/xác nhận | Giải pháp TO-BE mô phỏng | Giá trị kỳ vọng |
|---|---|---|
| Dữ liệu bán và tồn cần đồng bộ | Import CSV, kiểm tra trùng, xuất bán chuẩn Inventory | Giảm nguy cơ sai lệch tồn |
| Nhu cầu bổ sung cần kiểm tra và duyệt | Min–Max theo tồn dự báo, phiếu đề xuất có lịch sử | Minh bạch quyết định đặt hàng |
| Cần theo dõi giao nhận giữa hai kho | Tuyến cung ứng DW–NVT và liên kết chứng từ | Truy vết luồng hàng |
| Cần thông tin kịp thời cho người xử lý | OdooBot theo sự kiện | Giảm bỏ sót công việc |

Các vấn đề trên là giả thuyết cải tiến, không phải sự cố đã được chứng minh tại GS25. Giá trị chưa được đo định lượng. Thu thập thời gian xử lý, tỷ lệ dòng lỗi/trùng, tỷ lệ thiếu hàng và khả năng truy vết trước/sau trên cùng kịch bản để đánh giá.

## 2. Phạm vi và tác nhân

- Cửa hàng trưởng: import POS, cấu hình mức tồn, duyệt/từ chối, xác nhận đặt hàng.
- Nhân viên cửa hàng: xem dữ liệu bán, lập và gửi đề xuất, tiếp nhận hàng theo quyền Inventory/Receiving.
- Nhân viên kho tổng: xem phiếu đã đặt hàng, xử lý xuất kho theo quyền Inventory.
- Quản trị viên: cấu hình kho, người dùng, tuyến cung ứng, Cron.
- POS bên ngoài: nguồn file, không phải API tích hợp. OdooBot là tác nhân hệ thống gửi thông báo, không phải người duyệt.
- Receiving chịu trách nhiệm kiểm nhận/chênh lệch; Date Check chịu trách nhiệm kiểm soát hạn dùng và xử lý hàng hết hạn. Không xây dựng lại hai module này.

## 3. Yêu cầu chức năng

| Mã | Chức năng | Thành phần | Trạng thái |
|---|---|---|---|
| F01 | Import CSV, kiểm tra, xuất bán và lưu lịch sử | `gs25.pos.sale.import`, `gs25.pos.sale.line` | Có source, chưa chạy |
| F02 | Cấu hình Min–Max, tính nhu cầu, tạo đề xuất thủ công/Cron | `stock.warehouse.orderpoint`, proposal | Có source, chưa chạy |
| F03 | Điều chỉnh, duyệt/từ chối, tạo yêu cầu cung ứng | proposal, line, reject wizard, stock.rule | Có source, chưa chạy |
| F04 | Theo dõi xuất, nhận, lưu kho | stock.picking, stock.move | Có liên kết chứng từ; xử lý chênh lệch và hoàn tất nghiệp vụ chưa đầy đủ |

### 3.1. Luồng TO-BE

```mermaid
flowchart TD
 A[Quản lý import CSV POS] --> B[Kiểm tra dữ liệu]
 B --> C[Xác nhận xuất bán NVT]
 C --> D[Kiểm tra Min–Max]
 T[Cron nếu bật] --> D
 D --> E{Có nhu cầu?}
 E -->|Không| Z[Kết thúc]
 E -->|Có| F[Lập phiếu DX]
 F --> G[Gửi duyệt]
 G --> H{Quản lý duyệt?}
 H -->|Không| R[Từ chối và ghi lý do]
 H -->|Có| I[Xác nhận đặt hàng]
 I --> J[DW/OUT]
 J --> K[NVT/IN: kiểm nhận]
 K --> L[NVT/STOR: lưu kho]
 K -. Chênh lệch .-> M[Receiving xử lý theo thiết kế tích hợp]
```

### 3.2. Nguyên tắc tính nhu cầu

Tồn dự báo về nguyên tắc = tồn hiện có + lượng sắp nhập − lượng sắp xuất trong phạm vi và thời điểm tính của Odoo. Nếu tồn dự báo thấp hơn Min, lấy số lượng `qty_to_order` chuẩn Odoo thông qua `_gs25_get_suggested_qty()`. Ví dụ đơn giản: forecast 5, Min 10, Max 30, nhu cầu 25. Không tự tính lại công thức sức bán × thời gian dự trữ. Bội số, đơn vị tính, tuyến và thời điểm dự báo có thể ảnh hưởng kết quả. Các trường lịch sử bán, lead days, coverage days, pack qty còn được giữ để tương thích/tham khảo; không phải công thức quyết định chính.

### 3.3. Trạng thái thực tế trong source

- Import: `draft → checked → done`; có `cancelled` và thao tác đặt lại nháp theo điều kiện model.
- Đề xuất: `draft → waiting → approved → ordered`; nhánh `rejected`, `cancelled` theo điều kiện nghiệp vụ.
- `ordered` nghĩa là đã tạo chứng từ cung ứng, không phải đã giao hoặc nhận đủ.
- Trạng thái giao nhận theo `stock.picking` chuẩn; không tạo trạng thái `received/done` giả trên phiếu đề xuất.

## 4. Business Rules (BR01–BR36)

Đây là baseline yêu cầu thiết kế, không phải chứng nhận toàn bộ quy tắc đã được thực thi. C = có cơ chế trong source, chưa chạy test; P = cần hoàn thiện hoặc xác minh thêm.

| Mã | Quy tắc | Mức |
|---|---|---|
| BR01 | Chỉ import giao dịch POS chưa xuất kho trên Odoo | P – quy trình vận hành |
| BR02 | CSV có mã hóa đơn, thời gian, mã sản phẩm, số lượng; nên có line_no | C |
| BR03 | Nhận diện sản phẩm bằng mã nội bộ/mã vạch | C |
| BR04 | Số lượng hợp lệ, dương, phù hợp đơn vị tính | C/P – kiểm thử làm tròn |
| BR05 | Kiểm tra file và khóa dòng giao dịch trùng | C |
| BR06 | Quản lý kiểm tra dữ liệu trước xác nhận | C |
| BR07 | Xuất bán qua picking/move chuẩn, không sửa quant trực tiếp | C |
| BR08 | Không xuất quá tồn khả dụng; chặn lô được cấp phát đã hết hạn | C/P – FEFO và lô thực bán chưa xác minh |
| BR09 | Lưu người xử lý, thời điểm, chứng từ; bảo vệ phiếu hoàn tất | C |
| BR10 | Min–Max cấu hình tại vị trí tồn NVT | C |
| BR11 | Min không âm, Max không nhỏ hơn Min | C |
| BR12 | Quy tắc bổ sung GS25 dùng trigger manual | C |
| BR13 | Dùng tồn dự báo chuẩn Odoo | C |
| BR14 | Chỉ đề xuất khi forecast dưới Min và nhu cầu dương | C |
| BR15 | Dùng qty_to_order, không dùng công thức tùy biến cũ | C |
| BR16 | Không lập lặp sản phẩm đang có đề xuất chưa xử lý | C/P – đồng thời cần test |
| BR17 | Kiểm tra thủ công hoặc Cron; Cron mặc định tắt khi cài mới | C |
| BR18 | Phiếu đề xuất có mã riêng và nhiều dòng sản phẩm | C |
| BR19 | Lưu snapshot tồn, forecast, Min–Max, số lượng đề xuất | C |
| BR20 | Hiển thị tồn khả dụng DW tại thời điểm lập | C |
| BR21 | Nhân viên lập/gửi duyệt, quản lý phê duyệt | C |
| BR22 | Số lượng duyệt không âm và phù hợp UOM | C/P |
| BR23 | Điều chỉnh số lượng phải có lý do | C |
| BR24 | Từ chối phải ghi lý do | C |
| BR25 | Chỉ xác nhận đặt hàng khi đã duyệt, chưa có chứng từ | C |
| BR26 | Kiểm tra lại nhu cầu, quy tắc và tồn khả dụng DW | C/P – không đảm bảo mọi trường hợp tranh chấp tồn |
| BR27 | Dùng stock.rule và tuyến liên kho, không tạo PO mô phỏng | C |
| BR28 | Bảo vệ trạng thái, khóa giao dịch và lưu lịch sử | C/P – cần kiểm thử concurrency |
| BR29 | Liên kết chứng từ kho với phiếu/dòng đề xuất | C/P – kiểm tra push và backorder |
| BR30 | DW xuất hàng bằng chứng từ Inventory | P – tích hợp |
| BR31 | NVT tiếp nhận và kiểm đếm thực tế | P – Receiving |
| BR32 | Kiểm tra chất lượng, lô, hạn dùng trước lưu kho | P – Receiving/Date Check |
| BR33 | Theo dõi lượng giao, nhận, chấp nhận và lưu kho | P – chưa có tổng hợp đầy đủ |
| BR34 | Xử lý giao thiếu, giao thừa, hàng không đạt và backorder | P |
| BR35 | Chỉ xác nhận hoàn tất nghiệp vụ khi xử lý hết chênh lệch | P – chưa có trạng thái hoàn tất riêng |
| BR36 | Gửi thông báo đúng vai trò, lưu dấu vết, tránh gửi lặp | C/P – 5 test chưa chạy |

## 5. Yêu cầu phi chức năng

| Mã | Yêu cầu / tiêu chí nghiệm thu |
|---|---|
| NFR01 | Phân quyền backend và record rules; kiểm thử gọi RPC trái quyền, không chỉ ẩn nút |
| NFR02 | Giao dịch nhất quán, rollback khi thất bại; kiểm thử đồng thời và trùng |
| NFR03 | Truy vết mã phiếu, người thực hiện, thời điểm và chứng từ kho |
| NFR04 | CSV tối đa 20.000 dòng theo source; đo thời gian và tài nguyên thực tế, chưa có benchmark |
| NFR05 | Giao diện tiếng Việt, thông báo lỗi dễ hiểu |
| NFR06 | Tương thích Odoo Community 19, PostgreSQL, Docker; không sửa core |
| NFR07 | Backup database và filestore, thử khôi phục trước nâng cấp |
| NFR08 | Không đưa mật khẩu, token, dữ liệu bán thật hoặc backup vào Git |

## 6. Use Case và đặc tả tóm tắt

| UC | Tác nhân | Tiền điều kiện | Luồng chính | Ngoại lệ / hậu điều kiện |
|---|---|---|---|---|
| UC01 Import POS | Quản lý | Có CSV, kho NVT | Tạo phiếu, tải file, kiểm tra | Báo lỗi/trùng; phiếu checked nếu hợp lệ theo model |
| UC02 Xác nhận xuất bán | Quản lý | Phiếu checked | Xác nhận, tạo và validate picking | Thiếu tồn/lô hết hạn: chặn; thành công: done |
| UC03 Xem lịch sử bán | Nhân viên, quản lý | Có quyền đọc | Mở list/pivot, lọc | Không được sửa dòng đã xử lý |
| UC04 Cấu hình Min–Max | Quản lý | Sản phẩm, kho NVT | Chọn orderpoint, nhập Min–Max | Chặn cấu hình sai |
| UC05 Tạo đề xuất | Nhân viên/quản lý/Cron | Có orderpoint | Kiểm tra forecast, tạo DX | Không có nhu cầu: không lập phiếu |
| UC06 Làm mới đề xuất | Nhân viên/quản lý | Phiếu nháp | Cập nhật snapshot, bỏ dòng không cần | Theo điều kiện model |
| UC07 Gửi duyệt | Nhân viên/quản lý | Phiếu nháp có dòng | Submit, NL02 | Chặn trạng thái sai; waiting |
| UC08 Duyệt/điều chỉnh | Quản lý | waiting | Sửa SL, lý do, approve | Chặn số lượng/lý do sai; approved, NL03 |
| UC09 Từ chối | Quản lý | Phiếu chờ duyệt | Mở wizard, nhập lý do | rejected, NL04 |
| UC10 Xác nhận đặt hàng | Quản lý | approved | Kiểm tra DW, chạy procurement | Thiếu hàng/nhu cầu thay đổi: chặn; ordered, NL05 |
| UC11 Xuất và nhận hàng | Kho tổng/cửa hàng | Có picking | DW/OUT, NVT/IN, NVT/STOR | Giao thiếu/backorder: cần kiểm thử tích hợp |
| UC12 Theo dõi cung ứng | Quản lý/kho tổng | Có quyền đọc | Mở chứng từ từ DX | Xem trạng thái kho; không suy ra đã nhận đủ từ ordered |

UC01–UC10 và UC12 có thành phần source tương ứng; UC11 dựa trên Inventory và Receiving, chưa nghiệm thu tích hợp.

## 7. Thiết kế dữ liệu

### 7.1. Model và bảng dự kiến

| Model | Bảng PostgreSQL theo quy ước ORM | Trường/quan hệ chính |
|---|---|---|
| gs25.pos.sale.import | gs25_pos_sale_import | name, company_id, warehouse_id, file_data, file_checksum, state, picking_id, processed_by_id, processed_date |
| gs25.pos.sale.line | gs25_pos_sale_line | import_id, receipt_ref, line_no, sale_datetime, product_id, uom_id, quantity, sale_key, is_processed, state |
| gs25.replenishment.proposal | gs25_replenishment_proposal | name, company_id, warehouse_id, requested_by_id, source, state, approved_by_id, rejected_by_id, reject_reason, picking_ids |
| gs25.replenishment.proposal.line | gs25_replenishment_proposal_line | proposal_id, product_id, orderpoint_id, uom_id, on_hand_qty, incoming_qty, outgoing_qty, forecast_qty, min_qty, max_qty, source_available_qty, suggested_qty, approved_qty, adjust_reason, move_ids |
| gs25.replenishment.reject.wizard | gs25_replenishment_reject_wizard | TransientModel; nhập lý do từ chối |
| res.company | res_company | gs25_store_warehouse_id, gs25_central_warehouse_id, tham số tương thích, gs25_auto_check |
| stock.warehouse.orderpoint | stock_warehouse_orderpoint | product_min_qty, product_max_qty, qty_forecast, qty_to_order, trigger, gs25_pack_qty |
| stock.picking | stock_picking | gs25_proposal_id |
| stock.move | stock_move | gs25_proposal_id, gs25_proposal_line_id |

Mixin `gs25.replenishment.mixin` là AbstractModel, không thiết kế bảng nghiệp vụ riêng. One2many và trường computed không mặc định là cột vật lý. Tên bảng trên chưa được đối chiếu schema PostgreSQL sau cài đặt.

### 7.2. ERD logic rút gọn

```mermaid
erDiagram
 RES_COMPANY ||--o{ POS_IMPORT : owns
 RES_COMPANY ||--o{ PROPOSAL : owns
 STOCK_WAREHOUSE ||--o{ POS_IMPORT : records
 STOCK_WAREHOUSE ||--o{ PROPOSAL : receives
 POS_IMPORT ||--o{ POS_LINE : contains
 STOCK_PICKING o|--o{ POS_IMPORT : sale_reference
 PRODUCT_PRODUCT ||--o{ POS_LINE : sold
 PROPOSAL ||--o{ PROPOSAL_LINE : contains
 PRODUCT_PRODUCT ||--o{ PROPOSAL_LINE : requested
 STOCK_ORDERPOINT o|--o{ PROPOSAL_LINE : basis
 PROPOSAL o|--o{ STOCK_PICKING : supply
 PROPOSAL_LINE o|--o{ STOCK_MOVE : traces
 STOCK_PICKING o|--o{ STOCK_MOVE : groups
```

Tên thực thể trong hình là bí danh dễ đọc, không phải tên bảng SQL. PK `id` do ORM quản lý; Many2one là quan hệ FK cần kiểm tra schema thực tế. Source có constraint mã phiếu, sản phẩm duy nhất trong phiếu và unique index khóa giao dịch đã xử lý. ERD vật lý phải trích xuất sau khi upgrade trên database test, không tự đoán kiểu cột, index hoặc FK.

## 8. Phân quyền

| Nghiệp vụ | Nhân viên | Quản lý | Kho tổng | Admin |
|---|---|---|---|---|
| Xem POS | Có | Có | Không theo ACL riêng | Có |
| Tạo/kiểm tra/xác nhận POS | Không | Có | Không | Có |
| Lập/gửi đề xuất | Có | Có | Không | Có |
| Duyệt/từ chối/đặt hàng | Không | Có | Không | Có |
| Xem phiếu ordered | Có | Có | Có | Có |
| Cấu hình Min–Max | Không qua menu GS25 | Có | Không qua menu GS25 | Có |
| Cấu hình công ty | Không | Không qua action hệ thống | Không | Có |

Nhóm `group_gs25_replenishment_user`, `group_gs25_replenishment_manager`, `group_gs25_replenishment_central`. Manager kế thừa user; system kế thừa manager. ACL POS line chỉ đọc cho user; backend cập nhật theo nghiệp vụ. Record rules theo company; kho tổng chỉ đọc đề xuất ordered nếu không đồng thời có nhóm cửa hàng. Quyền Inventory chuẩn có tính cộng dồn, chưa giới hạn kho tổng chỉ được thao tác DW; cần test và thiết kế rule bổ sung nếu yêu cầu. Không coi bảng này là kết quả kiểm thử bảo mật.

## 9. Thông báo OdooBot

| Mã | Sự kiện | Người nhận |
|---|---|---|
| NL01 | Cron tạo đề xuất mới | Quản lý |
| NL02 | Submit phiếu | Quản lý |
| NL03 | Approve | Người lập, hoặc quản lý nếu nguồn Cron |
| NL04 | Reject | Người lập, hoặc quản lý nếu nguồn Cron |
| NL05 | Tạo chứng từ cung ứng thành công | Kho tổng |

`_gs25_notify_users()` dùng `message_notify(author_id=base.partner_root.id, ...)` (lấy ID bằng `env.ref`), kèm liên kết phiếu. `message_post()` lưu lịch sử nghiệp vụ; người duyệt/từ chối vẫn được lưu riêng. Người nhận phải có quyền đọc. Đây là thông báo mail của Odoo, không phải chat riêng với bot; Inbox/email phụ thuộc cấu hình. Chưa xác minh hiển thị thực tế. Cron `ir_cron_gs25_replenishment_check` chạy mỗi ngày, mặc định inactive khi cài mới; `noupdate=1` nên nâng cấp không tự tắt Cron đã bật.

## 10. Kiến trúc và tích hợp

```mermaid
flowchart LR
 POS[CSV POS bên ngoài] --> R[gs25_replenishment]
 R --> I[Odoo Inventory]
 R --> M[mail / OdooBot]
 I <--> REC[gs25_receiving]
 I <--> DC[gs25_date_check]
 I --> DB[(PostgreSQL)]
```

Dependencies: `stock`, `product_expiry`, `mail`. Không phụ thuộc trực tiếp Receiving/Date Check; cùng dùng dữ liệu Inventory. Không dùng Purchase Order cho luồng nội bộ DW–NVT. Date Check xử lý hàng loại bỏ bằng scrap chuẩn; không trừ tồn lần nữa trong Replenishment. CSV hiện không chỉ định lô thực bán; kiểm tra hạn của lô đã cấp phát không chứng minh FEFO hoặc chọn lô thay thế. Cần xác minh cấu hình lô, hạn dùng, nhập lô hiện hữu, tồn bán được và hàng cách ly.

## 11. Cấu trúc source

```text
gs25_replenishment/
├── __init__.py
├── __manifest__.py
├── models/
│   ├── __init__.py
│   ├── models.py
│   ├── pos_sale_import.py
│   ├── stock_orderpoint.py
│   ├── replenishment_proposal.py
│   └── stock_picking.py
├── wizard/
│   ├── __init__.py
│   ├── reject_proposal_wizard.py
│   └── reject_proposal_wizard_views.xml
├── security/
│   ├── security.xml
│   └── ir.model.access.csv
├── data/
│   ├── ir_sequence_data.xml
│   └── ir_cron_data.xml
├── views/
│   ├── views.xml
│   ├── pos_sale_import_views.xml
│   ├── stock_orderpoint_views.xml
│   ├── replenishment_proposal_views.xml
│   └── stock_picking_views.xml
├── static/sample/pos_sales_sample.csv
├── tests/
│   ├── __init__.py
│   └── test_replenishment_flow.py
└── README.md
```

Không nạp các file cũ `models/purchase_order.py`, `views/purchase_order_views.xml`, `wizard/dw_response_wizard.py`, `wizard/dw_response_wizard_views.xml`, `data/res_partner_data.xml`. Controller/demo scaffold không sử dụng. Nếu database từng cài phiên bản Purchase cũ, cần đánh giá migration riêng; không xóa dữ liệu lịch sử tùy tiện.

## 12. Triển khai an toàn

Môi trường nhóm: Windows host, Docker Compose, Odoo 19, PostgreSQL, GitHub branch develop, Tailscale. Thư mục host `C:\Users\PC\GS25-Odoo`; repo `Nhom2_GS25-Odoo19-TOBE`. Giữ source staging tại `replenishment_development/gs25_replenishment` ngoài addons đang chạy.

1. Xác nhận hệ thống hiện tại đã phục hồi sau lỗi thiếu cột `res_company.gs25_store_warehouse_id`; không sửa SQL thủ công. Kiểm tra git status, phiên bản module và log.
2. Sao lưu database dev/demo và filestore tương ứng; thử khôi phục thành database test riêng (ví dụ `gs25_repl_test`). Không đưa backup lên Git.
3. Kiểm tra đủ 24 file, đối chiếu các thay đổi OdooBot mới nhất. Kiểm tra addons_path và cấu hình Docker thực tế; phối hợp các thành viên trước downtime.
4. Dừng Odoo trước khi thay toàn bộ module trong addons. Không chép từng file rồi restart. Giữ bản rollback code tương ứng với database.
5. Chỉ nâng cấp database test trước. Nếu module chưa cài thì dùng `-i`, nếu đã cài dùng `-u`. Ví dụ dưới đây giả định service `odoo`, entrypoint hỗ trợ lệnh `odoo`, database test đã tồn tại và cấu hình DB/addons được truyền đúng qua Compose. Xác minh trước khi chạy.

```powershell
cd C:\Users\PC\GS25-Odoo
docker compose stop odoo
docker compose run --rm odoo odoo -d gs25_repl_test -u gs25_replenishment --stop-after-init --test-enable --test-tags /gs25_replenishment
```

6. Đọc log, sửa lỗi nếu có, không coi exit code hoặc cú pháp Python là bằng chứng nghiệp vụ pass. Khi schema và code của mọi database đang phục vụ đã tương thích mới khởi động lại service. Nếu test thất bại, rollback code trước khi mở lại database cũ; khôi phục DB/filestore nếu đã bị thay đổi.
7. Sau nghiệm thu test, backup mới và thống nhất lịch nâng cấp dev/demo, cập nhật từng DB đã cài module, chạy smoke test, rồi commit/push develop. Không bật Cron trước khi test thủ công và test thông báo đạt.

### 12.1. Cấu hình nghiệp vụ

- Kho tổng DW, cửa hàng NVT cùng công ty; vị trí `DW/Tồn kho`, `NVT/Tồn kho`, `NVT/Đầu vào`, trung chuyển liên kho.
- NVT nhận hai bước; tuyến cung ứng từ DW đến NVT; xác minh rule pull/push và operation type, route trên orderpoint.
- Cấu hình sản phẩm lưu kho, đơn vị tính, tracking và expiration nếu cần; cấp quyền nhóm phù hợp.
- Thiết lập Min–Max, trigger manual. Đảm bảo không có quy tắc tự động khác tạo trùng nhu cầu.
- Import `static/sample/pos_sales_sample.csv`: 4 dòng, 3 hóa đơn, tổng 8; mã GS25-7UP và GS25-SW phải tồn tại hoặc tạo dữ liệu test phù hợp. Không dùng giao dịch thật đã xuất kho.

## 13. Kiểm thử và minh chứng

### 13.1. Kiểm thử native đã thực hiện trước custom module

Theo kết quả thao tác nhóm đã trao đổi: sản phẩm GS25-0030 (7UP Revive 1L), DW 70, NVT 30; xuất bán 25 làm NVT còn 5; Min 10, Max 30; Odoo đề xuất 25. Tạo và xác nhận DW/OUT/00004, NVT/IN/00005, NVT/STOR/00001. Kết quả DW 45, NVT 30, tổng 75. Đây là kết quả native được báo cáo, không phải test tự động custom module; cần lưu ảnh/log minh chứng tương ứng.

### 13.2. Bộ test source hiện tại

Tất cả 20 test dưới đây đang **chờ chạy Odoo**, chưa có kết quả PASS/FAIL.

| TC | Nội dung | Kỳ vọng |
|---|---|---|
| 01 | Cấu hình | Kho hợp lệ |
| 02 | Import và xuất bán | Tồn giảm đúng |
| 03 | Trùng giao dịch | Không trừ lần hai |
| 04 | Dòng sai | Phát hiện lỗi |
| 05 | Thiếu tồn | Chặn xuất |
| 06 | Bảo vệ import | Chặn sửa trái phép |
| 07 | Min–Max | Cấu hình hợp lệ |
| 08 | Nhu cầu | Số lượng theo Odoo |
| 09 | Luồng bổ sung | Tạo chứng từ liên kho |
| 10 | Từ chối | Lưu lý do |
| 11 | DW thiếu tồn | Chặn đặt hàng |
| 12 | Quyền đặt hàng | Chặn người không có quyền |
| 13 | Cron | Tạo đề xuất |
| 14 | Refresh | Cập nhật/bỏ dòng |
| 15 | Nhân viên import | Bị chặn |
| 16 | NL01 | Bot gửi quản lý |
| 17 | NL02 | Bot gửi quản lý |
| 18 | NL03 | Bot gửi người lập |
| 19 | NL04 | Bot gửi người lập |
| 20 | NL05 | Bot gửi kho tổng |

### 13.3. Test bổ sung trước nghiệm thu

- Cài mới và upgrade scaffold, nạp XML/XPath, API procurement Odoo 19.
- Validate đủ DW/OUT → NVT/IN → NVT/STOR; kiểm tra tồn, reservation và liên kết proposal trên mọi picking/move.
- Giao thiếu/thừa, backorder, hủy, trả hàng, hàng không đạt, cách ly; đối chiếu số lượng thực nhận/lưu kho.
- Lô hết hạn, FEFO, hàng đã giữ chỗ, đơn vị tính và Date Check scrap.
- Import đồng thời, hai quản lý đặt hàng cùng lúc, Cron lặp; kiểm tra rollback.
- Phân quyền RPC, người dùng nhiều nhóm/công ty, giới hạn DW/NVT.
- OdooBot hiển thị Inbox/email, người lập Cron, không gửi lặp; regression Receiving/Date Check.

Ghi kết quả từng test: mã, dữ liệu đầu vào, bước thực hiện, kỳ vọng, thực tế, PASS/FAIL, ảnh/log, người kiểm thử và ngày. Quay clip demo sau khi đạt.

## 14. Danh sách sơ đồ và tài liệu cần hoàn thiện

Theo `DoAn_MIS.pptx`, yêu cầu nêu rõ BPMN AS-IS/TO-BE (nếu có), vấn đề/giá trị cải tiến, tùy chỉnh Odoo, add-on và demo/clip. Các UML/ERD dưới đây là đề xuất thiết kế bổ sung, không khẳng định thầy bắt buộc tất cả.

| Ưu tiên | Sơ đồ | Nội dung |
|---|---|---|
| 1 | BPMN AS-IS | Quy trình đặt hàng thực tế, phần POS tự động hiện có, tác nhân, vấn đề có minh chứng |
| 1 | BPMN TO-BE | Import POS, Min–Max, duyệt, DW–NVT; nối Receiving và Date Check đúng ranh giới |
| 1 | Use Case tổng quan | UC01–UC12, phân quyền, đặc tả ở mục 6 |
| 1 | ERD logic | Phiếu/dòng bán, phiếu/dòng đề xuất, orderpoint, picking/move |
| 2 | Sequence F01 | Quản lý → UI → import model → Inventory → DB |
| 2 | Sequence F02 | Người dùng/Cron → proposal → orderpoint → mail |
| 2 | Sequence F03 | Submit, approve/reject, procurement, OdooBot |
| 2 | Sequence F04 | DW/OUT, NVT/IN, NVT/STOR, Receiving; chỉ vẽ luồng đã xác minh hoặc đánh dấu thiết kế |
| 2 | ERD vật lý | Trích schema PostgreSQL sau upgrade, PK/FK, index, kiểu dữ liệu |
| 2 | State diagram | Import và proposal theo state thực tế; picking riêng |
| 3 | Component diagram | Replenishment, Inventory, mail, Receiving, Date Check |
| 3 | Deployment diagram | Máy thành viên, Tailscale, Windows host, Docker, Odoo, PostgreSQL, GitHub |

Không cần vẽ Activity Diagram trùng toàn bộ BPMN nếu không có yêu cầu riêng. Chốt sơ đồ vật lý và sequence sau khi kiểm thử source cuối cùng; lưu draw.io và ảnh export vào tài liệu nhóm theo quy ước repo.

## 15. Giới hạn và việc tiếp theo

Source 19.0.3.0.0 đã chuẩn bị đủ file nhưng chưa tích hợp. F04 chưa tổng hợp lượng giao/nhận/lưu và chưa xử lý đầy đủ chênh lệch, backorder, hoàn tất. Cần xác minh truyền liên kết qua push rules, quyền kho theo vị trí, lô/FEFO, khả năng tương thích API Odoo 19, thông báo và concurrency. Không tuyên bố đã cải tiến thành công hay đã nghiệm thu trước khi có minh chứng. Ưu tiên: phục hồi môi trường hiện tại → backup → tích hợp test → sửa lỗi → test liên module → hoàn thiện sơ đồ/báo cáo → demo.


