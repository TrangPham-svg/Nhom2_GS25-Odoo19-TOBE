# Kế hoạch tăng tốc B3–B6

Ngày 16/12/2026. Giữ Prototype B cho thao tác trên Workspace. Dự toán dựa trên action, wizard, chốt quyền và kiểm thử có trong cây mã B1/B2. Đơn vị là giờ công tập trung, gồm tích hợp và test chức năng tại đợt. Ước lượng chưa tính thời gian chờ phê duyệt, hạ tầng hoặc sửa lỗi ngoài phạm vi.

| Đợt | Bắt buộc và điểm tựa source | Có thể dời khỏi buổi demo | Ước lượng |
| --- | --- | --- | --- |
| **B3 · DW soạn và bàn giao** | Màn 04–05. Hàng đợi DW, lô/HSD, số cần/đã soạn, checklist trong ngăn phải, chốt bàn giao và luồng backorder gốc. Dùng `gs25_replenishment/models/stock_picking.py` và view kho hiện có, khóa và FEFO, fingerprint và chốt theo actor. Kiểm xuất một phần, lô không hợp lệ, phân quyền DW và legacy. | Tinh chỉnh thu/phóng nhóm lô, phím tắt bổ sung, bộ ảnh các biến thể ít dùng. | 4–6 giờ công |
| **B4 · Receiving, đếm và QC** | Màn 06–07. Đếm theo dòng/phiên, phân biệt 0 đã đếm và chưa đếm, bộ lọc, nhảy đúng dòng, drawer QC có lưu và lô sau, khoá revision, HSD và nhóm lượng. Tái dùng `guided_receiving_lines.py`, `receiving_line.py`, `quality_policy.py`, `wizard/receiving_operation.py`. Giữ chốt đếm/QC, gợi ý lượng đạt chỉ sau khi chủ động kiểm. | Tinh chỉnh thao tác scan ngoài kịch bản đã xác nhận. Ba mức bao bì cần quyết định B0, hệ thống tiếp tục theo biểu diễn hiện hành. | 6–9 giờ công |
| **B5 · SL/KĐ, cách ly, nhập/lưu/kệ** | Màn 08–15. Ngăn mở đúng sản phẩm/lô/căn cứ, tái dùng đếm/QC, người phụ trách, lý do và kế hoạch xử lý theo lượng/UoM. Tách giữ vật lý, ghi tồn cách ly, phần đạt, NVT/IN, STOR và INT/kệ. Dùng `exception_resolution.py`, `receipt_stock.py`, `resolution_stock.py`, `shelf_stock.py` và wizard gốc. | Trình bày lịch sử mở rộng, nhúng các wizard hiếm khi action chuẩn đã chạy đúng với ngữ cảnh và quyền. RC01B/thất thoát vẫn theo quyết định nguồn. | 8–12 giờ công |
| **B6 · Tích hợp và nghiệm thu kỹ thuật** | T01–T18 theo B0. Các đợt trước kiểm từng lát cắt. B6 kiểm chứng từ đi xuyên DX → DW → Receiving → ngoại lệ/kho/kệ, tranh chấp giữa hai phiên, bảo toàn ACL, tồn và lịch sử, hiệu năng 100 dòng và smoke Date Check/Dashboard. Đối chiếu bằng cùng fixture, hai độ rộng và tài khoản nghiệp vụ. | Đồ họa trình bày báo cáo, các ảnh góc nhìn trùng lặp. Chốt quyền âm, tồn, hồi quy và chứng cứ ca demo vẫn bắt buộc. | 5–8 giờ công |

Máy chủ tiếp tục là nguồn thẩm quyền. Các thao tác nghiệp vụ dùng phương thức hiện có từ Workspace. Modal gốc chỉ dành cho tác vụ cần xác nhận/lý do hoặc chưa đạt tương đương audit khi nhúng. Date Check, Dashboard và các quy tắc tồn nằm trong phạm vi bảo toàn. 15 mã RP-UX-01–05 và RC-OPT-01–10 giữ `PENDING_SOURCE`.

## Phân công song song an toàn

- B3 chủ yếu trong Replenishment/DW. B4 làm phần Receiving/count/QC trong tệp riêng. Chốt contract `picking ID + actor + current revision`, dùng worktree và clone DB riêng. Một người sở hữu menu/shell chung.
- B5 có thể dựng ngăn hồ sơ/nguồn và test fixture từ các hồ sơ đã có trong lúc B4 đang tích hợp. Kiểm E2E B5 bắt đầu sau khi hai contract chốt count/QC chạy thật. Không cho hai luồng cùng sửa adapter dùng chung hoặc ghi vào một fixture.
- B6 chuẩn bị fixture, phân quyền âm, số đo, ảnh và script ngay từ đầu. Tích hợp bản đọc/ghi theo thứ tự B3 → B4 → B5 trên clone tích hợp, fingerprint sau mỗi nhóm. Mọi giao dịch thử nằm ở clone.

## Tiêu chí chốt theo đợt

| Đợt | Bằng chứng chấp nhận | Điểm quay lại |
| --- | --- | --- |
| B3 | DW đúng tuyến soạn và bàn giao được từ Workspace. Lô không đủ điều kiện bị chặn; partial tạo đúng một backorder; phiếu cũ thiếu mốc hiện đúng. T07, T08, T15. | Commit B2 và clone trước khi tạo backorder, menu Inventory gốc để đối chiếu. |
| B4 | Đếm 0 chủ động, phiên cũ bị từ chối, lô chưa QC không thành đạt, tiến độ theo phiên và thao tác bàn phím đúng. Test 50/100 dòng lô, ca hết hạn/sai lô và mất mạng giữ nháp. T09–T11, T17. | Commit B3 và snapshot trước thử đếm/QC. |
| B5 | Đối chiếu SL/KĐ theo dòng/lô/UoM, quyền phản hồi đúng người, hàng chưa đủ căn cứ không ghi tăng, NVT/IN và STOR có mốc riêng, kệ dùng chứng từ INT đúng quan hệ. T12–T15. | Commit B4 và snapshot DB/filestore trước thử ghi kho. |
| B6 | Chạy một tuyến thường và một tuyến có nhiều ngoại lệ, ca âm, tranh chấp, hồi quy bốn add-on và số đo theo fixture giống nhau. Chứng từ, tồn kho, quyền và bằng chứng khớp. | Mốc B5 cuối đã kiểm chứng, giữ log và quay clone thử về snapshot tương ứng. |

## Cổng theo hạn chót

Gọi **T** là giờ nộp của chủ dự án theo giờ Việt Nam. Chưa có giờ nộp chính xác trong yêu cầu. Cố định giờ ngừng thêm chức năng tại **T−5 giờ**. Từ **T−5 đến T−2** dành cho hồi quy quan trọng và sửa lỗi chặn nghiệm thu. Từ **T−2 đến T−1** đóng băng ứng viên, chụp ảnh và chạy demo thử bằng dữ liệu cách ly. Giờ cuối dành cho đóng gói, đối chiếu chứng cứ và dự phòng.

Tổng 23–35 giờ công. Một người trong một ngày có thể thiếu thời gian cho toàn bộ B3–B6. Với ba luồng công việc và tệp/DB tách như trên, đường găng vẫn khoảng 14–21 giờ thực tế trước dự phòng vì B5/B6 phụ thuộc kết quả B4. Nếu mốc T−5 đến trước khi đủ cổng, bàn giao snapshot đã kiểm và liệt kê chức năng còn mở theo đúng giai đoạn. Giữ nguyên phạm vi đích, ghi rõ ca demo đã xác minh và ca chờ. B7 là quyết định triển khai riêng.

## Điều kiện duyệt một lần cho B3–B6

Duyệt phạm vi và tiêu chí theo bảng, quyền làm việc trên clone riêng và mốc dừng cứng. Các quyết định D01–D05 của B0 tiếp tục theo phê duyệt riêng. Chấp nhận kỹ thuật dựa trên chứng từ thật trong clone, quyền âm, không nhân đôi stock move và bộ test hồi quy có log. [Phạm vi B0](../workspace_b0/B0_INTEGRATION_PLAN.md) · [Bảng test B0](../workspace_b0/B0_TEST_PLAN.md) · [Backlog cập nhật](B2_BACKLOG_REVIEW.md).
