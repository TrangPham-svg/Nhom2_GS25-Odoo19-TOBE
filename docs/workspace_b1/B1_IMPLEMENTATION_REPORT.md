# B1 – Nền tảng GS25 Workspace

## Bản tích hợp

- Nhánh cục bộ `ui_workspace_b1`. Tài liệu B0 đã commit riêng tại `2d44d07b6f2d2d600cda02e4cb552d229d5ba32a`. Commit chứa báo cáo này là commit B1.
- Checkpoint kỹ thuật đợt A `75af1ac6447b33d99b99f76ed9ad3bdc73b716b0`, tag `gs25-workspace-b0-baseline-20261215`. Git đã xác minh bundle cùng tên trong `%TEMP%`. SHA-256 `56BDD70F2F4CF75F26F68C0768CCDE7EFB7494A531495A8584DD4C3E107EE5F0`.
- Worktree chính vẫn ở `feature/week10-improvements`, HEAD `f840a2da818be7936c7aab1a629590f498ba272a`. Đối chiếu lại Git cho thấy 3 tệp đã sửa và 24 tệp chưa theo dõi.
- Odoo 19 Community trên `gs25-b1-web`, PostgreSQL 18.6 trên `gs25-b1-pg`, mạng Docker nội bộ `gs25-b1-net`, add-on mount chỉ đọc. Database `gs25_workspace_b1` tại [Workspace cách ly](http://127.0.0.1:18229/odoo/gs25-workspace). Database tải bảng `gs25_workspace_b1_paging` tại [Workspace phân trang](http://127.0.0.1:18230/odoo/gs25-workspace). Relay chỉ nghe loopback.
- Bản phục hồi nạp registry Odoo, trả HTTP 200, xác minh owner/grant PostgreSQL và đối chiếu SHA của 1.765 tệp filestore. Tác vụ định kỳ bị vô hiệu hóa.
- B1 không khai báo thêm bảng/cột nghiệp vụ. Định nghĩa cột vật lý đối chiếu trước/sau khớp. Upgrade tạo metadata menu, client action và asset. Chi tiết và ảnh ở [kết quả kiểm thử](B1_TEST_RESULTS.md).

| Add-on | Trước B1 | B1 |
| --- | --- | --- |
| gs25_replenishment | 19.0.17.0.3 | 19.0.17.0.4 |
| gs25_receiving | 19.0.24.0.4 | 19.0.24.0.5 |
| gs25_date_check | 19.0.14.0.3 | 19.0.14.0.3 |
| gs25_dashboard | 19.0.1.0.3 | 19.0.1.0.3 |

## Thành phần

Workspace có menu Odoo, client action chung và sidebar thu gọn theo nhóm công việc. Màn hình dùng toàn bộ vùng nội dung với mã phiếu, trạng thái, tiến trình và phần Việc tiếp theo. Breadcrumb và liên kết chứng từ dùng ID có thật trong phạm vi quyền. DW/OUT hoàn tất mà thiếu mốc bàn giao dùng trạng thái chứng từ cũ từ backend. B1 không ghi nhận hàng tới cửa hàng từ trạng thái xuất kho.

Receiving có Tổng quan, Kiểm đếm, Chất lượng, Ngoại lệ và Nhập kho. DX và DW có tab theo chứng từ. Bảng phân trang máy chủ 25 dòng, điều khiển trên/dưới, tiêu đề cố định, tìm kiếm, bộ lọc và nội dung dài tự xuống dòng. Drawer dùng Dialog Odoo có Escape và trả focus về nút mở. Có thông báo tải, lỗi, rỗng và từ chối. Có thể mở action nghiệp vụ hiện hành từ Workspace.

OWL và asset dùng chung nằm ở Replenishment. Receiving chứa adapter đọc dữ liệu, action và menu theo chiều phụ thuộc đã có. Việc tiếp theo dựa trên trạng thái nguồn và ưu tiên mở action hiện hành. Date Check và Dashboard dùng điểm vào cũ.

## Còn chờ

- B2 tích hợp thao tác DX và thực hiện các quyết định về quyền sửa lượng đề nghị hoặc phiếu trả bổ sung khi được phê duyệt.
- B3 tích hợp soạn hàng, checklist và bàn giao DW.
- B4 tích hợp nhập kiểm đếm, QC, chuyển lô và sử dụng cơ chế cảnh báo chưa lưu. B1 đã có hook điều hướng và beforeunload.
- B5 tích hợp thao tác ngoại lệ, cách ly, nhập kho, lưu kho và lên kệ. Chatter và lịch sử hiện xem trong form nghiệp vụ gốc. B1 giới hạn xem trước tối đa 20 chứng từ trên từng truy vấn quan hệ.
- B1 chọn một vai trò hiệu lực từ group hiện có. Tài khoản có nhiều vai trò và nhiều công ty cần kiểm thử thêm trước khi cung cấp chuyển ngữ cảnh.
- RP-UX-01 đến RP-UX-05 và RC-OPT-01 đến RC-OPT-10 tiếp tục pending vì thiếu căn cứ. Ba mức lỗi bao bì, quyền sửa lượng đề nghị, quyền sửa phiếu trả bổ sung và thay đổi chính sách/schema vẫn theo [quyết định chờ B0](../workspace_b0/B0_PENDING_DECISIONS.md).
