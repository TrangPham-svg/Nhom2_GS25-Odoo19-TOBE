# Kế hoạch kiểm thử tuần 10

Các kịch bản dưới đây là đề xuất. Chạy trên môi trường cách ly và fixture được phê duyệt, theo phạm vi từng đợt. Không chạy ca phá hủy trên DEV/DEMO. Không reset Sequence. Trước mỗi lần chạy, ghi commit, phiên bản module, database test, vai trò, dữ liệu đầu vào và trạng thái baseline.

| Mã đợt | Backend và dữ liệu | Phân quyền, đồng thời và giao diện |
| --- | --- | --- |
| W10-RP01 | A01–A09 lịch sử, B01–B05 hồi quy tồn và kệ, C01–C07 chống trùng và rollback, D01–D06 nâng cấp từ tuần 7, E01–E06 quyền và giao diện. Pivot kiểm tra nhóm cùng và khác đơn vị tính. | Dùng database mới `gs25_w10_rp01_week7`, fixture mô phỏng POS-007/008, hai kết nối PostgreSQL độc lập và Chrome qua HTTP cách ly. Đối chiếu kết quả tại [11_TESTING_RESULTS.md](11_TESTING_RESULTS.md). |
| W10-CORE01 | A/B tồn đủ điều kiện và tránh loại trừ trùng, C dự báo và nhận hàng từng giai đoạn, D nguồn DW, E kệ, F POS, G giao dịch cạnh tranh, H nâng cấp, I Chrome. | Fixture PostgreSQL cách ly từ W10-RP01. Kiểm định Min–Max 32 nhu cầu / 25 khả dụng / 7 thiếu. Kiểm lượng 30 xuất / 25 đếm / 22 QC đạt / 22 vào tồn, hai kết nối giành tồn và quyền giao diện theo vai trò. |
| W10-RC01 | Fixture DW ghi xuất 13, NVT đếm 11, 2 ở trung chuyển. Đếm lại đúng hoặc còn lệch, trả từng phần, lô chưa rõ nguồn và giao bù độc lập. Kiểm dự báo và quyền backend. | Kiểm cả hành vi chặn khi chưa có chính sách hạch toán xuất thừa/mất hàng. Hai giao dịch độc lập, nâng cấp từ CORE01 và Chrome theo DW/NV/QL. Không dùng SL-00001 thật. |
| W10-RC01B | RC01B-01: hiệu chỉnh xuất ghi thừa từ trung chuyển về DW, so chứng từ, lượng, lô, HSD, UoM và tồn. RC01B-02: khảo sát ghi giảm cho thất thoát đã xác minh. | Kiểm quyền, minh chứng, giữ chỗ, xử lý từng phần, giao dịch lặp và cạnh tranh. RC01B-02 ghi sổ nghiệp vụ **BLOCKED** tới khi chốt vị trí tổn thất và thẩm quyền. |
| W10-RP02 | DW tiếp nhận, soạn theo FEFO, xác nhận checklist và bàn giao. Kiểm thay đổi HSD, ngưỡng, lượng giữ chỗ và chặn sửa chứng từ hoàn tất. | Fixture 30/25/23 tách thiếu cung ứng 5 và sai lệch chuyến 2. Hồi quy ba module, kiểm tranh chấp xác nhận, nâng cấp cách ly và Chrome theo DW/NVT. |
| W10-RC02 | Kiểm đếm theo barcode/lô, lưu nháp và chặn gửi SL thiếu video; QC một lô 7 đạt, 2 không đạt, 1 chờ xác minh. | Kiểm truy cập tệp qua ORM và HTTP, xác nhận đồng thời SL/QC, giữ lịch sử, tồn cách ly và hồi quy trên bản cách ly. |
| W10-RP02 | RP02-01: FEFO/HSD, giữ chỗ, kho, tuyến, kiện/lô. RP02-02: tách lượng đặt/bàn giao/nhận, mô phỏng chuyến thiếu nguồn. | Tiếp nhận, checklist, người và thời điểm bàn giao. Chặn vai trò ngoài phạm vi ở UI và backend. |
| W10-RC02 | RC02-01: chưa đếm khác đếm 0, phiên bản, tìm/lọc và quét như bàn phím. RC02-02: video bắt buộc khi gửi SL, dùng lại tệp, giới hạn/thiếu video. RC02-03: tổng ba nhóm QC khớp lượng nhận, nhiều lô, không tính trùng SL–KĐ. | Khả năng mở tệp trực tiếp, role/hồ sơ, tệp quá giới hạn, giữ hồ sơ lịch sử và kiểm khóa lúc xác nhận. |
| W10-DC | DC-01 lịch/nhắc/cảnh báo; DC-02 snapshot, lệch lượng/vị trí và giữ mã; DC-03 phương án cuối, lý do và thông báo; DC-04 cách ly/Scrap/giải phóng; DC-05 ba báo cáo và dữ liệu nguồn dùng chung. | Nhân viên/quản lý NVT, DW bị chặn DC. OdooBot đúng quyền, đúng mốc, đúng link và không trùng. Kiểm lô hết hạn, hết tồn, cách ly, giữ chỗ và tranh chấp nguồn giữa RC/DC. |
| W10-SEC | SEC-01–05 đối chiếu từng quyết định; thao tác Inventory chuẩn và custom, kiểm phạm vi kho và quyền kế thừa, chạy tình huống được phép lẫn từ chối. | Ma trận NV/QL/DW/Admin, menu/action, ACL/rule, RPC/wizard, import/export, chứng cứ, chatter, audit và Cron. Bảo toàn DC-023 và các chứng từ đã có. |
| W10-UX | UX-01: hồi quy action, dữ liệu và trạng thái; dùng filter, chọn nhiều và link chứng từ. | Chrome theo vai trò, kiểm thông báo lỗi, nhãn Việt hóa, bố cục desktop và màn hình nhỏ. |
| W10-REPORT | RPT-01 quy chuẩn ngày/UoM/KPI; RPT-02 Dashboard RP và báo cáo chi tiết; RPT-03 Dashboard RC và 8 báo cáo; RPT-04 Dashboard DC và ba tên báo cáo cũ. | Lọc, drill-down, xuất, quyền theo SEC-05; nhãn trạng thái, OWL và biểu đồ Odoo 19. Đối chiếu nguồn theo kỳ và snapshot, giữ XML ID. |
| W10-TEST và W10-DEPLOY | INT-01: POS → Min–Max → DX → DW/OUT → NVT/IN → NVT/STOR/cách ly → kệ → DC. Hồi quy CORE01 sau cách ly DC; nâng cấp, đối chiếu và diễn tập rollback. | Cùng source/image và vai trò, kiểm DEV/DEMO theo phê duyệt riêng. Smoke DEV theo phạm vi được giao; không tạo chứng từ mới chỉ để lấy bằng chứng. |

### W10-TEST · Tải POS lịch sử

- Dùng CSV tổng hợp ở các cỡ **1.000, 5.000, 10.000, 20.000 và 50.000 dòng** trên database cách ly. Giữ riêng mẫu hợp lệ và mẫu có dòng trùng trong từng cỡ để đối chiếu.
- Đo thời gian nạp, kiểm tra, xác nhận, chạy lại để kiểm chống trùng và mở báo cáo. Ghi nhận tài nguyên Odoo/PostgreSQL, số lượng bản ghi xác nhận và số dòng bị chặn.
- Đối chiếu tồn kho, reservation và chứng từ trước/sau xác nhận POS lịch sử. Ca tải thuộc W10-TEST.

Trong hồi quy CORE01 sau W10-DC, kiểm hàng gần hạn còn hợp lệ, hết hạn, bị giữ, thiếu HSD, hàng cách ly, cam kết loại bỏ và lượng đồng thời thuộc nhiều điều kiện. Đối chiếu incoming/outgoing/reservation/DX, UoM, nguồn DW, Min/Target và forecast chuẩn. Kiểm lại lúc đặt hoặc chuyển kệ và tranh chấp POS/kệ/DC trên cùng lượng.

Ghi từng ca với ID, dữ liệu, actor, kỳ vọng, thực tế, trạng thái `PASS`, `FAIL`, `BLOCKED` hoặc `NOT_RUN` và bằng chứng. Khi chạy lại, liên kết về lần cũ và báo cáo kết quả cuối của ca, không cộng các lần chạy trùng. Chỉ đưa bằng chứng đã kiểm tra không chứa thông tin xác thực vào hồ sơ.
## Bổ sung kiểm thử W10-DC

- Thực hiện lần lượt lịch và kiểm đếm, cách ly và thực hiện, rồi hồi quy liên module. Dùng bản sao cách ly của checkpoint RC02 và tắt Cron ngoài bài kiểm thử.
- Đối chiếu snapshot 8 ở lưu trữ và 2 trên kệ với thực đếm 5/5. Thu thập phiên bản, mã phiếu và chứng từ đính kèm trước/sau khi đếm lại.
- Đối chiếu tồn bán, cách ly, reservation, Scrap và số lượng của báo cáo theo từng vị trí. Lập phiên riêng cho nhân viên, quản lý và DW. Chạy các ca cạnh tranh bằng kết nối PostgreSQL độc lập.
