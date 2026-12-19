# Nghiệm thu và đóng băng GS25 Community · 19/12/2026

## Baseline chính thức

| Thành phần | Giá trị đã xác minh |
|---|---|
| Nhánh và commit | `feature/week10-improvements` · `ad1c57dac271f8eb3fca168547bc2774e4fca7f3` |
| Git tại thời điểm freeze | Worktree triển khai sạch tại `ad1c57d`. |
| Database và runtime | `gs25_mis_dev`, `odoo19-gs25-dev`, HTTP 200. |
| Module | Replenishment `19.0.17.0.11`, Receiving `19.0.24.0.11`, Date Check `19.0.14.0.5`, Dashboard `19.0.1.0.5`. Bốn module ở trạng thái installed. |
| Định mức GS25 | 200/200 Fixed theo truy vấn chỉ đọc. |
| Tài liệu trong phiên này | Tài liệu nằm trong `docs/gs25_community_final`. Mã nguồn nghiệp vụ ở checkpoint đã nghiệm thu. Commit bàn giao chỉ thêm hồ sơ kỹ thuật. |

Ngừng phát triển nghiệp vụ và UI/UX Community tại mốc trên. Báo cáo triển khai ghi 43/43 chỉ dấu khớp ngay sau nâng cấp. Sau khi mở lại, 41 chỉ dấu còn lại khớp và cron Odoo dọn hai bản ghi wizard Date Check tạm. ACL, rules và source các module phụ thuộc được kiểm tra sau nâng cấp Replenishment. [Chỉ số và ca nghiệm thu](#kết-quả-kiểm-thử-theo-phạm-vi)

## Kết quả kiểm thử theo phạm vi

Các mẫu số là của từng suite và giai đoạn. Một ca tái xuất hiện trong suite rộng hơn chỉ được dẫn lại theo mục đích của đợt kiểm, không tạo tổng số ca độc lập. Chrome, regression, UAT và checksum là các loại bằng chứng khác nhau.

| Mốc và môi trường | Kết quả | Phạm vi diễn giải |
|---|---|---|
| `ad1c57d` · MIS DEV | **18 PASS, 5 NOT TESTED**, 0 FAIL/BLOCKED trong lượt smoke | Chrome hai viewport. DX-008 và cơ chế dự phòng, DX-010 bảng/drawer/đường dẫn, bốn vai trò, Receiving, Date Check và 11 tab Dashboard. Tác vụ kiểm thử chỉ đọc. [Năm mục chưa thử trên MIS DEV](#năm-mục-chrome-not-tested-trên-mis-dev) |
| `ad1c57d` · DB hồi quy cô lập | **70 PASS** | Suite Replenishment và WorkspaceOperations liên quan trên ứng viên cuối. Có Fixed, Adaptive, fallback, ETA/giới hạn nguồn, kiểm lại và chốt QC. [Suite Replenishment](../../custom_addons/gs25_replenishment/tests/test_replenishment_flow.py) · [Suite Workspace](../../custom_addons/gs25_receiving/tests/test_workspace_operations.py) |
| `ad1c57d` · QA Replenishment cô lập | **35 PASS** | Chrome P0–P2 tổng hợp theo ca, đủ 7 trạng thái, 9 thiết kế, bảng 50/100 SKU, hai chuyến có thật, quyền/đường vào, nút dự phòng, tác vụ thử và hình ảnh. [Đối chiếu phạm vi chốt](#tổng-hợp-trạng-thái-mở-và-truy-xuất-backlog) |
| `67cb231` · Dashboard Stitch | **11/11 nhóm Chrome PASS trên từng môi trường** | Cô lập và MIS DEV ở mốc Dashboard. Kiểm drill-down, tooltip, List/Pivot/Graph, domain, kỳ rỗng, quyền; 35 lượt đối chiếu KPI theo action nằm trong bằng chứng này. Tại freeze, 11 tab kiểm lại ở lượt 18 PASS. [Kết quả theo phạm vi](04_NGHIEM_THU_VA_FREEZE.md#kết-quả-kiểm-thử-theo-phạm-vi) |
| `9ddbbff` · Date Check Final | **24/24 regression cô lập, Chrome 7/7 trên từng môi trường** | Snapshot theo vị trí, xác nhận, cách ly, Scrap, quyền; Chrome trên cô lập và MIS DEV ở mốc UI Date Check. Ca ghi thật MIS DEV có giới hạn riêng. [Phạm vi freeze](04_NGHIEM_THU_VA_FREEZE.md#kết-quả-kiểm-thử-theo-phạm-vi) |
| `67f4aa8` · tích hợp Adaptive | **214 PASS** cô lập | Suite Adaptive và liên thông ở mốc trước freeze. MIS DEV cutover có 16/16 smoke và 43/43 chỉ dấu, lưu làm chứng cứ lịch sử. [Kết quả Adaptive](../GS25_MINMAX_ADAPTIVE_TEST_RESULTS_20261218.md) |
| `5c501b6` · hotfix QA | **206 regression PASS, 7/7 ca hotfix PASS tại mốc này** | QC chưa đủ và thực đếm theo vị trí. Kết quả riêng của gói bảy ca ở checkpoint cuối là NOT TESTED nếu đòi chạy lại đúng toàn bộ gói. Không suy PASS từ kế thừa source. |
| `c9fbcc5` · UAT đóng băng trước đây | **19 PASS, 17 PARTIAL, 1 BLOCKED, 1 NOT TESTED** trong 38 ca | Phiên UAT lịch sử. Danh mục trạng thái gốc và chứng từ giữ theo báo cáo đợt đó. |

### Năm mục Chrome NOT TESTED trên MIS DEV

| Mục | Lý do |
|---|---|
| Trả bổ sung | Không có phiếu phù hợp. |
| Đã duyệt | Không có phiếu phù hợp. |
| Từ chối | Không có phiếu phù hợp. |
| Đã hủy | Không có phiếu phù hợp. |
| DX-018 | Không có mã này trong MIS DEV. |

Query read-only ghi 3 nháp, 1 chờ duyệt và 9 đã đặt. Bốn trạng thái còn lại đã có ảnh cô lập trên baseline cuối. Tuỳ ca, DX-018 ở các preview cũ có dữ liệu khác.

## Tổng hợp trạng thái mở và truy xuất backlog

**PASS** chỉ dùng khi ca được thực hiện. **PARTIAL** giữ phần tiêu chí còn thiếu. **BLOCKED** có điều kiện đang ngăn nghiệm thu. **NOT TESTED** chưa chạy trong môi trường/phạm vi đã nêu. **PENDING_SOURCE** chưa có nguồn mô tả gốc. **PENDING_APPROVAL** đang chờ phê duyệt cụ thể.

| Hạng mục | Trạng thái freeze và phần còn mở |
|---|---|
| RP-UI-01–03, P0 và Stitch bảy trạng thái | PASS ở các ca cô lập đã nghiệm thu, MIS DEV chỉ duyệt smoke ba trạng thái có dữ liệu. Nút chuẩn dự phòng và hành vi Đã đặt hàng giữ nguyên theo checkpoint. |
| RP-UX-01, 02, 03, 04, 05 | PENDING_SOURCE cho từng mã. |
| RC-OPT-01, 02, 03, 04, 05, 06, 07, 08, 09, 10 | PENDING_SOURCE cho từng mã. |
| UI-01 và UI-03 của đặc tả Receiving | PASS cho tiêu chí đã có minh chứng. UI-02, UI-04–08 giữ PARTIAL. |
| GW-01–04, GW-FINAL-01–06, GW-REV-01, 03, 04 | PARTIAL theo ma trận gốc, gồm mốc STOR, hàng đợi, nhiều phiên/QC/minh chứng, quyền tệp, liên kết theo phạm vi, giao nhau và ca ngoại lệ đầy đủ. |
| GW-05 | NOT TESTED về đo người dùng mới trên UI tích hợp. |
| GW-FINAL-07, GW-REV-02 và 05 | PASS trong phạm vi chốt Guided Workflow đã có ảnh và test. |
| DW-UI-07 và backlog NVT | DW-UI-07 PARTIAL. Biên bản Receiving Final xác nhận NVT-UI-01 và NVT-UX-COUNT-01 đã triển khai, Chrome kiểm 100 SKU, số 0, sửa và xác nhận lại, 1,25 kg, tìm kiếm và phân trang. NVT-UI-02–07 giữ mở. NVT-UI-08 đã xác minh ĐVT fixture, còn chờ đối soát nguồn demo. |
| Receiving #42 | BLOCKED. Hồ sơ cần xác minh lượng nằm đồng thời ở thừa và không đạt QC, lượng cách ly ghi sổ 0 tại mốc chứng cứ. |
| Date Check DC-01–04 | PARTIAL theo phạm vi nghiệm thu nghiệp vụ. UI P0 được duyệt và triển khai sau bản review; giữ lịch và kết quả bình thường ở giao diện hiện hành theo phạm vi. MIS DEV ghi thực đếm, xác nhận, hủy, Scrap và luồng ghi đầu cuối còn NOT TESTED. DC-05 đã có bằng chứng báo cáo/liên thông. |
| SEC-01–05 | PARTIAL ở ca kiêm nhiệm, phạm vi tệp, nhiều công ty và nguồn Purchase/POS. Quyền đã chạy trên các phiên CHT/NVT/DW/Admin có bằng chứng PASS. |
| Bảy quyết định Adaptive | 1, 3–7 đã có chứng cứ kỹ thuật PASS trong các ca tương ứng. Quyết định 2 PARTIAL vì chưa có nguồn POS đúng nghĩa ngày đã đối soát đầy đủ. Nguồn ngày đầy đủ hiện BLOCKED, 23/28 PENDING_APPROVAL, fallback Fixed và cảnh báo giữ nguyên. |
| Các quyết định B0/tuần 10 còn mở | Giữ PENDING_APPROVAL và trạng thái gốc theo từng mã, gồm các điểm về hai mức bao bì, trường hợp thiếu ngày loại bỏ, DX trả bổ sung, RC01B và thất thoát vận chuyển trong tài liệu quyết định tương ứng. |

[B0 Traceability](../workspace_b0/B0_BACKLOG_TRACEABILITY.md) · [B0 quyết định còn chờ](../workspace_b0/B0_PENDING_DECISIONS.md) · [Backlog tuần 10](../week10_audit/06_IMPROVEMENT_BACKLOG.md) · [Replenishment](../GS25_REPLENISHMENT_UI_BACKLOG_20261218.md) · [Chốt điều kiện DW](../GS25_DW_OUT_CONDITIONAL_ACCEPTANCE_20261218.md) · [NVT](../GS25_NVT_REVIEW_BACKLOG_20261218.md) · [Receiving cuối](../GS25_RECEIVING_FINAL_UI_BACKLOG_20261218.md)

## Quy ước phát hành đã duyệt

**Tag** `gs25-community-v1.0.0` là annotated tag ở commit bàn giao chứa hồ sơ kỹ thuật và source nghiệp vụ `ad1c57d`. Tag Community độc lập với phiên bản manifest bốn module.

1. Xác minh remote đích, branch protection, quyền push và tình trạng commit trên remote. Số `ahead 30` chỉ là so với ref remote-tracking local.
2. Kiểm lại range outgoing sau khi cập nhật ref, quyền riêng tư và loại đường dẫn backup, dump, filestore, cấu hình nhạy cảm khỏi bất kỳ nội dung dự định công bố. Chuẩn hóa đường dẫn bằng chứng và source nếu chuyển gói docs sang repository hoặc nơi nộp.
3. Khi được duyệt, xác minh tag đúng SHA và push tường minh branch/tag đã duyệt. Nếu remote có commit khác hoặc tên tag trùng, dừng để xác nhận phạm vi. Commit sau `ad1c57d` chỉ chứa tài liệu. Tag đặt trên commit bàn giao.
4. Xác minh SHA branch và tag trên remote. Tạo release hoặc triển khai môi trường khác là quyết định riêng. Bản bàn giao chuyển sang CONDITIONAL GO theo các phạm vi và ca chưa nghiệm thu đã ghi.
