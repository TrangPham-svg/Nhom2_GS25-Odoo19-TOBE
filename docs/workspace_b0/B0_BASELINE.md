# B0 · Baseline và checkpoint

Ngày ghi nhận **15/12/2026, giờ Việt Nam**. Prototype B được chấp thuận về hướng thiết kế với trạng thái **CONDITIONAL GO**. B0 chỉ kiểm tra hiện trạng, khóa mốc đối chiếu và chuẩn bị tài liệu. B1 đến B7 cần phê duyệt tiếp theo.

## Git và worktree

| Worktree | Nhánh, HEAD | Kết quả kiểm tra |
| --- | --- | --- |
| Repository đang dùng tại C:/Users/PC/GS25-Odoo/Nhom2_GS25-Odoo19-TOBE | feature/week10-improvements · f840a2da818be7936c7aab1a629590f498ba272a | 3 tệp đã sửa, 24 tệp chưa theo dõi khi mở rộng thư mục, index trống. Giữ các thay đổi hiện có. |
| gs25-phase1-a-worktree | ui_replen_receiving_improve · 75af1ac6447b33d99b99f76ed9ad3bdc73b716b0 | Sạch. Commit đợt A là nguồn bắt đầu B0. Cha trực tiếp là 9f6c17f611728005e9a5192493345683be0dfb26. |
| gs25-w10-report-refinement | feature/week10-report-refinement · 18557800ccb671637f24c94a09788e763005f225 | Sạch. Kiểm git status và index từ worktree báo cáo. |
| gs25-workspace-b0-worktree | ui_workspace_b0 · 75af1ac6447b33d99b99f76ed9ad3bdc73b716b0 | Worktree mới. Phần thay đổi chỉ gồm 5 Markdown chưa commit trong docs/workspace_b0/. |

Ba tệp đã sửa trong worktree đang dùng là custom_addons/gs25_receiving/__manifest__.py, custom_addons/gs25_receiving/models/__init__.py và docs/week10_audit/06_IMPROVEMENT_BACKLOG.md. Tệp chưa theo dõi gồm phần Guided Workflow, ERD và báo cáo/audit cục bộ. B0 không đưa chúng vào index, không stash hoặc chuyển nhánh worktree này.

Checkpoint cục bộ là tag **gs25-workspace-b0-baseline-20261215**, trỏ tới chính xác 75af1ac6447b33d99b99f76ed9ad3bdc73b716b0. Bundle nguồn đã qua git bundle verify. SHA-256 của bundle là 56BDD70F2F4CF75F26F68C0768CCDE7EFB7494A531495A8584DD4C3E107EE5F0. Tag và nhánh mới chưa push. [Bundle nguồn B0](C:/Users/PC/AppData/Local/Temp/gs25-workspace-b0-baseline-20261215.bundle)

## Phiên bản add-on

| Add-on | Manifest ở tag B0 và worktree nghiệp vụ ban đầu | Bằng chứng runtime gần nhất đã có |
| --- | --- | --- |
| GS25 Replenishment | 19.0.17.0.3 | Bản khôi phục cách ly đợt A và biên bản DEV 14/12 |
| GS25 Receiving | 19.0.24.0.4 | Bản khôi phục cách ly đợt A và biên bản DEV 14/12 |
| GS25 Date Check | 19.0.14.0.3 | Biên bản DEV 14/12 và kiểm kê trong bản dump trước đợt A |
| GS25 Dashboard | 19.0.1.0.3 | Biên bản DEV 14/12 và kiểm kê trong bản dump trước đợt A |

Đã đọc cả bốn manifest. Phiên bản đang chạy trực tiếp trên DEV tại thời điểm B0 chưa được đo lại. B0 không mở kết nối DB hoặc dịch vụ Odoo. [Biên bản Guided Workflow trên DEV ngày 14/12](C:/Users/PC/GS25-Odoo/Nhom2_GS25-Odoo19-TOBE/docs/report/gs25-guided-workflow/DEV_GUIDED_WORKFLOW_ACCEPTANCE.md) · [Bằng chứng bản khôi phục đợt A](C:/Users/PC/AppData/Local/Temp/gs25-phase1-a-evidence/restore.json)

## Baseline Prototype B và bằng chứng

- HTML Prototype B đã duyệt giữ nguyên. SHA-256 của HTML là 6DDDA31219C66C029DA9791F69A0229BC686AD4BC905E882084C12BA63426A6A. SHA-256 của ZIP là B1D831D4F282D286536B10C4A7D02F88ECFE598833AC43A40B179A2AE199F5E8. [Prototype B](C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/GS25_WORKSPACE_PROTOTYPE_B.html) · [Hồ sơ nghiệm thu B](C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/GS25_WORKSPACE_B_ACCEPTANCE.html) · [ZIP và 42 ảnh](C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/GS25_WORKSPACE_B_NGHIEM_THU.zip)
- Hồ sơ B ghi 13 nhóm kiểm Chrome HTML, 15 màn hình nghiệp vụ ở hai kích thước và kiểm tải 50/100 lô. Số thao tác A/B áp dụng cho hai prototype. Chưa có số đo thời gian hoặc bằng chứng tích hợp OWL thật. [Kết quả B](C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/TEST_RESULTS_B.json) · [Số đo](C:/Users/PC/AppData/Local/Temp/gs25-workspace-b/METRICS_A_B.json)
- B0 rà thêm bảy điểm UX trên đúng HTML đã duyệt ở Chrome 1366×768. Hai điểm có bằng chứng đạt ở HTML, hai điểm đạt một phần, ba điểm có khoảng trống. Chi tiết nằm trong kế hoạch tích hợp. [Kết quả rà UX B0](C:/Users/PC/AppData/Local/Temp/gs25-workspace-b0-ux-review.json)
- Bản Odoo cách ly đợt A cho mốc tham chiếu **172 ca ORM, 0 lỗi**, khôi phục registry, owner/grant và kiểm 1.765 tệp filestore. Đây là bằng chứng lịch sử ở đúng commit đợt A. B0 chỉ đối chiếu log và kiểm SHA-256 của 11 tệp trong manifest backup cũ. [Log hồi quy A](C:/Users/PC/AppData/Local/Temp/gs25-phase1-a-evidence/regression.log) · [Backup đã dùng](C:/Users/PC/GS25-Backups/ui-replen-receiving-20261215-200328/)

## Khôi phục và môi trường tích hợp đề xuất

- Để kiểm lại source, tạo worktree khác từ tag hoặc lấy tag từ bundle. Dùng checkout mới để giữ nguyên cả baseline lẫn nội dung chưa commit. Bundle gồm lịch sử và tag nguồn, không chứa 5 tài liệu B0 chưa commit hay dữ liệu Odoo.
- Khi có phê duyệt giai đoạn cần Odoo thật, dựng mới stack cách ly bằng image Odoo 19 Community và PostgreSQL tương thích với bộ backup đã xác minh. Dùng DB, volume filestore và tài khoản fixture riêng. Máy chủ HTTP chỉ mở trên loopback; ứng dụng không có đường ra tích hợp, mail, bot hoặc cron DEV. Quy trình đầy đủ ở [Kế hoạch tích hợp](B0_INTEGRATION_PLAN.md).
- Nếu B1–B6 cần quay lui, trở lại tag nguồn và bộ database/filestore cùng mốc trước lượt thử. Nếu đã nạp view, asset hoặc menu vào DB cách ly, quay lui cả lớp metadata đó. Chỉ B7 có thể đề xuất thao tác DEV và cần phê duyệt riêng cùng backup mới.
