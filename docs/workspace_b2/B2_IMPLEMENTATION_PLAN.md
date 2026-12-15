# B2 – Kế hoạch Replenishment Workspace

Ngày 16/12/2026. Đề xuất chờ duyệt. Mốc kỹ thuật `ui_workspace_b1` tại `32049f073dd89ac4049454ff6c3feaa65bf72565`. Màn 01–03 của Prototype B là baseline trải nghiệm. Chiều phụ thuộc tiếp tục Replenishment → thành phần chung, Receiving → phép chiếu dữ liệu nhận hàng theo phụ thuộc add-on hiện hành. Một menu và client action hiện có là điểm vào chung.

## Chức năng và đường thao tác

| Việc | Trải nghiệm dự kiến | Backend và giới hạn |
| --- | --- | --- |
| NV kiểm tồn và lập đề xuất | Từ hàng đợi mở DX nháp ngay trong Workspace sau khi chạy kiểm tồn. Nếu engine không có ứng viên, giữ danh sách và hiển thị kết quả Odoo. | `action_gs25_generate_proposal` và notification gốc. Đọc `res_id` của đúng action/model, kiểm lại quyền; không tự tạo dòng. |
| NV xem, tìm và sửa trong quyền | Tìm tên/mã nội bộ/barcode, lọc, chọn nhiều và bỏ dòng trên nháp đủ điều kiện. Hiện tồn vật lý/đủ điều kiện/dự báo, Min–Max, bội đặt và lý do đề xuất khi có nguồn. Cập nhật số liệu, gửi/gửi lại hoặc xóa nháp đủ quyền ngay trong Workspace. | Giữ `action_refresh_lines`, `action_submit`, `action_delete_draft`, cơ chế xóa dòng và display_name/sequence hiện hành. Dùng cùng điều kiện `can_remove_lines` và widget hiện hành (loại phiếu từng gửi/trả). Một tập chọn có danh sách chính xác; trước xóa cho xem phần nằm ngoài bộ lọc hiện tại. |
| QL duyệt và đặt | Ngăn phải điều chỉnh lượng duyệt/lý do, duyệt, trả bổ sung, từ chối, xác nhận đặt và hủy khi hợp lệ. Sau action giữ cùng DX, tải trạng thái và lịch sử. | Dùng write lượng duyệt/lý do hợp lệ khi chờ duyệt và các action chuẩn `action_approve`, `action_open_return_wizard`, `action_open_reject_wizard`, `action_create_supply_order`, `action_cancel`. Giữ wizard gốc cho lý do và xác nhận bắt buộc; nếu nhúng lệch ngữ cảnh hay audit, mở modal Odoo đúng record và quay lại cùng ngăn. |
| Xem tổng quan và đối chiếu | Header có đối tượng và mốc. Tab Sản phẩm tách lượng đề xuất/duyệt/đặt/xuất/thực đếm/nhập đạt/ngoại lệ/còn chờ xuất. Tab Chuyến hàng giữ lọc và mở chi tiết chuyến bên phải. | Dùng quan hệ DX–DW/OUT–NVT/IN–NVT/STOR và SL/KĐ đã có; NVT/INT chỉ khi có liên kết thật. HSD/mã lô lấy từ nguồn tại cấp dòng lô. Structured read theo DTO hạn chế theo quyền. Máy chủ xử lý UoM, revision và đối chiếu nguồn. |
| Theo dõi cung ứng | Thấy riêng phiếu đã đặt, đang soạn, xuất hoàn tất, bàn giao có mốc, NVT chưa nhận, đang QC, nhập/lưu và ngoại lệ. Nhấn cảnh báo mở đúng dữ liệu trong ngăn phải. | `gs25_dispatch_progress`, `gs25_dispatch_handed_at`, `scheduled_date`, `gs25_dispatch_ready`, `gs25_receiving_state` và các quan hệ xác minh. DW/OUT done thiếu mốc là legacy. Ngày dự kiến theo từng chứng từ. B2 cho DW xem chi tiết trong phạm vi quyền; tác nghiệp DW thuộc B3. |

Chưa mở sửa lượng đề nghị cho NV hoặc thêm/sửa/xóa mẫu trên phiếu trả bổ sung ngoài quyền hiện hành. D01–D05 B0 tiếp tục là cổng riêng. B2 giữ Min–Max, engine đề xuất, FEFO/HSD, tồn đủ điều kiện, lịch sử, ACL/rules, schema và trạng thái nghiệp vụ. B3 soạn/bàn giao. B4 đếm/QC. B5 ngoại lệ/cách ly/nhập/lưu/kệ. B6 hồi quy toàn tuyến. DEV/Enterprise EDU ngoài phạm vi.

## Bố cục dự kiến

| Vùng | Nội dung |
| --- | --- |
| Đầu phiếu | Mã/nhãn nháp, cửa hàng, nguồn cung ứng, người lập, mốc gửi/duyệt/đặt có thật. Badge vòng đời DX, badge cung ứng riêng và việc tiếp theo có lý do chờ. |
| Vùng chính | Tổng quan, Sản phẩm, Chuyến hàng, Chứng từ. Header bảng cố định và phân trang hai đầu. Tên dài xuống dòng; mã nội bộ và barcode hiện rõ dưới tên, hỗ trợ sao chép. Cột lô/HSD ở cấp chi tiết có phân bổ; ghi “Chưa có phân bổ” khi thích hợp. Lịch sử thu gọn qua thành phần Odoo nếu giữ đúng quyền và ngữ cảnh. |
| Ngăn phải | Xem đối chiếu sản phẩm/chuyến, chỉnh lượng duyệt, lý do và các action hợp lệ. Có Lưu/Đóng, lỗi tại chỗ, focus quay về nút mở. 1920×1080 ưu tiên đặt cạnh bảng. 1366×768 dùng drawer phủ có kiểm soát để bảng giữ chiều rộng; không cuộn ngang toàn Workspace. |
| Quy ước dữ liệu | Đọc được 0 thì hiện 0, chưa có dữ liệu thì hiện “Chưa có dữ liệu”. Dữ liệu một phần phải nêu phạm vi đọc được. Không tính số tổng trên một trang hay cộng chồng chuyến gốc, backorder, giao bù hoặc thay thế. Lượng chờ xuất tách thiếu nguồn khi đặt, SL tiếp nhận, không đạt và chờ xác minh. Không gom nhiều ĐVT nếu thiếu quy đổi hợp lệ. |

Một nút chính đúng vai trò/bước. Các xác nhận bắt buộc, lý do, ACL và khóa giữ qua backend. Mọi bước chỉ để xem nguồn, lưu nháp hoặc đổi tab tránh hộp thoại xác nhận lặp. Nếu lưu lỗi, giữ dữ liệu người dùng và vị trí. Khi kết quả ghi không rõ do timeout, đọc lại trạng thái trước khi cho thử lại để tránh đặt hai lần. Cổng ghi dùng danh sách action cố định, gọi dưới actor thực, kiểm lại bản ghi/ACL/rules và trường khi thực hiện. Frontend không giữ bản sao thẩm quyền hoặc quyết định nghiệp vụ.

## Tệp dự kiến

| Tệp hoặc thư mục | Thay đổi dự kiến |
| --- | --- |
| `custom_addons/gs25_replenishment/static/src/workspace/workspace.{js,xml,scss}` | Mở rộng điểm render DX, drawer, dirty/focus, trạng thái và bố cục chung. |
| `custom_addons/gs25_replenishment/static/src/workspace/replenishment.{js,xml,scss}` (mới nếu tách DX) | Màn và action DX, bảng sản phẩm, bảng chuyến và ngăn tác nghiệp. |
| `custom_addons/gs25_replenishment/__manifest__.py` | Khai báo asset mới và bump phiên bản khi thực hiện. |
| `custom_addons/gs25_replenishment/models/replenishment_proposal.py` (chỉ nếu cần) | Phép đọc nhỏ cho DX hoặc lớp gọi action giới hạn. Giữ nguyên action nghiệp vụ, khóa, quyền, engine. Ưu tiên gọi trực tiếp backend hiện có nếu đủ. |
| `custom_addons/gs25_receiving/models/workspace.py` và `guided_workflow.py` (nếu cần tách phép chiếu) | Mở rộng đọc DX theo chuyến, xác định mốc/quyền và phân trang. Giữ kết quả view cũ, tách phép chiếu đọc được kiểm thử. Không tạo dependency ngược. |
| `custom_addons/gs25_receiving/__manifest__.py` (nếu cần) | Ghi phiên bản của adapter khi có thay đổi. |
| `custom_addons/gs25_replenishment/tests/`, `custom_addons/gs25_receiving/tests/` | Bổ sung ca tập trung cho quyền, action đúng một lần, đối chiếu chuyến và kiểm thử UI khi cần. |

Các view DX, widget `proposal_lines`, wizard lifecycle/reject và action hiện hành là đối chiếu kỹ thuật. Chưa dự kiến sửa ACL, record rules, module Date Check/Dashboard hay thêm schema. Nếu discover cần thay đổi quyền, data hoặc schema thì tách quyết định và xin duyệt.

## Kiểm thử và tiêu chí nghiệm thu

| Ca | Bằng chứng bắt buộc |
| --- | --- |
| T04 · vòng đời NV | So form cũ/Workspace trên fixture cùng trạng thái. Lập nháp theo engine, không có ứng viên, xóa nháp hợp lệ không tiêu thụ mã, gửi rỗng bị chặn, gửi hợp lệ lên mã chính thức, nhãn thống nhất ở hàng đợi, đầu phiếu, tìm kiếm và URL. |
| T05 · danh sách và quyền dòng | Tách một DX 50 dòng và một DX 100 dòng. Tìm theo barcode cuối, chọn qua trang, xóa đúng tập chọn, giữ lựa chọn khi lọc, cập nhật tổng. Thử xóa hàng loạt trên phiếu từng trả, NV ghi suggested_qty, ID dòng thuộc phiếu khác, trái công ty/kho và gọi thẳng RPC. |
| T06 · quản lý và cung ứng | QL điều chỉnh đúng lượng/ĐVT, lưu lý do theo luật, duyệt/trả/từ chối/hủy/đặt. NV chỉ gửi lại đúng quyền. Kiểm một DX ≥3 chuyến với giao một phần, backorder, chuyến hủy, giao bù/thay thế, nguồn ghép, thiếu mốc và nhiều UoM. Đối chiếu số với move/count/QC đã chốt và từng chứng từ. |
| T15 · timeout/cạnh tranh | Hai phiên gửi hoặc xác nhận đặt; hai phiên cập nhật lượng hay quyền thay đổi khi drawer mở. Kiểm một vòng tạo chứng từ hợp lệ, không nhân đôi phiếu, stock moves hoặc giữ chỗ. So revision, sequence, mail/chatter và log với action gốc. |
| T01/T02/T03 · quyền và điều hướng | NV chủ phiếu, NV khác, QL đúng/sai phạm vi, DW, người ngoài nhóm và tài khoản kiêm nhóm trên ít nhất hai công ty/kho cách ly. Kiểm menu và URL trực tiếp, RPC read/write, mở chứng từ liên quan và tổng hợp khi nguồn bị giới hạn. Giữ deep link, Back, reload, dirty, focus và thông báo từ chối. |
| T17 · trải nghiệm và hiệu năng | Hai viewport, bộ fixture như nhau, cache nguội/ấm được ghi rõ. Đo p50/p95 cho mở DX, chuyển trang, tìm SKU/barcode, mở ngăn chuyến. Ghi RPC, payload, SQL/query theo trang, timestamp và lỗi JS. Điều hướng không tải toàn bộ 100 dòng hoặc gọi RPC theo từng dòng. Đo baseline trước, chốt ngưỡng cùng chủ nghiệp vụ trước khi tuyên bố đạt tốc độ. |
| T18 · đo thao tác và hồi quy | Tối thiểu ba lượt/tuyến chính, cùng dữ liệu và vai trò so với form cũ/B1. Đếm click, drawer/modal, chuyển màn hình toàn phần, nhập lại, thời gian và trợ giúp. Smoke bốn add-on; đối chiếu tồn, pickings, ACL, Cron, lịch sử và quyền đọc. Các thao tác B2 chính không buộc mở form độc lập. |

Chấp nhận B2 khi các ca trong phạm vi trên có kết quả thật và bằng chứng commit/DB/fixture, các ca từ chối và đối chiếu chứng từ đều đạt, xác nhận bắt buộc còn nguyên, bảng 100 dòng DX và điều hướng ngăn không hồi quy. Ca chưa chạy ghi CHƯA CHẠY hoặc BLOCKED. Chụp lại ảnh sau khi xác minh cổng “Đang tải” theo [rà soát backlog](B2_BACKLOG_REVIEW.md). Thử 100 dòng lô Receiving có báo cáo riêng ở B4/B6.

## Cách ly và rollback

Sau khi duyệt, tạo checkpoint từ B1 trên nhánh/worktree tích hợp riêng và clone database cùng filestore cho thử ghi. Giữ clone B1 làm baseline chỉ đọc. Cấu hình loopback, mạng nội bộ, tắt cron/mail ngoài, dùng fixture và ba nhóm người dùng có quyền thật trên clone. Lưu fingerprint trước mỗi nhóm ghi và kiểm truy vết sau. Môi trường DEV và Enterprise EDU ngoài phạm vi.

Rollback ưu tiên chuyển về menu Odoo cũ, dừng lượt test và hoàn nguyên commit/assets B2 về mốc B1. Nếu đã nâng metadata hoặc fixture sinh chứng từ, phục hồi snapshot DB và filestore trước B2 trên clone riêng, kiểm registry, tài khoản, menu, checksum, sequence/stock và smoke. Không đảo stock move thủ công. Rollback B1 còn truy theo [tài liệu B1](../workspace_b1/B1_ROLLBACK.md).

Cổng hiện tại là duyệt tài liệu và phân phạm vi. Mọi sửa source, nâng module và thử ghi thuộc lượt triển khai được phê duyệt sau.
