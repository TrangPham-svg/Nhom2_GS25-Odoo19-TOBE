# B3–B6 · Bàn giao tích hợp Workspace

Ngày 16/12/2026, giờ Việt Nam. Hạn chính thức thứ Sáu 18/12, còn chờ giờ T để áp dụng T−5 giờ. Bản demo tiến độ đóng băng lúc 20:00 và demo nội bộ lúc 21:00 ngày 16/12. Cổng demo dùng bản đã kiểm trên clone. Các phép đo còn thiếu tiếp tục trước hạn chính thức.

[Mở Odoo cách ly](http://127.0.0.1:18232/odoo/gs25-workspace). Database giao diện và fixture `gs25_workspace_b3`, hồi quy `gs25_workspace_b6_regression`, tranh chấp `gs25_workspace_b6_races`. Các container B1 mang tên cũ và dùng mạng riêng `gs25-b1-net`. Relay chỉ nghe loopback. Runtime bàn giao dùng Replenishment 19.0.17.0.7, Receiving 19.0.24.0.10, Dashboard 19.0.1.0.3, Date Check 19.0.14.0.3. Phạm vi mã là Workspace và test. Các quy tắc tồn, ACL và schema tiếp tục theo nguồn nghiệp vụ.

| Điểm | Checkpoint và tập tệp |
| --- | --- |
| B2 | `8c3d0cb640276ce92717c79163a40ac46370a5f7` và tag `gs25-workspace-b2-checkpoint-20261216`. |
| B3 | `49ddd3b`, tag `gs25-workspace-b3-checkpoint-20261216`. Hai manifest, phần shell JS/QWeb, `workspace.py`, `workspace_operations.py`, đăng ký model. Receiving .0.7, Replenishment .0.6. |
| B4 | `0ca72ae`, tag `gs25-workspace-b4-checkpoint-20261216`. `workspace_receiving.py`, đăng ký model và Receiving .0.8. |
| B5 | `efe7968`, tag `gs25-workspace-b5-checkpoint-20261216`. `workspace_exceptions.py`, đăng ký model và Receiving .0.9. |
| B6 | Commit chứa báo cáo này. Hai manifest, `workspace.py`, `workspace_receiving.py`, bộ shell JS/XML/SCSS cho QC và timeout, `gs25_receiving/tests/__init__.py`, hai tệp `test_workspace_operations.py` và `test_workspace_shelf_and_scope.py`, hồ sơ bàn giao. |

## Nghiệp vụ và kiểm thử

| Hạng mục | Trạng thái | Bằng chứng |
| --- | --- | --- |
| B3 nhận việc, xem nhu cầu soạn/lô/HSD, sửa lượng và checklist | PASS | Chrome DW mở hàng đợi, tiếp nhận và checklist. ORM gọi trực tiếp bằng actor DW, so lượng và chốt trước bàn giao. Test quyền NV, kiêm nhóm và revision hụt. |
| B3 bàn giao một phần | PASS | DX-013, DW/OUT/00015 bàn giao 6, tạo đúng một backorder DW/OUT/00016. Log gốc ghi actor DW; nhu cầu chưa hoàn tất tách khỏi mốc đã xuất/bàn giao. |
| B4 đếm, xác nhận 0, tìm và QC | PASS | ORM thử 50 và 100 lô, trung vị lần đọc trang cuối khoảng 35,2 và 35,4 ms qua 8 mẫu mỗi cỡ. Chrome thử 100 dòng lô, trang cuối, đánh dấu 0 trong ngăn và đọc QC đã chốt. ORM dùng route Workspace để chuẩn bị và nhập các tiêu chí QC, xác nhận phiên, kiểm lô chưa xử lý vẫn chưa có giờ/người QC. Bộ fixture lô tổng hợp được dùng đo bảng riêng. |
| B4 phím tắt và lưu chuyển lô kế tiếp | PARTIAL | Test adapter xác nhận chuyển đúng lô chưa xử lý sau khi lưu. Chrome chụp ngăn QC đang mở. Hai lượt bàn phím đầu phát hiện lỗi focus khi mở/đóng ngăn. Bản cuối PASS với Space, Tab tới ô lượng, Escape và trả focus đúng dòng nguồn. `keyboard.json`. Chưa nghiệm thu nhiều lô QC liên tiếp với người dùng. |
| B5 nguồn của SL/KĐ, giữ vật lý và quyền | PASS | Hai hồ sơ SL/KĐ trong cùng phiếu test, lượng 2 và 1; mở đúng dòng QC từ KĐ, chặn dùng ID của hồ sơ khác. Chrome xem ngăn chi tiết ngoại lệ. |
| B5 NVT/IN, STOR, INT, lên kệ | PASS | NVT/IN/00016 và NVT/STOR/00008 chốt 6 qua action hiện hành. Test kệ lập NVT/INT theo lô có nhu cầu, xác nhận đúng 5, chặn lập lần nữa khi hết nhu cầu. Điều kiện giữ vật lý/cách ly Odoo và ghi kho nằm ở wizard gốc. |
| B6 tương thích, quyền âm, kiêm nhóm, nhiều công ty | PASS | Bản đề cử chạy lại toàn bộ 204 ca, 0 failed và 0 errors. Gồm 195 hồi quy và 9 ca Workspace. Quyền âm route, tổ hợp nhóm DW–Receiving, đọc/ghi chéo công ty và context mạo danh. Chrome smoke cả bốn Add-on PASS. `smoke.json`. |
| B6 tranh chấp, giao bù, backorder và nhiều UoM | PASS | Năm ca race nhập/cách ly và bảy ca race RC4 chạy trong DB races. Xuất một phần đã đối chiếu bàn giao/backorder trên clone. Hồi quy gốc có chuyến nhiều nguồn trong phạm vi test, UoM hỗn hợp, giao bù và lượng forecast duy nhất. Ca mới ghép nguồn xuất 4 + 6 vào một phiếu, forecast 10 và hai dòng snapshot cộng 10. Ma trận UAT thực tế vẫn cần người nghiệp vụ xác nhận. Log RC4 ghi một deadlock được Odoo retry, giao bù không nhân đôi. |
| B6 timeout | PASS | Chrome chặn phản hồi HTTP 200 từ thao tác đếm trong fixture. Sau 15 giây Workspace báo chưa rõ kết quả và yêu cầu đối chiếu. Tải lại thấy dòng đã ghi số lượng 1 và khớp. `timeout.json`. |
| B6 đo cùng lô/fixture | PASS kỹ thuật | Cùng NVT/IN/00012, vai trò NV và lô B6STRESS-077. Mỗi tuyến một thao tác, chuyển toàn màn hình 1 → 0, không hộp thoại hoặc nhập lại. Trung vị ba lượt qua relay 9,963 s → 3,803 s. Đây là phép đo kỹ thuật từ khi phiếu đã mở. `before-after.json`. |
| B6 stock/audit | PASS | Ngay sau tuyến đầu, DW giảm từ 20 xuống 14, giữ chỗ từ 7 xuống 1, NVT lưu 6, vị trí trung chuyển và đầu vào về 0. Ảnh chụp SQL trước khi dùng backorder cho demo QC. Định nghĩa bảng/cột SQL giữa B2 và B3 khớp checksum. |
| B6 UAT tổng thể và nghiệm thu người dùng | NOT TESTED | Chờ demo và người dùng xác nhận. Phép đo trình duyệt là mẫu kỹ thuật với fixture, chưa tuyên bố giảm thời gian UAT. Hai lượt thử bộ đo legacy ban đầu chưa tìm được đúng phần tử tìm kiếm/phân trang. Lượt cuối chọn cùng lô hiển thị trang đầu ở hai giao diện và ghi đủ sáu lần đo. |

## Phép kiểm công thức

- Min 35, Max 40, forecast 34,99 / 35 / 35,01 cho kết quả 5,01 / 0 / 0.
- Date Check: lô có 10 đơn vị, báo giữ vật lý 3. Tồn vật lý 10, đủ điều kiện và khả dụng từ 10 xuống 7 trước khi có ghi tồn cách ly. Inbound fixture khác từ 10 về 4 sau count 5 và QC loại 1.
- Hai lô legacy thiếu `removal_date`: cùng đủ ngưỡng xuất. Lô đến trước nhưng HSD còn 30 ngày được chọn trước lô đến sau có HSD còn 20 ngày. Đây là fallback hiện tại theo ngày nhập, không đáp ứng mục tiêu “HSD sớm hơn luôn đi trước” nếu áp cho dữ liệu thiếu ngày loại bỏ. Cần quyết định liệu dùng `expiration_date` làm khóa dự phòng trước `in_date` hay điền ngày loại bỏ theo dữ liệu lịch sử. Kiểm lại cùng fixture trước khi phê duyệt thay đổi.
- Ngưỡng một ngày với giờ xét 16:58 UTC và HSD 17:02 UTC cùng ngày: múi giờ Việt Nam qua ngày mới nên đủ một ngày lịch, UTC vẫn dưới ngưỡng. Source dùng ngày theo ngữ cảnh. Cần chọn múi giờ nghiệp vụ chung nếu các actor phải cho cùng kết quả.
- Ca reservation, cách ly, không ghi tồn và không cộng nguồn hai lần nằm trong test gốc và test mới. Giao bù thực thi lặp bị khóa trong race RC4. Công thức ADS mở rộng nằm ở đề xuất riêng.

## Demo và phục hồi

Tuyến demo tiến độ dùng quyền thật trong clone. Phiếu DX-015 đã giữ chỗ 9 đơn vị thuộc hai lô và còn mở ở DW/OUT/00017. [Kịch bản demo](B6_DEMO_RUNBOOK.md). Tuyến trình bày gồm DW mở hàng đợi/backorder và checklist, NVT mở kiểm đếm/QC, quản lý mở hồ sơ SL/KĐ, sau đó đối chiếu chứng từ nhập/lưu và nhu cầu kệ. Ảnh ghi trong `%TEMP%/gs25-b3-evidence`. Giai đoạn phát triển dùng một worktree tích hợp để giữ một người sở hữu shell. Hồi quy, race và fixture giao diện chạy song song trên ba database tách biệt. Lượt chạy clone đầu hoàn tất tuyến nghiệp vụ khoảng 11:26. Lượt hồi quy 195 ca mất 163,34 giây, kết thúc 11:30. Kiểm chứng bổ sung từ 11:30 đến trước 12:00. Lượt chạy đầy đủ bản đề cử mất 153,73 giây. Bằng chứng gồm chín ca mới, hai bộ race, benchmark và ảnh. Dự toán còn 2–4 giờ công cho nghiệm thu theo vai trò, thao tác bàn phím, diễn tập và chỉnh vấn đề UAT phát hiện. Quyết định chính sách FEFO legacy hoặc múi giờ tách khỏi dự toán này. Các mốc người dùng cần xác nhận vẫn tính theo ngày 18/12.

Rollback bằng tag từng đợt hoặc B2. Khôi phục cặp dump `/tmp/gs25-b3-before.dump` và filestore nguồn B2 vào clone riêng để trả cả phiên bản, metadata và tồn về mốc trước B3. Sau khi restore, kiểm registry, quyền, stock quant/line, lịch sử và smoke bốn add-on. Các chứng từ của race nằm ở DB races. Hai bộ race được chạy bằng bản sao bộ chạy trong bộ nhớ, chốt tên database cách ly và bổ sung helper fixture bàn giao/video đã bị thiếu ở script cũ. Cặp snapshot demo `/tmp/gs25-b6-demo-20261216.dump` và `/tmp/gs25-b6-demo-20261216-filestore.tar.gz` đã đọc được mục lục và ghi SHA-256 trong `demo-backup-checksums.txt`.

Tất cả 15 mã `PENDING_SOURCE` giữ nguyên. Rà lại các tệp đính kèm ban đầu chỉ thấy danh sách mã theo dải. Backlog Date Check và đề xuất ADS giữ riêng để quyết định. Các mục D01–D05, ba mức bao bì, RC01B và thất thoát vận chuyển chưa được thay đổi. [Phương án ADS và Date Check](B6_SALES_AND_DATE_CHECK.md) · [Kế hoạch tăng tốc](../workspace_b2/B3_B6_ACCELERATION_PLAN.md).
