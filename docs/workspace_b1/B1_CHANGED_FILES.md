# B1 – Danh sách tệp

| Tệp | Thay đổi |
| --- | --- |
| `custom_addons/gs25_replenishment/__manifest__.py` | Khai báo asset OWL dùng chung và cập nhật phiên bản. |
| `custom_addons/gs25_replenishment/static/src/workspace/workspace.js` | Điều phối OWL, định tuyến, tải dữ liệu, phân trang, drawer, focus và cảnh báo chưa lưu. |
| `custom_addons/gs25_replenishment/static/src/workspace/workspace.xml` | QWeb cho tiêu đề, sidebar, breadcrumb, Việc tiếp theo, tiến trình, tab, bảng và drawer. |
| `custom_addons/gs25_replenishment/static/src/workspace/workspace.scss` | CSS scoped, nội dung tự xuống dòng, sticky header và bố cục theo chiều rộng. |
| `custom_addons/gs25_receiving/__manifest__.py` | Nạp menu, client action và entry point. Cập nhật phiên bản. |
| `custom_addons/gs25_receiving/models/__init__.py` | Nạp phần mở rộng Workspace. |
| `custom_addons/gs25_receiving/models/workspace.py` | Năm RPC đọc/điều hướng với kiểm tra quyền và phạm vi chứng từ. |
| `custom_addons/gs25_receiving/static/src/workspace/action.js` | Đăng ký OWL client action. |
| `custom_addons/gs25_receiving/views/workspace_actions.xml` | Tạo menu và client action. |
| `docs/workspace_b1/B1_IMPLEMENTATION_REPORT.md` | Baseline, môi trường, thành phần và việc còn thiếu. |
| `docs/workspace_b1/B1_CHANGED_FILES.md` | Danh sách tệp và tác động. |
| `docs/workspace_b1/B1_TEST_RESULTS.md` | Kết quả kiểm thử và vị trí bằng chứng. |
| `docs/workspace_b1/B1_SECURITY_REVIEW.md` | Kiểm tra quyền và giới hạn xác minh. |
| `docs/workspace_b1/B1_ROLLBACK.md` | Khôi phục môi trường cách ly. |

Commit B1 chứa chín tệp source và năm tài liệu trên. Ảnh và bằng chứng lưu riêng tại `%TEMP%/gs25-b1-evidence`.
