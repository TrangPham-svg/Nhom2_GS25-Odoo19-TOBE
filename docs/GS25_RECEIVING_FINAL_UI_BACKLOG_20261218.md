# GS25 Receiving · Chỉnh sửa UI/UX cuối

Chốt tạm giao diện Receiving ngày 18/12/2026. Checkpoint này kế thừa `76a1a05` và đưa RC-FINAL-UI-02 vào bản tích hợp.

| Mã | Màn hình | Nội dung | Trạng thái |
| --- | --- | --- | --- |
| RC-FINAL-UI-01 | SL/KĐ và drawer kiểm đếm | Drawer nổi trên form và Chatter, nội dung có vùng cuộn riêng | Đã kiểm tra trên `76a1a05` |
| RC-FINAL-UI-02 | NVT/IN/00019 → Tổng quan → Mốc tiếp nhận và nguồn | Thời gian căn phải ở dòng chính. Tên người tiếp nhận ở dòng phụ nhỏ hơn, tự xuống dòng khi dài. Dùng cùng cách tách dòng ở mốc DW/OUT và lịch sử SL/KĐ, giữ căn lề theo bố cục hiện có. | Chrome PASS 1366×768 và 1920×1080 |

RC-FINAL-UI-02 đã đối chiếu thời gian và tên với RPC trên NVT/IN/00019. Thử tên dài bằng DOM tạm để kiểm tra xuống dòng và tràn khung, giữ nguyên dữ liệu Odoo. Đã mở mốc bàn giao DW/OUT và lịch sử KĐ ở cả hai độ phân giải.


## Các mục giữ lại sau khi chốt giao diện

| Hạng mục | Trạng thái tại checkpoint |
| --- | --- |
| DW-UI-07 và các cải thiện DW/OUT | DW-UI-07 **PARTIAL**. Giữ các mục nhãn KPI, cảnh báo trễ, backorder, căn cứ thiếu nguồn, bản in và ĐVT demo trong [biên bản DW/OUT](GS25_DW_OUT_CONDITIONAL_ACCEPTANCE_20261218.md). |
| NVT-UI-01 và NVT-UX-COUNT-01 | Đã triển khai nhãn Dòng kiểm đếm và nhập trực tiếp từng dòng. Chrome đã kiểm 100 SKU, 0 đã xác nhận, sửa rồi xác nhận lại, 1,25 kg, tìm kiếm, chuyển trang, tải lại và chốt. |
| NVT-UI-02 đến NVT-UI-07 | Giữ mở theo [backlog NVT/IN](GS25_NVT_REVIEW_BACKLOG_20261218.md). Bảng kiểm đếm trực tiếp có hướng dẫn và tiến độ riêng. Chưa nghiệm thu đóng toàn bộ các mục về hướng dẫn bước tiếp theo, điều hướng, trạng thái đếm/QC, đối chiếu theo ĐVT và mốc NVT/STOR. |
| NVT-UI-08 | Đã xác minh 11 SKU dùng kg trong fixture 100 SKU. ĐVT giữ nguyên, chờ đối soát nguồn dữ liệu demo. |
| Giao nhau giữa hàng thừa và hàng không đạt | **BLOCKED** tại NVT/IN #42. Giữ kết quả giữ vật lý và điều chuyển cách ly hiện có, chờ xác minh phần giao nhau. |
| In biên bản kiểm đếm từ mẫu Stitch | Chờ xác minh action in đã được duyệt. |
| Replenishment UI | Các mục còn lại giữ theo [backlog Replenishment](GS25_REPLENISHMENT_UI_BACKLOG_20261218.md). Các mục thiếu nguồn giữ trạng thái trong [ma trận B0](workspace_b0/B0_BACKLOG_TRACEABILITY.md). |

Tạm dừng chỉnh giao diện. Giữ Date Check và các hotfix hiện hành. Bước tiếp theo là audit Min–Max, chờ Trang duyệt trước mọi thay đổi công thức.
