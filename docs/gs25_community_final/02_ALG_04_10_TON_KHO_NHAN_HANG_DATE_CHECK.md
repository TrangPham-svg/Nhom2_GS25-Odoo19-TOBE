# ALG-04–10 · Tồn kho, Receiving và Date Check

Đặc tả theo source `ad1c57d`. Ví dụ dùng ĐVT tồn kho và là số liệu minh họa. Xem môi trường từng phép thử trong [ma trận nghiệm thu](04_NGHIEM_THU_VA_FREEZE.md).

## ALG-04 · Tồn kho đủ điều kiện

**Mục đích và đầu vào.** Tách tồn vật lý P, tồn đủ điều kiện E và khả dụng A từ cây vị trí nội bộ của kho theo công ty, quant không owner, SKU/lô/HSD, package, reservation, Scrap nháp, giữ hàng Date Check và vị trí loại trừ của Receiving.

**Công thức.** Quant bị loại trọn có `eligible_i = 0`. Quant còn lại có `eligible_i = qty_i − hold_exact_i − hold_legacy_i`, mỗi hold giới hạn ở phần dương còn lại. `P = Σ qty_i`, `E = Σ eligible_i` và `A = max(0, Σ (eligible_i − reserved_i + credit_i))` trên quant eligible khác 0. Credit chỉ bù reservation của chính thao tác và giới hạn bởi đã giữ thực.

```mermaid
flowchart TD
    A["Lấy quant theo công ty, kho và SKU"] --> B["Chọn cây vị trí, nạp giữ hàng"]
    B --> C{"Nguồn và lô hợp lệ?"}
    C -->|Không| D["Loại quant và tránh trừ hold lại"]
    C -->|Có| E["Trừ hold theo vị trí rồi theo lô cũ"]
    E --> F["Áp ngưỡng DW khi tính cung ứng"]
    D --> G["Tổng hợp P và E"]
    F --> G
    G --> H["Trừ giữ chỗ và trả A"]
```

1. Loại cây vị trí inactive, rễ cách ly, đích trả hàng DW và đích đã dùng cho cách ly/trả. Loại kiện, Scrap nháp theo bucket, thiếu lô bắt buộc, hết hạn hoặc thiếu HSD bắt buộc.
2. Phân bổ hold theo vị trí và lô theo thứ tự vị trí/quant ổn định. Đối với bucket đã loại, bù cùng hold theo điều kiện mã nguồn để tránh trừ hai lần. Legacy dùng hold theo lô.
3. Khi `supply=True`, áp ngưỡng Receiving. Nhãn cận hạn tại cửa hàng tự nó chưa loại toàn bộ một lô khỏi tồn bán.
4. Trả P/E/A, các quant và lý do. Ví dụ P = 20, có 4 hết hạn, 3 giữ ở bucket khác và 5 reservation hợp lệ thì E = 13, A = 8.

**Ngoại lệ, source và test.** Quant âm phải qua phép gộp theo bucket ở ALG-07. `StockWarehouse._gs25_qualified_stock`, `_gs25_stock_holds`, hook `_gs25_excluded_stock_locations` của Receiving, và `_gs25_position_commitments` của DC. Có PASS lịch sử cho giữ một phần, Scrap nháp, đặt chỗ và vị trí cách ly. Nhóm Adaptive trong bộ 70 ca cô lập kiểm nhánh chất lượng/dự báo. [eligible_stock.py:86](../../custom_addons/gs25_replenishment/models/eligible_stock.py#L86) · [Hook Receiving](../../custom_addons/gs25_receiving/models/eligible_stock.py) · [Hook Date Check](../../custom_addons/gs25_date_check/models/inspection_execution.py#L426)

## ALG-05 · Tồn dự báo và tránh cộng trùng

**Mục đích và đầu vào.** Dự báo từ E, move `waiting/confirmed/partially_available/assigned`, nguồn/đích, move cha, ETA và snapshot Receiving.

**Công thức.** `F = E + I − O`. I là move vào qua ranh giới kho đủ điều kiện, cộng NVT/IN qua transit nếu chưa nằm trong upstream đã có. O gồm reservation đủ điều kiện theo bucket và phần nhu cầu không có dòng chi tiết `max(0, demand − exact)`. Adaptive chỉ tính trong kỳ H; nhập thiếu/quá ETA hoặc muộn tách khỏi I trong kỳ. Xuất thiếu/quá ETA tính tại hiện tại, xuất ngoài kỳ ở đuôi. Chuỗi sự kiện cho mức tồn thấp nhất trong kỳ và đỉnh đuôi.

```mermaid
flowchart TD
    A["Tồn đủ điều kiện và move mở"] --> B["Xác định ranh giới, nguồn và upstream"]
    B --> C["Tính I một lần theo ngân sách receipt"]
    B --> D["Tính O theo giữ chỗ hợp lệ và phần chưa giữ"]
    C --> E{"Dự báo Adaptive?"}
    D --> E
    E -->|Không| F["F bằng E cộng I trừ O"]
    E -->|Có| G["Phân kỳ theo ETA"]
    G --> H["F theo kỳ, tồn thấp nhất và đỉnh muộn"]
```

1. Bỏ move done/cancel, điều chuyển nội bộ và nguồn loại trừ. Không cộng cả NVT/IN và STOR cho cùng lượng.
2. Giới hạn inbound theo nguồn done/pending, gạt lô đã biết không hợp lệ. Receiving dùng ngân sách receipt move một lần, giới hạn bởi phần nhỏ hơn giữa đã giao và lượng khớp đã đếm/đạt QC. Nếu chưa chốt thì dùng lượng receipt move. Đường nội bộ đã tạo trực tiếp từ lượng QC đạt dùng kết quả tương ứng.
3. Tính O bằng reservation đủ điều kiện dùng một lần và lượng chưa phân bổ. Dùng E làm cơ sở.
4. Ví dụ E = 20, đang chuyển 10 nhưng chỉ có 7 nguồn đã QC đạt, O = 4 thì F = 23. Nếu 7 về ngoài kỳ Adaptive còn O trong kỳ, `F_H = 16` và ghi 7 về muộn.

**Đầu ra, ngoại lệ, source và test.** Trả I/O/F, kết quả ETA và cảnh báo. `StockWarehouse._gs25_forecast_boundaries`, `_gs25_qualified_forecast`, `_gs25_adaptive_forecast` và override `_gs25_eligible_inbound_qty` của Receiving. PASS `test_forecast_by_covered_source_and_count_boundary`, `test_merged_dispatch_origins_count_once_in_receiving_and_forecast` và các nhóm Adaptive ETA/QC ở bộ cô lập 70. [eligible_stock.py:277](../../custom_addons/gs25_replenishment/models/eligible_stock.py#L277) · [Workspace tests](../../custom_addons/gs25_receiving/tests/test_workspace_operations.py)

## ALG-06 · Khả năng cung ứng kho tổng

**Mục đích và đầu vào.** Đối chiếu lượng duyệt với nguồn DW theo công ty, tuyến, vị trí, lô, ngưỡng HSD, reservation và cấu hình ĐVT.

**Quy tắc.** `A_DW = Σ qty_allocatable` từ bucket hợp lệ sau FEFO. Lúc lập, `shortage = max(0, round_UoM(Qraw − A_DW))`. Adaptive áp cap ở ALG-03. Fixed giữ lượng nhu cầu, ghi thiếu nguồn và khi đặt yêu cầu `approved_qty ≤ A_DW`. Giữ đủ cho tất cả move DW trước khi hoàn tất.

```mermaid
flowchart TD
    A["Xác nhận DX đã duyệt"] --> B["Khóa nguồn DW và định mức"]
    B --> C["Tính khả dụng DW theo lô hợp lệ"]
    C --> D{"Nguồn đủ và quyết định hợp lệ?"}
    D -->|Không| E["Chặn đặt hàng"]
    D -->|Có| F["Tạo move theo tuyến và giữ nguồn"]
    F --> G{"Giữ đủ và khớp kế hoạch?"}
    G -->|Không| E
    G -->|Có| H["DX Đã đặt hàng"]
```

1. Áp lọc từ ALG-04 và ngưỡng HSD Receiving theo sản phẩm/danh mục.
2. Tính lại dưới khóa khi đặt; kiểm quan hệ định mức, nhu cầu, lượng đã duyệt và nguồn. Chạy tuyến Odoo và giữ nguồn khả dụng.
3. Ví dụ Q Fixed = 12, A_DW = 9, thiếu 3. Đặt cả 12 bị chặn. Nếu nguồn thay đổi, không có move DW hoặc giữ không đủ thì giao dịch dừng.

**Đầu ra, source và test.** Snapshot nguồn/thiếu và procurement nếu qua chốt. `GS25ReplenishmentProposal._gs25_get_replenishment_candidates` và `action_create_supply_order`, `StockWarehouse._gs25_qualified_allocations`. PASS `test_11_central_insufficient_stock` và `test_w10_core_demand_dw_capacity_and_cancelled_forecast`. [replenishment_proposal.py:987](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L987)

## ALG-07 · Phân bổ hàng theo lô và FEFO

**Mục đích và đầu vào.** Chọn nguồn theo SKU, vị trí/lô, ngày loại bỏ, ngày nhập, reservation, yêu cầu và rounding.

**Quy tắc.** Sắp xếp `removal_date or datetime.max`, `in_date or datetime.max`, rồi ID quant. Gộp free trong bucket vị trí/lô, làm tròn xuống và giới hạn 1 với serial. Lấy tuần tự `take = min(còn yêu cầu, lượng bucket)`.

```mermaid
flowchart TD
    A["Quants đủ điều kiện"] --> B["Xếp ngày loại bỏ, ngày nhập và ID"]
    B --> C["Gộp free theo vị trí và lô, làm tròn xuống"]
    C --> D["Lấy theo thứ tự cho tới đủ hoặc hết nguồn"]
    D --> E["Ghi move line nguồn và lô"]
    E --> F{"Bucket và tổng lượng còn khớp?"}
    F -->|Không| G["Chặn hoặc yêu cầu soạn lại"]
    F -->|Có| H["Giữ lô hoặc tiếp tục xuất"]
```

1. Lọc đủ điều kiện trước. Thiếu ngày loại bỏ xếp sau lô có ngày loại bỏ. Hai khóa tiếp theo xử lý trường hợp đồng hạng.
2. Tạo kế hoạch vị trí/lô rồi giữ đúng các move line. Tại DW kiểm lại nguồn/lô và điều kiện giao.
3. Ví dụ A loại bỏ sớm hơn có 5, B chưa có ngày loại bỏ có 4, cần 7. Nếu B còn hợp lệ theo HSD, lấy 5 A và 2 B. HSD dùng làm cổng hợp lệ, khác ngày loại bỏ dùng để xếp.

**Đầu ra, ngoại lệ, source và test.** Kế hoạch hoặc lỗi nếu không đủ/lô bị loại/kế hoạch thay đổi. `StockWarehouse._gs25_qualified_allocations`, `_gs25_take_qualified_stock`, `_gs25_check_qualified_move_plan` và `StockPicking.action_gs25_reserve_dispatch`, `_gs25_check_dispatch_stock`. PASS lịch sử `test_w10_rp02_refresh_fefo_ignores_reserved_and_excluded_stock` và `test_rc11_fefo_exact_location_and_lot_trace`. [eligible_stock.py:174](../../custom_addons/gs25_replenishment/models/eligible_stock.py#L174) · [stock_picking.py:116](../../custom_addons/gs25_replenishment/models/stock_picking.py#L116)

## ALG-08 · Sai lệch kiểm đếm và QC

**Mục đích và đầu vào.** So lượng đã bàn giao theo nguồn với thực đếm, kiểm chất lượng theo lô và lượng, lập SL/KĐ có minh chứng và kiểm phần giao nhau.

**Công thức.** Dòng chưa đếm là `pending`. Cùng SKU `delta = counted − shipped`. Giao sai SKU dùng `delta = −shipped` đối với phần dự kiến và theo lượng thực đếm đối với phần nhận sai, tránh trừ khác ĐVT. QC `đạt + rejected = thực đếm` và `rejected = failed + verification`. Verification khai rõ hoặc xác định theo trạng thái lô/sai/hàng ngoài danh sách. Khi xử lý phần giao nhau, `overlap_done = max(0, min(overlap_qty, counterpart.executed_qty − (counterpart.quantity − overlap_qty)))` từ dòng đối ứng phù hợp.

```mermaid
flowchart TD
    A["Snapshot lượng đã bàn giao"] --> B["Đếm và xác nhận từng dòng"]
    B --> C{"Hoàn tất phiên đếm?"}
    C -->|Không| B
    C -->|Có| D["Chốt đếm và lập SL nếu lệch"]
    D --> E["QC lô, HSD, điều kiện và minh chứng"]
    E --> F{"QC đủ và khớp tổng lượng?"}
    F -->|Không| E
    F -->|Có| G["Chốt QC và lập KĐ nếu có ngoại lệ"]
    G --> H["Nhập lượng đạt hoặc ghi cách ly theo căn cứ"]
    G --> I["Xác minh giao nhau và theo dõi phương án"]
```

1. Snapshot lượng giao theo lô/nguồn và phiên. Ghi dấu đã đếm riêng với giá trị số. Sửa lượng theo chốt xác nhận lại. Dòng 0 đã xác nhận là kết quả hợp lệ.
2. Đồng bộ SL khi thiếu, thừa, sai hoặc ngoài danh sách. Hàng chưa bàn giao thuộc chuỗi cung ứng.
3. Kiểm bao bì, niêm phong, tình trạng, bảo quản, lô/HSD, lý do và bằng chứng. Chặn chốt nếu thiếu phân loại, không đúng revision, không khớp thực đếm hoặc vi phạm cổng lô/HSD.
4. Sinh KĐ cho lượng không đạt và chờ xác minh. Phần thừa/sai/ngoài danh sách giao nhau với lỗi QC cần xác minh. Giữ vật lý khác số lượng đã ghi chứng từ cách ly, nhập và lưu kho.
5. Ví dụ giao 10, đếm đúng SKU 12 thì SL thừa 2. QC đạt 9, không đạt 2, chờ 1 đúng tổng 12. Hai lượng ngoại lệ cần xác minh phần thực sự giao nhau trước khi ghi tồn.

**Đầu ra và ngoại lệ.** Phiên đếm/QC, SL/KĐ, hồ sơ/điều kiện chốt và lượng xử lý. Hàng hết hạn, thiếu HSD bắt buộc, dưới ngưỡng, HSD đổi hoặc lô không xác minh không đủ điều kiện ghi đạt theo cổng QC.

**Source và test.** `ReceivingCountLine._compute_difference`, `ReceivingQualityLine._compute_qc_quantity_split`, `_gs25_quality_confirmation_values`, `StockPicking.action_gs25_confirm_count`, `action_gs25_confirm_quality`, `_gs25_after_count_confirmed`, `_gs25_after_quality_confirmed` và `_gs25_rc4_overlap_done`. PASS `test_quality_action_requires_complete_draft_and_respects_receipt_role` ở bộ 70 ca; MIS DEV mở bảng và drawer. Receiving #42 giữ BLOCKED. [receiving_line.py:111](../../custom_addons/gs25_receiving/models/receiving_line.py#L111) · [picking_exception.py](../../custom_addons/gs25_receiving/models/picking_exception.py) · [exception_resolution.py:393](../../custom_addons/gs25_receiving/models/exception_resolution.py#L393)

## ALG-09 · Kiểm tra HSD và phương án xử lý

**Mục đích và đầu vào.** Ghi lượt kiểm theo lịch/ngoài lịch, lô/HSD, tồn theo vị trí, lượng đếm, tình trạng hàng, phương án và ngày theo dõi.

**Công thức.** Lot `no_date` nếu thiếu HSD; `expired` nếu timestamp HSD ≤ hiện tại; `near_expiry` nếu chưa hết nhưng ngày địa phương ≤ hôm nay + 2 ngày theo `_compute_gs25_expiry_status`; còn lại `normal`. Ngày còn lại là phần chênh giữa ngày HSD và ngày hiện tại trong ngữ cảnh. `snapshot_total = Σ system_qty` và `counted_total = Σ counted_qty` của dòng đã đếm trong phiên hiện tại. Chênh ở một vị trí vẫn là chênh dù tổng bằng nhau. Lượng duyệt dương và ≤ thực đếm. Ưu tiên bán cần hàng đạt, còn hạn và đủ điều kiện đối soát. Theo dõi yêu cầu `now < review_at < expiry`.

```mermaid
flowchart TD
    A["Lịch hoặc lượt kiểm ngoài lịch"] --> B["Kiểm HSD, hàng và vị trí"]
    B --> C{"Bình thường và khớp?"}
    C -->|Có| D["Ghi lượt kiểm bình thường"]
    C -->|Không| E["Lập DC và snapshot theo vị trí"]
    E --> F["Đếm đủ và gửi quản lý"]
    F --> G{"Quản lý quyết định"}
    G -->|Đếm lại| E
    G -->|Ưu tiên bán hoặc theo dõi| H["Báo thực hiện và quản lý xác nhận"]
    G -->|Loại bỏ| I["Cách ly và kiểm tồn trước Scrap"]
    H --> J["Lịch sử và ngày kiểm tra lại nếu có"]
    I --> J
```

1. Xác định lô, lịch và phạm vi. Lô bình thường ghi lượt kiểm; lô bất thường tạo phiếu/snapshot theo vị trí và phiên.
2. Đếm toàn bộ vị trí, kể cả 0; chênh yêu cầu ghi chú. CHT quyết định trên đúng phiên, đổi phương án hoặc lượng đề xuất theo chốt lý do.
3. Phương án ưu tiên bán, theo dõi và loại bỏ đi qua báo thực hiện, xác nhận và cập nhật lô. Kiểm lại khi HSD đổi đối với phương án bán hoặc theo dõi. Trả đếm lại/hủy theo điều kiện, giữ lịch sử.
4. Cron gửi nhắc khi đến hạn cho người có quyền; ghi nhận mặt hàng đã xử lý và ngày hẹn lại. Ví dụ ngày địa phương 19/12, HSD 21/12 chưa tới giờ hết hạn thì cận hạn. Tồn A/B = 8/2, đếm 7/3 vẫn chênh theo vị trí.

**Đầu ra, ngoại lệ, source và test.** Lượt kiểm hoặc phiếu DC với snapshot, lịch sử và chứng từ khi phát sinh. Chặn hẹn sai ngày, bán hàng hết hạn, quyết định sai phiên và lượng vượt thực đếm. `GS25StockLot._compute_gs25_expiry_status`, `DateCheckInspection._gs25_take_snapshot`, `_gs25_check_count_submission`, `_gs25_decide`, `_gs25_validate_final_action`, `DateCheckSchedule.action_log_normal` và `DateCheckExecution.action_gs25_confirm_execution`. PASS bộ 24 ca DC cô lập và Chrome đọc. Thao tác ghi thực đếm, hủy, xác nhận trên MIS DEV là NOT TESTED trong lượt chốt. [models.py:151](../../custom_addons/gs25_date_check/models/models.py#L151) · [weekly_inspection.py:136](../../custom_addons/gs25_date_check/models/weekly_inspection.py#L136) · [inspection_schedule.py:94](../../custom_addons/gs25_date_check/models/inspection_schedule.py#L94)

## ALG-10 · Tồn khả dụng trước Scrap và chống trùng

**Mục đích và đầu vào.** Chỉ ghi Scrap cho lượng đã duyệt và báo thực hiện có nguồn hợp lệ. Đầu vào gồm phiếu, công ty, lô/SKU, lượng đã duyệt `due`, giữ/cách ly/giải phóng, quants và quyền Inventory.

**Công thức.** Luồng mới tính `B = quarantine_posted_qty − inventory_posted_qty − released_qty`. B phải khớp tồn cùng lô tại đích cách ly và bằng `due`. `free = max(0, round_DOWN_UoM(Σ(qty − reserved)))` ở nguồn đúng công ty/vị trí/lô/SKU, không owner/kiện. Ghi khi `free ≥ due`. Luồng tương thích cũ lập từng quant `take_i = round_DOWN_UoM(min(remaining, max(0, qty_i−reserved_i)))` và yêu cầu tổng kế hoạch khớp lượng cần.

```mermaid
flowchart TD
    A["Quản lý xác nhận loại bỏ"] --> B["Kiểm đã duyệt, báo đủ và chưa có Scrap"]
    B --> C{"Còn chênh hoặc cách ly chưa ghi?"}
    C -->|Có| Z["Chặn và đối soát"]
    C -->|Không| D["Khóa phiếu, lô và quant nguồn"]
    D --> E["Tính ledger của phiếu và free sau reservation"]
    E --> F{"Nguồn khớp và free đủ?"}
    F -->|Không| Z
    F -->|Có| G["Tạo và xác nhận Scrap Odoo"]
    G --> H["Liên kết Scrap và chốt kết quả DC"]
```

1. Kiểm quản lý và Inventory, phiếu đã duyệt và chưa xử lý, báo đủ lượng, không có Scrap sẵn, không còn giữ chưa ghi hay chênh chưa đối soát.
2. Khóa phiếu/lô/quant. Với phiếu mới, đối chiếu riêng nguồn đúng loại cách ly. Ledger và tồn không khớp thì yêu cầu đối soát.
3. Tạo và xác nhận `stock.scrap` trong ngữ cảnh nội bộ được bảo vệ. Chỉ cập nhật kết quả sau khi Scrap done. Legacy kiểm tồn thực, chia theo vị trí và loại reservation dưới khóa.
4. Ví dụ đã cách ly và duyệt loại bỏ 8, nhưng có 2 reserved thì free = 6, bị chặn. Khi đủ 8 và qua cổng, ghi Scrap 8. Lặp xác nhận bị chặn.

**Đầu ra, ngoại lệ, source và test.** Scrap done và lịch sử phiếu, hoặc lỗi chặn thiếu tồn, trùng hoặc sai nguồn. `DateCheckExecution._gs25_confirm_removal`, `_gs25_locked_quant_buckets`, `_gs25_free_quantity`, `_gs25_own_quarantine_balance`, `action_gs25_confirm_execution`, `DateCheckScrap.do_scrap`; legacy `_gs25_get_scrap_plan` và `_gs25_create_scraps`. PASS suite 24 DC cô lập, gồm cách ly hai vị trí, Scrap và kiểm lượng/giữ chỗ. Ghi Scrap trên MIS DEV là NOT TESTED. [inspection_execution.py:360](../../custom_addons/gs25_date_check/models/inspection_execution.py#L360) · [date_check_record.py:800](../../custom_addons/gs25_date_check/models/date_check_record.py#L800)
