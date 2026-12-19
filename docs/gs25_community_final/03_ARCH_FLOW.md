# ARCH-01–02 và FLOW-01 · Kiến trúc và quy trình liên thông

## ARCH-01 · Kiến trúc GS25 Odoo Community

Odoo 19 Community đảm nhiệm Web Client, ORM, phân quyền, Chatter, hàng đợi cron, kho, tuyến cung ứng, lot/hạn dùng và chứng từ kho. Ba Add-on GS25 triển khai các quy trình nghiệp vụ trên model chuẩn và model riêng. GS25 Dashboard cung cấp thành phần OWL dùng chung, mỗi ứng dụng cung cấp truy vấn, KPI và action của mình. XML kế thừa form/menu, QWeb/OWL và SCSS giới hạn phạm vi trong Web Client. GS25 sử dụng action và form gốc cho các chứng từ liên thông.

```mermaid
flowchart LR
    U["Admin, CHT, NVT, DW"] --> B["Chrome và Odoo Web Client"]
    B --> V["Menu, form XML và UI scoped"]
    V --> O["Odoo 19 ORM và dịch vụ action"]
    V --> W["OWL và dashboard component dùng chung"]
    W --> O
    O --> S["Stock, product expiry, Mail, cron"]
    O --> A["Replenishment, Receiving và Date Check"]
    A --> S
    A --> D["PostgreSQL GS25"]
    S --> D
    O --> F["Filestore tệp đính kèm và assets"]
```

| Lớp | Thành phần tại baseline | Trách nhiệm |
|---|---|---|
| Truy cập | `127.0.0.2:8069`, `odoo19-gs25-dev` | Runtime DEV với `dbfilter = ^gs25_mis_dev$` và source bind mount chỉ đọc. |
| Nghiệp vụ | Odoo Community và 4 module GS25 | Model, giao dịch, ACL, domain, record rule, kiểm tra nghiệp vụ ở máy chủ. |
| Dữ liệu | PostgreSQL `gs25_mis_dev`, filestore DEV | Bản ghi nghiệp vụ, dữ liệu danh mục, tệp đính kèm, asset và chứng từ kho. |
| Vận hành | Runtime DEMO riêng, endpoint sẵn có | DEV chỉ phục vụ DB DEV. Các bản sao thử trước đây là môi trường bằng chứng, khác MIS DEV. |

[Manifest Replenishment](../../custom_addons/gs25_replenishment/__manifest__.py) · [Manifest Receiving](../../custom_addons/gs25_receiving/__manifest__.py) · [Manifest Date Check](../../custom_addons/gs25_date_check/__manifest__.py) · [Dashboard OWL](../../custom_addons/gs25_dashboard/static/src/dashboard.js)

## ARCH-02 · Liên kết giữa các Add-on

```mermaid
flowchart LR
    O["Odoo Stock, Product Expiry và Mail"]
    RP["Replenishment"]
    RC["Receiving"]
    DC["Date Check"]
    DB["GS25 Dashboard dùng chung"]
    POS["POS CSV của GS25"]
    POS -->|Dòng bán và đợt import| RP
    RP -->|DX, picking và move có liên kết| RC
    RC -->|Kết quả đếm, QC và nguồn đủ điều kiện| RP
    DC -->|Cam kết loại bỏ và giữ theo vị trí| RP
    RC -->|Cấu hình vị trí cách ly dùng chung| DC
    DC -->|Điều chuyển, lot và Scrap| O
    RC -->|Tồn, vị trí, lot và chứng từ kho| O
    RP -->|Định mức, stock rule và giữ chỗ| O
    RP -->|3 tab và drill-down| DB
    RC -->|4 tab và drill-down| DB
    DC -->|4 tab và drill-down| DB
```

| Quan hệ | Cơ chế triển khai | Hệ quả nghiệp vụ |
|---|---|---|
| RP → Receiving | `stock.rule.run` gắn `gs25_proposal_id` và `gs25_proposal_line_id`, graph `move_orig_ids/move_dest_ids` nối từng bước | Điều hướng DX → DW/OUT → NVT/IN và chứng từ thực; backorder là nhánh nguồn thực. |
| Receiving → RP | Receiving mở rộng `stock.warehouse._gs25_eligible_inbound_qty`, ngân sách dùng chung theo receipt move | Hạn chế I theo lượng khớp SKU đã đếm/QC và phần DW đã giao. Chống cộng lại một lượng qua nhiều bước. |
| DC → RP | `_gs25_stock_holds` đọc `_gs25_position_commitments` nếu model/hook hiện diện | Trừ phần giữ theo vị trí còn chưa ghi sổ và cam kết loại bỏ. Khi hàng đã vào vị trí cách ly, loại bằng cây vị trí. |
| Receiving → DC | DC đọc `gs25.receiving.quarantine.config` theo công ty khi xử lý cách ly | Có chốt yêu cầu cấu hình hợp lệ. Manifest Date Check phụ thuộc Stock, Product Expiry, Mail, Dashboard. Liên kết Receiving này kiểm ở runtime. |
| Cả ba → Dashboard | Mỗi Add-on có provider và action `action_dashboard`. Dashboard chung gọi dữ liệu theo quyền, dùng action/domain có thật khi drill-down | Phân biệt số chứng từ, số dòng, SKU và lượng theo ĐVT. Dashboard phục vụ đọc và điều hướng. |

[Adapter Chứng từ cung ứng](../../custom_addons/gs25_receiving/models/workspace_replenishment.py) · [Hook tồn Receiving](../../custom_addons/gs25_receiving/models/eligible_stock.py) · [Hook thực hiện Date Check](../../custom_addons/gs25_date_check/models/inspection_execution.py) · [Dịch vụ Dashboard chung](../../custom_addons/gs25_dashboard/dashboard.py)

### Ba báo cáo Date Check và 11 tab Dashboard

| Nội dung | Mô hình/đường vào thực tế |
|---|---|
| Tình trạng hạn sử dụng | List `stock.lot` trong phạm vi có tồn bán hoặc tồn cách ly của DC. |
| Kết quả xử lý hàng hóa | List/Pivot/Graph `gs25.date.check.record`, domain đã duyệt hoặc hoàn tất và filter mặc định đã xử lý. |
| Theo dõi kiểm tra lại | List `stock.lot` theo phương án theo dõi, lịch hẹn và phạm vi tồn/hoàn tất. |
| Dashboard | RP 3 tab Tổng quan, Nhu cầu, Cung ứng. Receiving 4 tab Tiếp nhận, Chất lượng, Ngoại lệ, Bổ sung lên kệ. Date Check 4 tab HSD, Xử lý, Lịch, Cách ly. |

[Ba action báo cáo Date Check](../../custom_addons/gs25_date_check/views/date_check_report_views.xml#L213) · [Đối chiếu các đợt nghiệm thu](04_NGHIEM_THU_VA_FREEZE.md#kết-quả-kiểm-thử-theo-phạm-vi)
## FLOW-01 · Liên thông từ nhu cầu đến tồn có thể bán

```mermaid
flowchart TD
    A["POS cập nhật tồn và lịch sử hợp lệ"] --> B["Tồn đủ điều kiện và dự báo"]
    D["Date Check ghi nhận theo vị trí"] --> E["Ưu tiên bán, theo dõi hoặc giữ hàng"]
    E --> B
    E -->|Đã duyệt loại bỏ| X["Ghi điều chuyển cách ly và chốt Scrap"]
    X --> B
    B --> C["Tạo DX theo Min–Max"]
    C --> M{"Cửa hàng trưởng duyệt?"}
    M -->|Trả bổ sung| C
    M -->|Từ chối hoặc hủy hợp lệ| T["Lưu lý do và lịch sử"]
    M -->|Duyệt và đặt| W["DW tiếp nhận, soạn FEFO, kiểm và bàn giao"]
    W -->|Chưa giao hết| R["Chuyến sau hoặc backorder"]
    R --> W
    W -->|Lượng đã bàn giao| N["NVT tiếp nhận và kiểm đếm theo nguồn"]
    N --> Q["QC trên lượng thực đếm"]
    N -->|Sai lệch khi nhận| SL["Hồ sơ SL"]
    Q -->|Không đạt hoặc chờ xác minh| KD["Hồ sơ KĐ, giữ hoặc ghi cách ly"]
    SL --> P["Phương án, đối soát và theo dõi"]
    KD --> P
    Q -->|Đủ điều kiện nhập| I["NVT/IN và chuyển lưu kho"]
    I --> S["NVT/STOR và bổ sung kệ khi đủ điều kiện"]
    S --> B
    P -->|Thay đổi tồn có chứng từ thật| B
    C --> DB["Dashboard và drill-down theo quyền"]
    N --> DB
    D --> DB
```

1. **Cửa hàng lập DX.** NVT dùng dữ liệu của kho phụ trách. Quản lý duyệt và xác nhận đặt. Định mức GS25 ở trigger thủ công, cron GS25 có thể lập DX theo cấu hình công ty.
2. **DW xử lý chuyến.** Tiếp nhận yêu cầu, kiểm nguồn theo FEFO, checklist, xuất và bàn giao qua các bước có sẵn. Lượng chưa giao thuộc chuyến sau. SL tại cửa hàng được tính từ lượng đã bàn giao và lượng thực đếm.
3. **NVT nhận và xử lý.** Snapshot theo nguồn/lô và phiên đếm. QC chốt đủ kết quả, tách lượng đạt với hai loại ngoại lệ. SL/KĐ có lịch sử, minh chứng, phần giao nhau và quyền phản hồi/xử lý. Giữ vật lý và điều chuyển cách ly có mốc riêng. NVT/IN, NVT/STOR và chứng từ lên kệ hiển thị khi có quan hệ thực.
4. **Date Check chạy song song.** Lịch và lượt kiểm ghi cả kết quả bình thường, còn lô bất thường đi qua snapshot, quyết định và xử lý. Tồn được giữ hoặc ghi cách ly giảm phần đủ điều kiện. Scrap chỉ ghi qua chốt tại ALG-10.
5. **Dashboard theo dõi.** Chỉ số và các đường drill-down áp dụng domain công ty và phạm vi của từng ứng dụng. Tác vụ kho vẫn quay về chứng từ và kiểm quyền.

**Bằng chứng.** Hồi quy cô lập bao phủ procurement, kho nguồn, đếm/QC, Forecast, Date Check và phân quyền theo từng đợt. Smoke MIS DEV đóng băng đã mở DX, Receiving, Date Check và 11 tab Dashboard ở hai độ phân giải. Receiving #42 còn BLOCKED ở phần giao nhau. [Chi tiết nghiệm thu](04_NGHIEM_THU_VA_FREEZE.md) · [Điều kiện và công thức](02_ALG_04_10_TON_KHO_NHAN_HANG_DATE_CHECK.md)
