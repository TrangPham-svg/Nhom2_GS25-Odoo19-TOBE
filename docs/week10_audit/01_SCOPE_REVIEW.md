# Rà soát phạm vi và nguồn

## Phạm vi

- Theo dõi ba quy trình TO-BE trên GS25 Replenishment, GS25 Receiving, GS25 Date Check và phần Odoo Inventory liên quan trực tiếp.
- Trọng tâm đã có hướng tuần 10 là POS CSV, nhu cầu theo tồn đủ điều kiện, cấp hàng DW, nhận hàng, QC, ngoại lệ và bổ sung kệ.
- Đã chốt 23 nhóm thiết kế trong W10-CONSOLIDATE, gồm DC-01–05, UX-STD, UX-RPT-01–04 và SEC-01–05. Ma trận là mục tiêu triển khai, hiện trạng quyền theo AUDIT-04.
- Giữ phạm vi cung ứng nội bộ. Kế toán, Nhân sự, Chấm công, POS thanh toán, mua hàng ngoài và tích hợp API vận tải nằm ngoài phạm vi. Không đưa POG hay tối ưu sức chứa kệ vào đợt này.
- FUTURE-01 **DEFERRED**: website, ứng dụng ngoài, custom controller/API, tích hợp POS ngoài và tích hợp vận chuyển ngoài. Samsung SDS chỉ xuất hiện ở nghiệp vụ bàn giao.

## Nguồn sử dụng

| Nguồn | Trạng thái | Cách sử dụng |
| --- | --- | --- |
| Baseline Git và manifest | Đã xác minh trong W10-INIT | Đối chiếu nhánh, commit, working tree và ba phiên bản. |
| AUDIT-01 | PENDING_SOURCE | Bối cảnh W10-INIT xác nhận audit đã hoàn thành. Chưa tìm thấy bản báo cáo gốc trong lịch sử hiện có hoặc tài liệu repository. Cần bản kết quả AUDIT-01, phạm vi và dẫn chứng mà nhóm muốn lưu. |
| AUDIT-02 | Đã truy xuất từ cuộc hội thoại | Dùng phân loại 67 yêu cầu, khoảng cách TO-BE, backlog và giới hạn kiểm thử. |
| AUDIT-03 | Đã truy xuất từ cuộc hội thoại | Dùng mốc dữ liệu DEV đọc ngày 12/12/2026 và đối chiếu SOH. Không coi là kiểm tra DEV mới của W10-INIT. |
| AUDIT-04 | Đã truy xuất bản đầy đủ từ cuộc hội thoại | Dùng ma trận quyền, tích hợp, tính toàn vẹn và phạm vi xác minh tĩnh. |
| AUDIT-05 / W10-CONSOLIDATE | APPROVED DESIGN | Quyết định do chủ dự án cung cấp trong yêu cầu CONSOLIDATE. Đối chiếu trạng thái sau RP01, CORE01 và RC01. |
| TO-BE gốc và danh mục IMP/NEW đầy đủ | PENDING_SOURCE | Có tổng hợp 67 mục từ AUDIT-02, các mục nhận diện được và yêu cầu theo đợt. Thiếu bảng gốc để truy vết từng ID hoặc sơ đồ TO-BE chưa được cung cấp. |
| Tài liệu mã nguồn | Sẵn trong repository | [Tài liệu Inventory](../inventory/README.md), [Replenishment](../../custom_addons/gs25_replenishment/README.md), [Date Check](../../custom_addons/gs25_date_check/README.md). |

Kết quả thống kê và kiểm thử lịch sử được dẫn theo audit gốc. Những phần chưa có nguồn giữ nguyên trạng thái chờ, không suy ra PASS hoặc kết luận vận hành từ việc có source.
