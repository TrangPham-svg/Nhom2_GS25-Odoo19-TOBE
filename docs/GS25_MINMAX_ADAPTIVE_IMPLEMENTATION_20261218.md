# GS25 Smart Replenishment · Triển khai Adaptive Min–Max

Ngày 18/12/2026. Baseline `f4377eb`, nhánh nguồn `ui_gs25_receiving_stitch_20261218`. Commit triển khai `782160aaf6254a15ddfff07a807bb20087da03ea` trên nhánh `feature/gs25-minmax-adaptive`. Preview cách ly `gs25_smart_replenishment` cổng 18260. [Đăng nhập](http://127.0.0.1:18260/web/login?db=gs25_smart_replenishment)

Audit nguồn `GS25_MINMAX_AUDIT_20261218.md` được xác minh và sao lưu trước khi tạo worktree. [Bản audit kế thừa](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/GS25_MINMAX_AUDIT_20261218.md). Preview 18259, checkpoint trước đó và Date Check giữ nguyên. [Backlog chốt giao diện](GS25_RECEIVING_FINAL_UI_BACKLOG_20261218.md)

## Cấu hình và migration

- Nâng phiên bản `gs25_replenishment` lên `19.0.17.0.9`. Odoo thêm trường cấu hình vào `stock.warehouse.orderpoint` và trường snapshot JSON vào dòng DX. Dữ liệu cũ mặc định Fixed. Dòng DX cũ chưa có snapshot tiếp tục mở bình thường.
- Phương pháp, chu kỳ C, Safety Stock SS và xác nhận đã thiết lập SS nằm theo orderpoint của SKU/cửa hàng. L đọc cấu hình lead time hiện có của công ty. C độc lập với số ngày dự trữ cũ, vốn mang nghĩa khác. SS cho phép cấu hình rõ 0. P dùng trường bội số GS25 có sẵn. Min–Max giữ trường native và kiểm tra hiện hành.
- Quyền chỉnh cấu hình dùng chốt quản lý cửa hàng và kiểm công ty/kho trong ORM. Không đổi ACL, record rule hay nhóm của người dùng. Adaptive thiếu chu kỳ dương hoặc SS chưa thiết lập dùng fallback. Bội dương phải tương thích với độ chính xác ĐVT, kiểm cả đầu vào trước khi số đã lưu có thể bị làm tròn.
- Ứng viên chỉ thay đổi policy cho orderpoint opt-in. Kiểm thử trên bản sao xác nhận **57/57** dòng ứng viên Fixed giống nhau trước/sau ở mọi trường nghiệp vụ cũ, cộng **9/9** ca biên.

## Công thức và căn cứ

- **Fixed:** `F=E+I−O`. Nếu `F<Min` theo ĐVT thì `Q=max(0, round_UOM(Max−F))`, còn lại 0. Giữ các chốt nguồn và workflow cũ.
- **Adaptive:** `H=L+C` và `F=E+I−O` trong H. `s=min(Max,max(Min,ADS×L+SS))` và `S=min(Max,max(s,ADS×H+SS))`. Nếu `F<s` theo ĐVT thì `Qraw=S−F`, còn lại 0. Giữ được forecast âm. `Qpack=ceil(Qraw/P)×P`, `Qcap=floor(max(0,min(A,Max−F))/P)×P`, `Q=min(Qpack,Qcap)` và `Unmet=max(0,Qraw−Q)`. Engine giải thích tăng do bội, hạn chế DW, Max và không đủ một bội. Dòng có nhu cầu nhưng Q=0 vẫn có thể xuất hiện để cho thấy phần chưa đáp ứng.
- **Effective stock và lịch ETA:** dùng lại lượng đủ điều kiện `E`, phân bổ DW `A`, các bucket giữ/hết hạn/cách ly và ngân sách nguồn Receiving từ baseline. Adaptive tính incoming theo ngày kế hoạch của move tại ranh giới, dùng ngày NVT/IN khi move lưu kho chưa có và chưa được nguồn downstream bao phủ. Chuyến ngoài kỳ, quá ETA và thiếu ETA được giữ riêng và không cộng I. Outgoing quá hạn hoặc thiếu mốc được tính tại thời điểm hiện tại, outgoing tương lai xét theo H. Reservation được dùng để xác định lượng xuất phù hợp, không trừ hai lần. Cảnh báo thiếu trước ETA dựa trên lũy kế move đã biết theo thời gian. Cảnh báo dư khi có chuyến đến muộn xét đỉnh dự báo ngoài kỳ cộng Q. Hai cảnh báo không tự dời lịch hay thay đổi chứng từ.
- **ADS:** cửa sổ 28 ngày lịch Việt Nam đã kết thúc. Chỉ tổng hợp dòng POS Done đã ghi tồn, đúng công ty/cửa hàng/SKU, thuộc ngày được xác nhận đầy đủ. Ngày đầy đủ không bán vẫn có trong mẫu số. Dòng lịch sử và ngày hiện tại bị loại. ADS có sàn 0. POS hiện hành từ chối hoàn trả âm. Khi có quy trình hoàn trả hợp lệ, cần đối chiếu riêng trước khi đưa vào nguồn ròng.
- **Độ phủ:** không tìm thấy dữ liệu xác nhận đầy đủ cho ngày bán. Trạng thái Done của CSV chỉ chốt các dòng trong một đợt nhập. Hook `_gs25_complete_pos_dates` trả tập rỗng trong cấu hình cài đặt hiện tại. Khi thiếu độ phủ, dùng Fixed và ghi lý do. Mốc đề xuất 80% tương ứng 23/28 ngày được đóng thành hằng số, chờ Trang xác nhận trước phát hành. Chỉ fixture kiểm thử cung cấp ngày đầy đủ qua override tạm. Giữ nguyên dữ liệu độ phủ trong production.
- **Chốt đơn:** lưu snapshot trên dòng DX, khóa và tính lại điều kiện khi đặt. Nếu phương pháp thực tế đổi, lượng duyệt vượt mức Adaptive hiện tại hoặc sai bội, chặn xác nhận và đưa về quy trình rà soát/duyệt lại hiện có. Không ghi đè lượng duyệt, không sinh thêm mua do ADS đổi. Fixed và fallback vẫn dùng luồng supply hiện hành.

## File và method

| File | Thay đổi |
| --- | --- |
| `gs25_replenishment/models/adaptive_replenishment.py` | `_gs25_adaptive_calculation`, `_gs25_replenishment_decisions`, `_gs25_check_replenishment_decision`, snapshot và dữ liệu drawer. |
| `gs25_replenishment/models/eligible_stock.py` | `_gs25_forecast_boundaries`, `_gs25_forecast_reservations`, `_gs25_adaptive_forecast`. Dùng chung bộ lọc nguồn giữa forecast cũ và mới. |
| `gs25_replenishment/models/pos_sale_import.py` | `_gs25_complete_pos_dates`, `_gs25_adaptive_sales` và cửa sổ ngày Việt Nam. Giữ phép bán bình quân Fixed. |
| `gs25_replenishment/models/stock_orderpoint.py` và `views/stock_orderpoint_views.xml` | Cấu hình orderpoint và chốt quyền/tham số phía máy chủ. |
| `gs25_replenishment/models/replenishment_proposal.py` | Căn cứ khi tạo/refresh DX và revalidate khi đặt dưới khóa. |
| `gs25_receiving/models/workspace_replenishment.py` và `gs25_replenishment/static/src/document/document.xml` | Truyền căn cứ đã lưu sang drawer DX. JavaScript chỉ trình bày dữ liệu máy chủ. Không đổi form Receiving. |
| `gs25_replenishment/__manifest__.py`, `models/__init__.py`, `tests/test_replenishment_flow.py` | Nạp model, nâng phiên bản và bổ sung ca kiểm thử. |

Mọi đường dẫn trong bảng tính từ `custom_addons/`. [Kết quả, ảnh và log](GS25_MINMAX_ADAPTIVE_TEST_RESULTS_20261218.md)

## Điểm còn cần duyệt

Nguồn xác nhận đầy đủ theo ngày, ngưỡng 23/28 và nghiệp vụ hoàn hàng phải có căn cứ trước khi phát hành Adaptive. Ngày move là ETA kế hoạch gốc, chưa có chính sách mới cho trễ chuyến/ETA không rõ hoặc dự báo bán theo giờ. Ca Receiving #42 giữ BLOCKED. Không push, merge hoặc triển khai DEV/DEMO/EDU.
