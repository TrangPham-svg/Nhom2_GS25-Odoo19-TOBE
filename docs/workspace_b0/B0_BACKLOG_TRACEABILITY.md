# B0 · Ma trận truy xuất yêu cầu

## Nguồn và quy ước

- **S1** · [GS25 – UI/UX Design Recovery & Implementation][S1], mục 3. Đây là đặc tả gốc UI-01–08 của phiếu Receiving.
- **S2** · [Nghiệm thu tự động Replenishment nhóm 1A][S2], mục 4. Đây là nguồn gốc ba ca RP-UI về cấp mã. Bảng này còn có RP-UI-04–21, dùng tham chiếu khi hồi quy vòng đời nháp.
- **S3** · [Backlog tuần 10][S3], phần Guided Workflow. **S4** · [Thiết kế Guided Workflow 1.1][S4], mục 4, 6 và 9. Đối chiếu thực tế với [biên bản DEV Guided Workflow][S5].
- **W10** · [Quyết định nghiệp vụ][W10], [kết quả tuần 10][W11] và [nghiệm thu tổng hợp][W12]. Phân biệt ca UI-01/02 về đa công ty và báo cáo trong W11/W12 với UI-01/02 của S1. RP-IMP, RC-IMP, RC-A–H là các hệ mã đã ghi nhận, không đồng nghĩa với RP-UX hoặc RC-OPT.
- **PB** · [Báo cáo nghiệm thu Prototype B][PB], [HTML][HTML], [42 ảnh cùng hồ sơ][ZIP], [kết quả Chrome][Chrome] và [số thao tác A/B][Measures]. Số 01–15 ở cột màn hình là chỉ mục ảnh của PB, số 16 là thử 50–100 dòng. Phê duyệt CONDITIONAL GO trong yêu cầu B0 là mốc chấp thuận hướng thiết kế, không phải nghiệm thu tích hợp.
- Phạm vi tìm kiếm gồm repo hiện tại, tài liệu untracked, lịch sử diff và các ref nhánh/tag cục bộ và origin đã có, các tài liệu đính kèm dạng văn bản tìm được, thư mục thiết kế Receiving, bằng chứng Guided Workflow, hồ sơ tuần 10 và Prototype B. Không dùng nguồn từ xa chưa được cung cấp. Mã thiếu căn cứ được giữ riêng, không dùng tên tương tự hoặc test PASS để gán yêu cầu.

## UI-01–08 và RP-UI-01–03

Nội dung gốc dưới đây tóm lược từ đúng mục được đánh mã của S1 hoặc S2.

| Mã | Nội dung gốc | Màn hình PB | Backend / nền hiện có | Còn thiếu và tích hợp |
| --- | --- | --- | --- | --- |
| UI-01 · S1 | Đầu phiếu rõ mã NVT/IN, DX và DW/OUT. Phân biệt trạng thái kho với trạng thái nghiệp vụ, rút gọn phần tổng quan. | 06, 12 | Picking nguồn, quan hệ DX/dispatch, trạng thái kho và gs25_receiving_state. | PB chủ yếu hiện badge nghiệp vụ. B1/B4 hiển thị trạng thái chứng từ trong vùng nguồn khi cần; kiểm nhiều DW/OUT và nguồn thiếu quyền. |
| UI-02 · S1 | Tiến trình tiếp nhận, đếm, QC, nhập, bổ sung kệ phản ánh trạng thái và ngoại lệ; không tạo state để phục vụ giao diện. | 06–12, 15 | Guided Workflow, trạng thái thực trên stock.picking, mốc lưu kho và nhu cầu kệ hiện hành. | B4/B5 tách NVT/IN, STOR, ngoại lệ và kệ có điều kiện; xác minh 0, legacy, hủy và không có STOR. |
| UI-03 · S1 | Dòng kiểm đếm nằm ở vùng thao tác chính; sản phẩm, mã, lô, HSD, lượng DW và lượng đếm/chênh lệch dễ đọc; đánh dấu riêng, hỗ trợ 0 và đúng quyền. | 06, tab Kiểm đếm, 16 | Dòng/phiên đếm, quyền ghi, đánh dấu hiện có và xác nhận toàn phiếu. | B4 thêm sticky header, bàn phím, dirty guard và điều hướng theo phiên. Phân biệt 0 đã đếm với chưa đếm. |
| UI-04 · S1 | Tổng cần đếm, đã đếm, chưa đếm và dòng lệch lấy từ dữ liệu thực. | 06, 07, 16 | gs25_gw_count_ids và chỉ số từ phiên hiện hành. | B4 thống nhất cỡ tập toàn phiên và tập lọc; counts từ backend theo quyền, không tính trên một trang. |
| UI-05 · S1 | Tách kiểm đếm, QC, bàn giao, chứng từ liên quan, minh chứng và lịch sử. Giữ chức năng và quyền. | 06–12; lịch sử cuối phiếu | Tab 1.1, action nguồn, chatter và ir.attachment. | B1/B4/B5 giữ liên kết bàn giao, minh chứng và lịch sử đầy đủ; test nhiều phiên và phân quyền mở tệp. |
| UI-06 · S1 | Nút chính/phụ theo việc, vai trò và trạng thái. Bảo toàn xác nhận và kiểm tra backend. | 03–15 | Action hiện hành, kiểm quyền/trạng thái, transient wizard và locks. | B1 chuẩn hóa hành động, lý do chờ và đích mở; B2–B5 tái kiểm lúc ghi, không gọi action từ chuỗi do người dùng gửi. |
| UI-07 · S1 | Chatter cuối hoặc thu gọn. Giữ lịch sử, hoạt động, ghi chú và tệp. CSS không ảnh hưởng module khác. | 02–15, vùng thu gọn cuối | Chatter và chứng cứ chuẩn; đợt A giữ view chuẩn. | B1 thử mail components theo thủ tục chuẩn. Nếu không nhúng an toàn, dùng đường mở lịch sử chuẩn với đúng res_id và quyền. |
| UI-08 · S1 | Bố cục, khoảng cách, màu và nhãn nhất quán; không cắt tên/lô; kiểm 1366×768 và 1920×1080; tái sử dụng thành phần Odoo. | 01–16 | Asset/view cục bộ ở GS25 và các thành phần web chuẩn. | B1/B4 CSS theo vùng Workspace; B6 kiểm cả hai kích thước, bảng dài, bàn phím và zoom. |
| RP-UI-01 · S2 | Tạo phiếu nháp thành công, chưa có mã DX chính thức. | 01–02 | action_gs25_generate_proposal tạo nháp nội bộ, name=False; action_submit mới cấp sequence. | PB dùng DX-012 làm mã fixture, khác nghiệp vụ nháp thật. B2 sử dụng mã từ backend và test tạo/xóa nháp không tiêu thụ sequence. |
| RP-UI-02 · S2 | Form hiện “Phiếu chưa cấp mã #ID”. | 02 | _compute_display_name và _gs25_unnumbered_label. | B2 đọc display_name để làm heading và breadcrumb, test chuyển thành mã thật sau gửi; không suy mã từ id. |
| RP-UI-03 · S2 | Danh sách hiện nhãn tạm nhất quán với form. | 01–03, danh sách việc bên trái | _compute_display_name, _search_display_name, view danh sách DX dùng display_name. | B1/B2 dùng cùng nguồn cho hàng đợi, tìm kiếm và form. Test cùng id trên ba điểm mở. |

## Guided Workflow

| Mã | Nội dung gốc | Màn hình PB | Backend / nền hiện có | Còn thiếu và tích hợp |
| --- | --- | --- | --- | --- |
| GW-01 · S3 | Tiến trình DX/chuyến từ trạng thái thật. Phân biệt xong, đang làm, bước tiếp, dừng và ngoại lệ. Có người/vai trò phụ trách; kệ theo nhu cầu. | 03–07, 12–15 | _gs25_gw_render_overview, gs25_dispatch_progress, gs25_receiving_state, action nhu cầu kệ. | B1–B5 dùng chung phép chiếu; tách done, handed, legacy, eligibility; phân công chỉ hiện tên khi có dữ liệu. |
| GW-02 · S3 | Việc, người, điều kiện, lý do chờ, đích mở; giữ action/wizard và kiểm lại. | 03–15 | gs25_gw_next_step, nhiều action nghiệp vụ có checks và khóa. | B1 thống nhất lý do/chỉ số/nút của UI và B4 trả đúng lô; B6 thử lỗi và dữ liệu đổi lúc xác nhận. |
| GW-03 · S3 | Quan hệ DX, DW/OUT, NVT/IN, NVT/STOR, SL/KĐ, chuyến ghép, thiếu, hủy. NVT/INT chỉ nếu có quan hệ thật; tách thiếu nguồn khỏi lệch nhận. | 03, 05–06, 08–12, 15 | Move nguồn, picking, allocation/plan, backorder, nhận/lưu/cách ly. | B2/B3/B5 các quan hệ typed theo quyền; B6 kiểm không cộng trùng giao bù/thay thế, nguồn ghép và NVT/INT theo đúng loại. |
| GW-04 · S3 | Tái sử dụng action/domain theo DW, NV NVT, QL, quản trị. Phân biệt vai trò với đích danh; kiểm quyền xem khác thực hiện. | Danh sách trái, 03–04, 06, 13–15 | action_gs25_gw_worklist, ACL/rules, phạm vi công ty/kho/hiệu lực nhóm. | B1 xử lý chuyển công ty, kiêm quyền và URL trực tiếp. PB không xác nhận quyền trên dữ liệu Odoo. |
| GW-05 · S3 | Người mới trả lời được bảy câu về nghiệp vụ, bước, trách nhiệm, việc, đích, lý do chờ và bước sau; đo trước/sau thao tác, thời gian và trợ giúp. | 01–16 | Bằng chứng đợt A và số đo PB riêng. | B6 UAT cùng dữ liệu/vai trò, đo số lần bấm, mở ngăn/chuyển màn, gõ lại, thời gian và trợ giúp; dùng câu hỏi trong test plan. |
| GW-FINAL-01 · S4 | Header DX có chỉ số đếm; bảng lượng theo sản phẩm, tách toàn đơn/từng chuyến. Kiểm nhiều UoM, 0 và quyền. | 03, 06 | Tổng lượng đợt A theo UoM, picking/move và snapshot đếm/QC. | B2 phối hợp B3–B5 tạo dữ liệu đọc theo UoM và độ đầy đủ quan hệ. |
| GW-FINAL-02 · S4 | QC mở từ dòng, đủ tiêu chí/minh chứng; lưu dòng khác với chốt phiếu; trả focus. | 07 ngăn QC | action_gs25_gw_open_line, form QC, action_gs25_confirm_quality, tệp và khóa phiên. | B4 giữ session ngăn, lưu rồi chạy tới dòng chưa xử lý; test Escape, lỗi, minh chứng và focus. |
| GW-FINAL-03 · S4 | Hai mốc nhập và lưu; NVT/IN xong mở đúng NVT/STOR; kệ là việc riêng. | 11–12, 15 | action_gs25_open_intake, action_gs25_gw_open_storage, action_gs25_store_accepted và shelf preview. | B5 cổng phân bổ và kiểm lại; xác định có STOR thật rồi mới hiện nút; giữ kệ theo nhu cầu. |
| GW-FINAL-04 · S4 | Tóm tắt SL/KĐ, lượng, vai trò và phần có thể đi tiếp; kiểm giao nhau, giữ vật lý và nhập phần đạt. | 08–14 | Hồ sơ phiên nguồn, overlap, phương án, receipt_stock và wizard. | B5 kiểm đúng nhóm lượng, vòng đời và điều kiện nhập song song khi hồ sơ đang mở. |
| GW-FINAL-05 · S4 | Sáu tình huống Receiving dùng một bộ fixture; giữ lượng và mã trên các màn hình. | 06–12, 16 | Fixture và bằng chứng 1.1; 172 ca ORM ở đợt A. | B6 ghi fixture cố định theo 6 trạng thái, ảnh, fingerprint và vai trò; thêm ca lỗi và phần nhận từ backorder. |
| GW-FINAL-06 · S4 | Hàng đợi theo vai trò và điểm vào DX/DW/NVT. Kiểm tài khoản đăng nhập, công ty/kho, URL và dữ liệu tổng hợp. | Danh sách trái, 03–06, 13–14 | ACL/rules, worklist và các kiểm tra actor trong action. | B1/B6 thử kiêm nhiệm, vai trò bị thu hồi, direct route và quyền đính kèm. |
| GW-FINAL-07 · S4 | Giữ mockup HTML, đối chiếu ảnh và biên bản. Phân biệt triển khai kỹ thuật với duyệt giao diện. | 01–16 | Biên bản S5, kết quả kỹ thuật đã có; PB Conditional GO. | B6 lập bộ ảnh và log Odoo thật, ghi PENDING khi chưa nghiệm thu. B7 giữ cổng DEV riêng. |
| GW-REV-01 · S4 | Tách NVT/IN, NVT/STOR và nhánh ngoại lệ/kệ. ready, stock_pending, completed lấy từ chứng từ. Không áp dụng STOR chỉ khi có căn cứ. | 06, 11–12, 15 | gs25_receiving_state, liên kết storage và source validity. | B4/B5 chứng minh trạng thái 0, cách ly-only và hoàn tất không STOR; giữ đúng ràng buộc nhập. |
| GW-REV-02 · S4 | Cột ĐVT/lô/HSD/chênh lệch; 0 phải đánh dấu. Sửa lượng phải đánh dấu lại. Phiên chốt chỉ đọc, chỉ QL đủ quyền mở phiên mới. | 06, 07, 16 | receiving_line, is_counted, xác nhận/chốt, wizard đếm lại. | B4 chốt behavior Tab/Space và dirty, kiểm phiên đổi; không dùng prototype làm dữ liệu quyết định. |
| GW-REV-03 · S4 | Nhiều DX, kệ theo cửa hàng, ngoại lệ theo trách nhiệm. Action/domain theo người và không có việc giả. | Danh sách trái, 13–15 | Worklist role/company, trạng thái và quan hệ hồ sơ. | B1 dùng dữ liệu thật và kiểm các công việc không còn đủ điều kiện, kể cả lỗi truy cập chéo kho. |
| GW-REV-04 · S4 | Hiển thị đủ tiêu chí và minh chứng. Phân biệt nháp/chốt, giữ snapshot/khóa và trả về đúng dòng. | 07 | Form QC, checked_at, snapshot HSD và tệp, kiểm quyền. | B4 gắn đúng revision, không mất nhập nháp khi đóng, HSD tính từ cấu hình công ty. |
| GW-REV-05 · S4 | Nhận diện Odoo, tiếng Việt, phân tab hợp lý, giữ lịch sử/chatter và kiểm hai độ rộng. | 01–16 | UI, chatter, assets chuẩn. | B1/B6 kiểm nhãn, tiêu đề dài, text zoom và không ảnh hưởng Date Check/Dashboard. |


## Mã còn thiếu căn cứ

| Mã | Nội dung gốc | Màn hình PB | Backend | Xử lý |
| --- | --- | --- | --- | --- |
| RP-UX-01 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RP-UX-02 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RP-UX-03 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RP-UX-04 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RP-UX-05 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-01 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-02 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-03 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-04 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-05 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-06 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-07 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-08 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-09 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |
| RC-OPT-10 | Chỉ thấy nhắc theo dải mã; chưa tìm được mô tả gốc. | Chưa gán | Chưa gán | Chờ nguồn có phiên bản và bằng chứng phê duyệt. |

## Quyết định và cải tiến tuần 10 đối chiếu theo phạm vi B

B0 giữ tên mã và trạng thái bằng chứng của W10/W12. Cột cuối ghi công việc tích hợp giao diện hoặc hồi quy bảo toàn, không nâng trạng thái nghiệm thu DEV.

| Mã | Nội dung đã quyết định hoặc kiểm | Ánh xạ PB | Backend / nền | Xử lý tích hợp |
| --- | --- | --- | --- | --- |
| RP-01, FIX-01 | Tách POS lịch sử với cập nhật tồn; chống nhập trùng. Phân loại POS thật theo đợt riêng. | Ngoài PB | Pipeline POS CSV, dữ liệu lịch sử, test tải. | B6 hồi quy đại diện đọc số đầu vào và không tái nhập hoặc giảm tồn. |
| RP-02, FIX-03 | Tách tồn vật lý, đủ điều kiện, khả dụng, forecast, nguồn DW và thiếu; nguồn được giữ lúc đặt; tránh tự tính lại ở UI. | 01–03 | Candidate/forecast/eligible stock và Min–Max hiện có. | B2 dùng đúng snapshot, công ty và UoM; kiểm hết hạn, giữ chỗ và hàng chờ loại bỏ để bảo toàn. |
| RP-03, FIX-05 | DW nhận, soạn FEFO theo HSD, checklist thực tế, tái kiểm xuất, backorder và ghi bàn giao. | 04–05 | Stock picking/move/lot, action soạn lại và xác nhận; W12 có test cạnh tranh bàn giao. | B3 map đúng lần kiểm và chữ ký, B6 kiểm lượng thực giao, backorder và 1 giao dịch thành công khi bấm đồng thời. |
| RC-01, FIX-02 | Đối soát theo lượng DW thực giao; tách thiếu cung ứng/thiếu nhận, thừa và sai sản phẩm. Hiệu chỉnh chứng từ có bằng chứng; nhánh thất thoát còn BLOCKED ở W12. | 06, 08, 11, 14 | Phiên đếm, snapshot SL, RC01/RC01B và các gate ngoại lệ. | B4/B5 giữ nguyên giới hạn RC01B; không mở phương án ghi giảm thất thoát hoặc trình bày như đã được duyệt. |
| RC-02, FIX-11 | Kiểm đếm theo phiên, 0 xác nhận riêng, video/đính kèm và quyền đọc theo hồ sơ; không sao chép minh chứng. | 06–09 | Count line, phiên, tệp, rule và chốt gửi. | B4/B5 giữ revision; B6 kiểm HTTP của tệp, quyền trước/sau chuyển DW. W12 thiếu mẫu DEV tương ứng, giữ BLOCKED tại DEV. |
| RC-03 | QC sản phẩm/lô/HSD theo cấu hình công ty, danh mục/sản phẩm và ba nhóm lượng; không mặc định đạt; giữ nguyên lịch sử QC. | 07, 09–11 | Checked_at, lot matched, packaging, seal, condition, storage, snapshots, expiry policy và confirm QC. | B4 gợi ý nháp, lý do đúng nhóm lượng. Ba mức bao bì chờ quyết định; B6 kiểm sai lô, HSD đổi và hết hạn. |
| RC-04 | Ngoại lệ SL/KĐ, tách giữ vật lý và tồn cách ly, giữ phần chờ xác minh, kế hoạch xử lý theo quyền và chứng cứ. | 08–14 | Case revisions, overlap, resolution wizard, policy và stock allocations. | B5 dùng source rows, UoM, nghĩa vụ, fingerprints và existing checks. B6 thử phương án một phần, một nghĩa vụ cạnh tranh và ghi nhận phần đạt hợp lệ. |
| RC-05, FIX-04 | Nhu cầu kệ dựa trên tồn hiệu dụng, phần đã giữ chỗ/đang chuyển và FEFO. Chỉ hiện liên kết NVT/INT khi có căn cứ. | 15 | Nhu cầu kệ, shelf preview/confirm. W12 có fixture 200 định mức. | B5 đọc dữ liệu preview, không tự tính nhu cầu; B6 kiểm tách NVT/INT kệ khỏi NVT/INT cách ly. |
| INT-01, FIX-09/10/12 | Hồi quy liên thông forecast, kệ, lịch/thông báo và POS theo nguồn; kiểm tranh chấp với Date Check. | 03, 15 liên quan; Date Check ngoài PB | Luồng kệ/Inventory hiện hành và hồi quy Date Check/POS. | B6 kiểm bảo toàn các kết quả và tham chiếu chéo. B0–B7 không sửa phân hệ hoặc lịch. |
| UX-STD, UX-C06 | Giao diện nghiệp vụ tiếng Việt, bàn phím, wizard phù hợp, thao tác theo quyền; focus khi Escape còn PARTIAL theo W12. | 01–16 | View/wizard Odoo và widget QC/đếm đợt 1.1. | B1/B4/B6 test focus Tab, Enter, Space, Escape, phục hồi focus sau lỗi và sau lưu. |
| SEC-01/02/04, FIX-06/08 | NV và QL thao tác theo phiếu/kho; DW chỉ làm hoạt động được phép. Inventory native có ACL cấp model, cần rule và chốt giao dịch. Purchase/POS trên tài khoản thật còn PARTIAL. | Danh sách vai trò, 03–15 | ACL/rules, access_scope, kiểm actor, locks và hồ sơ hiệu lực. | B6 chạy phép thử dương/âm và lối Inventory chuẩn. Giữ các giới hạn tài khoản kiêm quyền, không thêm ACL. |
| SEC-03, FIX-07 | DW không thao tác Date Check của NVT, tài khoản có nhóm kế thừa vẫn phải bị chặn đúng điều kiện. | Ngoài PB | Quyền Date Check hiện tại và test fixture. | Giữ nguyên Date Check; chỉ smoke bằng chứng hồi quy và biên bản tuần 10. |
| SEC-05, UX-RPT-01–04 | Quyền báo cáo, cấu hình, Cron, bot/thông báo và lịch sử phải giữ nguyên. | Ngoài PB; Chatter chỉ trình bày | Dữ liệu báo cáo, job, ACL, tệp và chatter hiện hành. | B6 so fingerprint lịch, tệp và cấu hình. Không đưa logic báo cáo/Cron mới vào Workspace. |

Định nghĩa test và cách gán bằng chứng nằm ở [B0_TEST_PLAN.md](B0_TEST_PLAN.md). Phạm vi file và cổng tích hợp nằm ở [B0_INTEGRATION_PLAN.md](B0_INTEGRATION_PLAN.md).

[S1]: <C:/Users/PC/.codex/attachments/e3933121-2558-4d7d-9b02-3fa842d66134/Pasted text.txt>
[S2]: <C:/Users/PC/.codex/attachments/660f1444-2ca4-42e4-9b8f-30f3e3ced4b7/Pasted text.txt>
[S3]: C:/Users/PC/GS25-Odoo/Nhom2_GS25-Odoo19-TOBE/docs/week10_audit/06_IMPROVEMENT_BACKLOG.md
[S4]: C:/Users/PC/GS25-Odoo/Nhom2_GS25-Odoo19-TOBE/docs/report/gs25-guided-workflow/W10_GUIDED_WORKFLOW_DESIGN.md
[S5]: C:/Users/PC/GS25-Odoo/Nhom2_GS25-Odoo19-TOBE/docs/report/gs25-guided-workflow/DEV_GUIDED_WORKFLOW_ACCEPTANCE.md
[W10]: ../week10_audit/05_BUSINESS_DECISIONS.md
[W11]: ../week10_audit/11_TESTING_RESULTS.md
[W12]: ../week10_audit/12_W10_CONSOLIDATED_ACCEPTANCE.md
[PB]: C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/GS25_WORKSPACE_B_ACCEPTANCE.html
[HTML]: C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/GS25_WORKSPACE_PROTOTYPE_B.html
[ZIP]: C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/GS25_WORKSPACE_B_NGHIEM_THU.zip
[Chrome]: C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/TEST_RESULTS_B.json
[Measures]: C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/METRICS_A_B.json
