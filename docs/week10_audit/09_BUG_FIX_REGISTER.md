# Sổ vấn đề và sửa lỗi

AUDIT-02/03/04 mở các mục dưới đây. Mức ưu tiên được giữ nguyên. **TESTED ISOLATED** xác nhận đúng phạm vi ghi trong bảng; bằng chứng không thay thế nghiệm thu DEV. Ca mã mới trong cột nghiệm thu nằm ở [kế hoạch kiểm thử](08_TESTING_PLAN.md), kết quả đã chạy ở [sổ bằng chứng](11_TESTING_RESULTS.md).

| Mã | Ưu tiên | Quyết định, module | Tiến độ | Gói và phụ thuộc | Nghiệm thu, ca hoặc bằng chứng | Rủi ro hoặc blocker |
| --- | --- | --- | --- | --- | --- | --- |
| FIX-01 | P0 | RP-01 · RP/POS; A03-04, A04-07 | IMPLEMENTED, TESTED ISOLATED | W10-RP01; W10-DEPLOY cho dữ liệu cũ | A01–E06, lịch sử không giảm tồn, hai loại chống trùng, khóa sau xác nhận | POS-007/008 chưa phân loại trên DEV. |
| FIX-02 | P0 | RC-01/04 · RC, RP; RP18, A03-06 | **PARTIAL** | W10-RC01/RC01B; Inventory chuẩn | RC01 fixture 13/11/2, đếm lại, tiến độ riêng; RC01B hiệu chỉnh xuất ghi thừa qua chứng từ gốc | Thất thoát đã xác minh **BLOCKED** do thiếu vị trí tổn thất và thẩm quyền ghi giảm tồn trung chuyển; đề xuất **DEFERRED** khỏi triển khai tuần 10. Hồ sơ DEV nằm ngoài phạm vi. |
| FIX-03 | P0 | RP-02 · RP/Inventory; A03-09, A04-D3 | IMPLEMENTED, TESTED ISOLATED | W10-CORE01; W10-DC/TEST hồi quy | CORE01 A–D; Min–Max riêng, loại trừ một lần, dự báo chuẩn giữ nguyên | Kiểm lại khi DC cách ly theo vị trí. |
| FIX-04 | P0 | RC-05, RP-02 · RC/Inventory; A03-09, A04-D3 | IMPLEMENTED, TESTED ISOLATED | W10-CORE01; W10-DC/TEST hồi quy | CORE01 E/I; tồn kệ đủ điều kiện, giữ chỗ, điều chuyển đến/đi và FEFO | Loại hàng cách ly DC khỏi nguồn sau liên thông. |
| FIX-05 | P0 | RP-03 · RP/RC/DW | **TESTED ISOLATED** | CORE01 kiểm lúc đặt; RP02 kiểm trước xuất và bàn giao | ORM, backorder 30/25/23, race, Chrome DW/NVT và upgrade | Chờ nghiệm thu. Tuyến nhập ghép nhiều nguồn không thể định danh riêng được chặn để đối chiếu. |
| FIX-06 | P0 | SEC-04 · Inventory, RP/RC/DC; A03-12, AUDIT-04 C | APPROVED DESIGN, PENDING | W10-SEC; RP-03/DC-02/04 | SEC-04; Inventory chuẩn và custom, đọc chéo hợp lệ, chặn ghi sai kho | Rule theo công ty trong khi hai kho cùng công ty; cần kiểm vai trò kế thừa. |
| FIX-07 | P1 | SEC-03 · DC, tài khoản DW; A03-12, AUDIT-04 C | APPROVED DESIGN, PENDING | W10-SEC; bảo toàn DC-023 | SEC-03; DW bị từ chối nghiệp vụ DC, hồ sơ cũ giữ nguyên | Tại audit Trịnh Điệp còn nhóm DC User; CONSOLIDATE không đổi quyền. |
| FIX-08 | P1 | SEC-01/04/05 · Purchase/POS/Product; A03-12, AUDIT-04 C | APPROVED DESIGN, PENDING | W10-SEC; đánh giá nhiệm vụ và quyền kế thừa | SEC-01/04/05; rà POS của Kim Liên và quyền sản phẩm của Kiều Linh; thử quyền còn cần | Chưa xác nhận từng quyền dư thừa; rà Purchase và hữu dụng của quyền hiện hành. |
| FIX-09 | P1 | DC-01/03, SEC-05 · DC/OdooBot | APPROVED DESIGN, PENDING | W10-DC; phương án cuối và người nhận | DC-01/03; nhân viên nhận ở mốc duyệt, đúng link/quyền và không trùng, DW không nhận | Baseline có thông báo đã xử lý và Cron; chưa xác minh mốc duyệt. |
| FIX-10 | P1 | DC-02/04, SEC-04 · DC/Inventory | APPROVED DESIGN, PENDING | W10-DC; snapshot, quyền điều chỉnh rồi hồi quy CORE01 | DC-02/04; phát hiện lệch lượng/vị trí, giữ mã và phiên bản, điều chỉnh hợp lệ | Cần xác minh chứng từ Inventory chuẩn cho điều chỉnh, không dùng Scrap bù lệch. |
| FIX-11 | P1 | RC-02, SEC-05 · RC/attachment/chatter | PARTIAL có kiểm soát hiện hành; PENDING xác minh đầy đủ | W10-RC02 và W10-SEC | RC02-02, SEC-05; quyền file theo vai trò, hồ sơ và truy cập trực tiếp | AUDIT-04 thiếu tệp DEV đại diện; cần fixture, trường hợp video/dung lượng và dùng lại tệp. |
| FIX-12 | P1 | RP-02, RC-05 · RP/RC/POS | IMPLEMENTED, TESTED ISOLATED | W10-CORE01; W10-DC/TEST hồi quy | CORE01 A/F/G; FEFO cả có/không có kệ, hết hạn, thiếu HSD, cách ly và lượng chờ loại bỏ | Quy tắc mới của DC phải đi qua logic chung. |

Trạng thái FIX-02 chỉ chuyển sau khi xử lý và kiểm đủ cả hai nhánh. FIX-05 đã kiểm thử cách ly theo phạm vi DW – NVT và chờ nghiệm thu.
