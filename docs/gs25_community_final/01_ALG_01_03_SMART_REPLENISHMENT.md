# ALG-01–03 · GS25 Smart Replenishment

Đặc tả theo source `ad1c57d`. Lượng dùng đơn vị tồn kho của SKU và độ làm tròn ĐVT của nó. Số liệu trong ví dụ là minh họa tính tay.

## ALG-01 · Lập đề xuất và đặt hàng toàn tuyến

**Mục đích và đầu vào.** Lập DX từ công ty, kho cửa hàng và kho tổng đã cấu hình, quy tắc GS25 đang hoạt động có trigger thủ công, SKU, tồn, move, POS tổng hợp, dữ liệu giữ hàng Date Check và kết quả Receiving.

**Quy tắc.** Loại SKU đã thuộc DX nháp, chờ, đã duyệt hoặc đã đặt mà chưa có picking. Khi DX đã đặt có picking, lượng phù hợp đi vào dự báo theo ranh giới kho. Mỗi SKU chỉ có một dòng trong một DX. Fixed dùng ALG-02, Adaptive dùng ALG-03 nếu đủ cấu hình và độ phủ. Chỉ định mức Fixed có lượng dương được chọn. Adaptive có thể giữ dòng lượng 0 nếu nhu cầu thô dương hoặc có cảnh báo. Snapshot giữ `physical, eligible, available, incoming, outgoing, forecast`, Min/Max, POS, nguồn DW, `max(0, round_UoM(Qraw − nguồn DW))` và JSON `replenishment_basis`.

```mermaid
flowchart TD
    A["Lập tay hoặc cron GS25"] --> B["Xác minh kho và khóa theo công ty"]
    B --> C["Lọc định mức và loại SKU có DX dở"]
    C --> D["Tính tồn, dự báo và nguồn DW"]
    D --> E["Chọn Fixed, Adaptive hoặc fallback"]
    E --> F{"Có dòng cần đề xuất?"}
    F -->|Không| G["Kết thúc lượt tính"]
    F -->|Có| H["Tạo DX nháp và snapshot"]
    H --> I["Người lập gửi quản lý"]
    I --> J{"Quyết định quản lý"}
    J -->|Trả bổ sung| H
    J -->|Từ chối hoặc hủy hợp lệ| K["Kết thúc phiếu"]
    J -->|Duyệt| L["Kiểm lại nhu cầu, nguồn và cấu hình theo khóa"]
    L --> M{"Điều kiện hiện tại hợp lệ?"}
    M -->|Không| N["Chặn và yêu cầu rà soát"]
    M -->|Có| O["Chạy tuyến Odoo và giữ lô FEFO"]
    O --> P["DX Đã đặt hàng và có chứng từ liên kết"]
```

1. Khóa giao dịch theo công ty trước khi lấy ứng viên. Trả rỗng nếu không có.
2. Gửi duyệt cấp mã nếu chưa có. Quản lý có thể điều chỉnh lượng theo quyền và ghi lý do, duyệt, trả bổ sung hoặc từ chối. Hủy theo điều kiện và wizard riêng.
3. Lúc đặt hàng, kiểm quyền, DX đã duyệt và chưa có chứng từ. Khóa DX, công ty, tồn liên quan và định mức. Chỉ dùng dòng đã duyệt dương.
4. Chặn nếu định mức không còn đúng, nguồn thiếu, phương pháp đổi, lượng Adaptive vượt mức hiện tại hoặc sai bội, hoặc nhu cầu hiện tại bằng 0. Nếu hợp lệ, gọi `stock.rule.run` với liên kết DX/dòng DX, giữ đúng nguồn rồi ghi `ordered`.

**Đầu ra, ngoại lệ và ví dụ.** DX nháp, hoặc bộ chứng từ cung ứng sau khi đặt thành công. Ví dụ Min 10, Max 20, F = 8, nguồn lúc lập 15 cho đề xuất Fixed 12. Nếu nguồn giảm còn 10 trước lúc đặt 12, chặn hoàn tất giao dịch.

**Source và test.** Class `GS25ReplenishmentProposal` trên model `gs25.replenishment.proposal`, `_gs25_get_pending_product_ids`, `_gs25_get_replenishment_candidates`, `_gs25_generate_proposal`, `action_submit`, `action_approve` và `action_create_supply_order`. PASS ở bộ 70 ca cô lập cho luồng đầu cuối, tính lại và chống trùng. MIS DEV PASS đọc DX-008, DX-010, drawer và chứng từ. [replenishment_proposal.py:498](../../custom_addons/gs25_replenishment/models/replenishment_proposal.py#L498) · [Nghiệm thu](04_NGHIEM_THU_VA_FREEZE.md)

## ALG-02 · Min–Max Fixed

**Mục đích và đầu vào.** Tính lượng cần bổ sung từ `F`, `Min`, `Max`, cờ GS25, trạng thái định mức và rounding ĐVT.

**Công thức.** Nếu định mức tắt, ngoài GS25 hoặc `compare_UoM(F, Min) ≥ 0`, trả 0. Khi F dưới Min, `Q = max(0, round_UoM(Max − F))`. `F = E + I − O` theo ALG-05. Phép tính Fixed dùng làm tròn ĐVT. Bội đặt, khả dụng DW và ADS lịch sử có vai trò riêng ở dữ liệu dòng, kiểm lượng, kiểm nguồn hoặc giải thích.

```mermaid
flowchart TD
    A["Định mức và F"] --> B{"Hoạt động và thuộc GS25?"}
    B -->|Không| Z["Trả 0"]
    B -->|Có| C{"F dưới Min theo ĐVT?"}
    C -->|Không| Z
    C -->|Có| D["Làm tròn Max trừ F theo ĐVT"]
    D --> E["Chặn lượng âm và trả Q Fixed"]
```

1. Nếu caller chưa truyền F, lấy dự báo đủ điều kiện ở kho của định mức.
2. So sánh F và Min bằng rounding ĐVT, rồi làm tròn phần thiếu tới Max.
3. Ghi dòng nếu Q dương. Kiểm lại nhu cầu/nguồn khi đặt.

**Đầu ra, ngoại lệ và ví dụ.** Q bằng 0 hoặc dương. F âm có thể làm Q lớn hơn Max theo phép trừ, vẫn chịu chốt ở ALG-01 và ALG-06. Với ĐVT nguyên, Min 10, Max 20, F = 10 cho 0, F = 9 cho 11. Nếu nguồn chỉ có 8, DX có thể ghi đề xuất 11 và thiếu nguồn 3.

**Source và test.** Class `GS25StockWarehouseOrderpoint` trên model `stock.warehouse.orderpoint`, `_gs25_get_suggested_qty`. PASS `test_07_min_level`, `test_08_suggested_qty_formula`, `test_adaptive_01_07_09_16_19_formula_and_fixed`. MIS DEV hiện có 200/200 định mức Fixed. [stock_orderpoint.py:127](../../custom_addons/gs25_replenishment/models/stock_orderpoint.py#L127) · [Nghiệm thu](04_NGHIEM_THU_VA_FREEZE.md)

## ALG-03 · Min–Max Adaptive

**Mục đích và đầu vào.** Đặt hàng theo sức bán và kỳ bảo vệ, có rào Min/Max, tồn an toàn, bội đặt và nguồn. Đầu vào gồm Min `m`, Max `M`, lead time `L` ngày từ công ty, chu kỳ `C` ngày, tồn an toàn `SS` đã khai báo, bội `p`, nguồn DW `A`, dự báo ETA `F_H` và số ngày POS đầy đủ `n`. Cửa sổ gồm 28 ngày địa phương đã kết thúc theo `Asia/Ho_Chi_Minh`. Ngày đầy đủ có thể bán 0. Chỉ tính dòng đã xử lý và hoàn tất, đúng công ty/kho, đợt POS mục đích `stock` đã hoàn tất, loại chứng từ lịch sử, giới hạn ngày có chứng cứ đầy đủ.

| Đại lượng | Công thức theo source |
|---|---|
| Độ phủ và ADS | `n/28` và `ADS = max(0, tổng bán hợp lệ/n)` nếu `n > 0` |
| Kỳ bảo vệ và ngưỡng | `H = L + C`, `s = min(M, max(m, ADS×L + SS))` |
| Mục tiêu | `S = min(M, max(s, ADS×H + SS))` |
| Lượng thô | `Qraw = S − F_H` nếu `compare_UoM(F_H, s) < 0`, ngược lại 0 |
| Bội đặt và cap | `Qpack = round_UoM(ceil(Qraw/p)×p)` và `Qcap = round_UoM(floor(min(A, max(0, M−F_H))/p)×p)` |
| Kết quả | `Q = min(Qpack, Qcap)`, thiếu `max(0, Qraw−Q)`, tăng do bội `max(0, Q−Qraw)` |

```mermaid
flowchart TD
    A["Định mức cấu hình Adaptive"] --> B["Tính số ngày đủ, ADS và F Fixed"]
    B --> C{"Cấu hình và độ phủ đủ?"}
    C -->|Không| D["Trả Fixed và ghi lý do"]
    C -->|Có| E["Tính H và F theo ETA"]
    E --> F["Tính ngưỡng s và mục tiêu S"]
    F --> G{"F dưới s?"}
    G -->|Không| H["Qraw bằng 0"]
    G -->|Có| I["Qraw bằng S trừ F"]
    H --> J["Tính Q theo bội, Max và nguồn DW"]
    I --> J
    J --> K["Lưu căn cứ và cảnh báo"]
```

1. Kiểm rule active/GS25, `L ≥ 0`, `C > 0`, `SS ≥ 0` đã khai báo, bội dương và đúng bội rounding ĐVT. Sai điều kiện trả Fixed với `configuration`.
2. Code có `MIN_COMPLETE_DAYS = 23`. Dưới ngưỡng trả Fixed với `coverage`. **Hàm xác nhận ngày đầy đủ ở checkpoint này trả tập rỗng.** CSV chỉ xác thực từng dòng. Fixture cô lập giả lập nguồn ngày đầy đủ để kiểm công thức.
3. Khi đủ, tính F theo kỳ H. Nguy cơ tồn âm trước ETA và vượt Max khi chuyến muộn về được đánh dấu, cùng các cảnh báo thiếu nguồn, Max, bội và ETA.
4. Lưu phương pháp cấu hình và thực dùng, thời điểm, độ phủ, các đại lượng và cảnh báo. Khi đặt, chặn nếu đổi phương pháp, lượng đã duyệt vượt Q Adaptive hiện tại hoặc sai bội.

**Đầu ra, ngoại lệ và ví dụ.** Một quyết định và snapshot mỗi định mức. Ví dụ đủ 28 ngày, tổng bán 112, m = 10, M = 40, L = 2, C = 3, SS = 5, p = 6, F = 8, A = 20. ADS = 4, H = 5, s = 13, S = 25, Qraw = 17, Qpack = 18, Qcap = 18, Q = 18. Với A = 11, Qcap = 6, Q = 6 và thiếu 11.

**Source và test.** `GS25AdaptiveOrderpoint._gs25_adaptive_calculation`, `GS25AdaptiveProposal._gs25_replenishment_decisions` và `_gs25_check_replenishment_decision`. `GS25PosSaleImport._gs25_complete_pos_dates`, `_gs25_adaptive_sales`. PASS các nhóm Adaptive ở bộ 70 ca cô lập. Nguồn ngày POS đầy đủ còn BLOCKED, 23/28 PENDING_APPROVAL và cả 200 định mức MIS DEV dùng Fixed. [adaptive_replenishment.py:10](../../custom_addons/gs25_replenishment/models/adaptive_replenishment.py#L10) · [pos_sale_import.py:903](../../custom_addons/gs25_replenishment/models/pos_sale_import.py#L903) · [Nghiệm thu](04_NGHIEM_THU_VA_FREEZE.md)
