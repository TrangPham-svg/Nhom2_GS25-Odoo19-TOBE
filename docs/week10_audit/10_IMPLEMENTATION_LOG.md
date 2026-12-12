# Nhật ký triển khai

## 12/12/2026 · W10-INIT

| Hạng mục | Thực tế |
| --- | --- |
| Kiểm baseline | Xác nhận root đúng dự án, develop tại `7b196b054ac24cc05fed6d3dc0bd42b370c5151e`, upstream `origin/develop`, working tree sạch và ba manifest đúng phiên bản. |
| Nhánh | Tạo và chuyển sang `feature/week10-improvements` cục bộ từ đúng HEAD của develop. Không đặt upstream và không di chuyển đầu nhánh develop/main. |
| Tài liệu | Tạo 12 Markdown trong `docs/week10_audit/`. Tận dụng AUDIT-02/03/04 và ghi hướng AUDIT-05 được cung cấp. |
| Nguồn chờ | PENDING_SOURCE cho báo cáo gốc AUDIT-01. Chờ chi tiết AUDIT-05, gồm Date Check và phân quyền tổng thể. |
| Nghiệp vụ và triển khai | Không đổi code hoặc cấu hình. Không truy cập database, không chạy Cron/test/upgrade. Không commit hoặc push. |

## 12/12/2026 · W10-RP01

- Checkpoint W10-INIT `8e32aa2efa72c77554be97959b2e3ac2a9fb9ccf` chứa đúng 12 Markdown.
- `gs25_replenishment/__manifest__.py` tăng lên 19.0.11.0.0. `models/pos_sale_import.py` tách xác nhận lịch sử và ghi tồn, dùng chung định danh bán, khóa PostgreSQL, kiểm tra trạng thái và unique index, giữ nguyên phương thức tạo xuất kho.
- `views/pos_sale_import_views.xml` thêm chọn mục đích, nút theo trạng thái, bộ lọc và phân nhóm. Danh sách phiếu phân biệt dữ liệu chưa hoàn tất. Báo cáo List/Pivot dùng dữ liệu hợp lệ đã xác nhận và không cộng số lượng khác đơn vị.
- `migrations/19.0.11.0.0/pre-migration.py` phân loại phiếu tồn cũ dựa trên phiếu xuất kho đã hoàn tất, cùng công ty và kho. Phiếu chưa rõ mục đích chờ người dùng phân loại. Giữ mã, khóa dòng bán hàng, Sequence và chứng từ.
- `gs25_replenishment/tests/test_replenishment_flow.py` bổ sung kiểm thử phân loại, báo cáo, phân quyền và chống trùng. Hai fixture `gs25_receiving/tests/test_pos_shelf.py` và `gs25_receiving/tests/rc7_concurrency.py` khai báo mục đích ghi tồn để tiếp tục chạy luồng sản xuất hiện hành. Receiving không đổi mã chạy thực tế hoặc phiên bản.
- Nâng cấp và kiểm thử trên PostgreSQL cách ly. DEV và DEMO chưa triển khai. Source W10-RP01 chưa commit.
