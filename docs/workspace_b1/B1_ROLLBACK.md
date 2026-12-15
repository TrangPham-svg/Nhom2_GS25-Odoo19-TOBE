# B1 – Rollback

| Thành phần | Điểm khôi phục |
| --- | --- |
| Mã trước B1 | Commit `2d44d07b6f2d2d600cda02e4cb552d229d5ba32a`, có năm tài liệu B0 |
| Checkpoint đợt A | Tag `gs25-workspace-b0-baseline-20261215` tại `75af1ac6447b33d99b99f76ed9ad3bdc73b716b0` |
| Bundle | `%TEMP%/gs25-workspace-b0-baseline-20261215.bundle`, đã đối chiếu SHA và `git bundle verify` |
| Nguồn phục hồi | `C:/Users/PC/GS25-Backups/ui-replen-receiving-20261215-200328`, dùng dump và filestore theo cặp |
| Database cách ly | `gs25_workspace_b1` và `gs25_workspace_b1_paging` |

1. Chuyển người thử về menu GS25 hiện hành hoặc dừng relay loopback. Chỉ thao tác các tài nguyên B1.
2. Lưu log và ảnh trước khi đổi runtime. Tạo worktree khác tại commit trước B1, hoặc tạo commit revert riêng trên nhánh tích hợp nếu cần lưu lịch sử đảo thay đổi.
3. Rollback đầy đủ trên database cách ly mới khôi phục từ dump và filestore. Giữ database B1 để đối chiếu khi cần. Cách này đưa phiên bản add-on, menu, action và asset metadata về cùng một mốc.
4. Xác minh owner/grant, registry, filestore, HTTP, bốn add-on và checksum bảng nghiệp vụ trước khi mở lại URL.

Việc quay lại source riêng lẻ vẫn để metadata B1 trong database đã nâng cấp. Giữ hai add-on nghiệp vụ đã cài và dùng phương án khôi phục theo cặp ở trên. Quy trình rollback B1 chưa được chạy. Việc khôi phục nguồn ban đầu đã được kiểm chứng trên môi trường cách ly.
