# GS25 Smart Replenishment · Kết quả kiểm thử Adaptive Min–Max

Baseline `f4377eb`. Commit triển khai `782160aaf6254a15ddfff07a807bb20087da03ea`. Preview cổng 18260, database `gs25_smart_replenishment`. Test tự động và ca cạnh tranh chạy trên database sao chép riêng. Test Chrome dùng tài khoản hiện có của **Nhân viên NVT** để xem DX, **Cửa hàng trưởng** để xem lượng duyệt và cấu hình. Không cấp thêm quyền quản trị hệ thống cho các tài khoản. [Đăng nhập](http://127.0.0.1:18260/web/login?db=gs25_smart_replenishment)

## Kết quả tổng hợp

| Nhóm | Trạng thái | Minh chứng |
| --- | --- | --- |
| Bộ 206 ca hiện hành và 8 method Adaptive | PASS **214/214** | Chạy chung Replenishment, Receiving, Date Check, Dashboard trong DB hồi quy riêng. |
| 9 ca biên Fixed và so sánh Fixed trước/sau | PASS | 9/9 ca read-only. So sánh đủ trường nghiệp vụ cũ của 57 dòng ứng viên, kết quả giống nhau. |
| Chứng từ nguồn, thực nhận và tồn | PASS | Hai yêu cầu xác nhận đồng thời cho cùng một DX trên database ca cạnh tranh. Một tạo đơn, một bị chặn. DW giữ 24 Adaptive, 32 Fixed, 18 ca thiếu và 0 ca thiếu một lốc. DW/OUT/00023, NVT/IN/00024, NVT/STOR/00011 đều done. Tồn sử dụng tại NVT lần lượt 32, 40, 26 và 8. Không còn incoming cho bốn SKU sau lưu. Người xác nhận thử không thuộc nhóm quản trị hệ thống. |
| Chrome theo vai trò, hai độ phân giải | PASS | NVT và Cửa hàng trưởng mở Fixed, Adaptive, thiếu DW, thiếu một lốc và fallback. Kiểm bảng 50/100 SKU, từng trang 25 dòng, tìm mã và mở drawer ở 1366×768, 1920×1080. Menu cấu hình xuất hiện cho Cửa hàng trưởng, không xuất hiện cho NVT. |
| Nguồn độ phủ ngày POS triển khai thật | BLOCKED | Import CSV hiện không xác nhận ngày đã đầy đủ. Fixture dùng nguồn ngày đầy đủ tạm trong giao dịch kiểm thử. Runtime thường trả fallback Fixed. |
| Receiving #42 | BLOCKED | Ngoài phạm vi đổi công thức. Giữ nguyên trạng thái khi chưa xử lý phần giao nhau. |

## Ma trận Adaptive

| Ca | Trạng thái | Kết quả |
| --- | --- | --- |
| MM-ADV-01 | PASS | Fixed không đổi trên phép so sánh 57 ứng viên và snapshot 9 biên. |
| MM-ADV-02 / 03 | PASS | Có 28 ngày hoàn chỉnh, tổng 140 chia 28 cho ADS=5. Mẫu số gồm ngày bán 0. SKU không bán cho ADS=0 trong cùng cửa sổ đủ dữ liệu. |
| MM-ADV-04 / 05 | PASS | Ngày không đủ bằng chứng giữ thiếu. 0 hoặc 22/28 dùng Fixed và lý do. 23/28 đủ ngưỡng thử khi cấu hình hợp lệ. Thiếu xác nhận SS cũng dùng Fixed. |
| MM-ADV-06 | PASS | POS lịch sử 28 đơn vị và ngày hiện tại không đi vào tổng ADS. Dòng trả hàng âm bị từ chối theo POS hiện hành, chưa có quy trình hoàn hàng dùng cho ADS. |
| MM-ADV-07 / 08 / 09 | PASS | So sánh theo ĐVT ở F=8, 12, 15, 16 và F âm. ADS cao không đẩy s/S vượt Max. |
| MM-ADV-10 / 11 / 12 | PASS | Move trong kỳ góp I/O. Move ngoài kỳ được cảnh báo và move hủy bị loại. ETA quá hạn hoặc thiếu không góp I. Có thiếu trước ETA mặc dù forecast cuối kỳ dương và có cảnh báo dư khi chuyến muộn về. ETA thiếu được mô phỏng ở adapter vì native thường bắt buộc ngày move. |
| MM-ADV-13 / 14 / 15 | PASS | Hàng cận hạn còn đủ điều kiện vẫn góp E. Hết hạn bị loại. Kiểm thử giữ vật lý, cách ly theo vị trí và Date Check dùng chung engine đã chạy hồi quy. Move done và việc lưu NVT/STOR chuyển I sang E đúng lần. |
| MM-ADV-16 / 17 / 18 / 19 | PASS | Bội 6 cho 24 khi đủ nguồn, 18 khi DW còn 20, và 0 khi DW còn 5. Không vượt Max, không phá bội. |
| MM-ADV-20 / 21 | PASS | Gợi ý giảm sau duyệt làm chặn đặt mà giữ nguyên lượng duyệt. Hai kết nối tranh đặt chỉ tạo một bộ chứng từ. |
| MM-ADV-22 | PASS | Nhân viên bị backend từ chối sửa cấu hình. Cửa hàng trưởng thấy các trường cài đặt. Chu kỳ âm, SS âm và P không phù hợp ĐVT bị chặn. |
| MM-ADV-23 | PASS | P=0,25 và A=1,2 cho giới hạn 1,00. Kiểm API write với P=0,123 trên ĐVT rounding 0,01 và kiểm lượng sai bội. |
| MM-ADV-24 | PASS | Backend và Chrome đã kiểm 50/100 SKU cùng phân trang/tìm kiếm và drawer. |

## Ví dụ nghiệm thu

Cùng `Min=10, Max=40, E=8, I=O=0, ADS=5, L=2, C=3, SS=5, P=6`. Adaptive có `F=8, H=5, s=15, S=30, Qraw=22, Qpack=24`.

| Ca | A | Qcap | Q | Unmet | F + Q |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fixed | 100 | — | 32 | — | 40 |
| Adaptive đủ nguồn | 100 | 30 | 24 | 0 | 32 |
| Adaptive thiếu nguồn | 20 | 18 | 18 | 4 | 26 |
| Adaptive thiếu một bội | 5 | 0 | 0 | 22 | 8 |

Ở F=12, Fixed cho 0, Adaptive cho 18. Ở F=15, hai chế độ cho 0 với bộ tham số này.

## Hiệu năng và preview

| Hạng mục | 50 SKU | 100 SKU |
| --- | ---: | ---: |
| Tính danh sách ứng viên trong ORM fixture | 0,066 s | 0,090 s |
| Sinh DX fixture trên preview, gồm tạo phiếu và ghi lịch sử hệ thống trước thao tác gửi | 0,932 s | 0,454 s |

Các số đo là từng lần đo trong fixture, khác trạng thái cache. Không dùng để suy ra tốc độ môi trường chính.

- [DX-020 so sánh Fixed/Adaptive](http://127.0.0.1:18260/odoo/action-475/50) có đủ nguồn, thiếu nguồn và thiếu một bội. [DX-021 fallback](http://127.0.0.1:18260/odoo/action-475/51) dùng kết quả runtime thiếu độ phủ.
- [DX-022 50 SKU](http://127.0.0.1:18260/odoo/action-475/52) · [DX-023 100 SKU](http://127.0.0.1:18260/odoo/action-475/53). Chọn tab Sản phẩm và mở Căn cứ bổ sung.
- Độ phủ đầy đủ trong DX-020 và bảng 50/100 là fixture có chứng cứ ngày giả lập trong giao dịch tạo phiếu. Các snapshot dùng engine thật, số liệu bán của DX-020 từ POS đã xuất kho. Runtime của preview không nạp override độ phủ. DX mẫu để duyệt số liệu, ca đặt thật đã chạy trên bản sao kiểm thử riêng.
- Dùng tài khoản NVT và Cửa hàng trưởng đã cấp cho các môi trường GS25 trước đó. Mật khẩu tiếp tục dùng thông tin nghiệm thu đã cấp. [Báo cáo triển khai](GS25_MINMAX_ADAPTIVE_IMPLEMENTATION_20261218.md)


## Ảnh và log cục bộ

| Màn hình | 1366×768 | 1920×1080 |
| --- | --- | --- |
| Fixed | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-fixed-1366.png) | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-fixed-1920.png) |
| Adaptive | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-adapt-1366.png) | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-adapt-1920.png) |
| DW còn 20 | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-limit-1366.png) | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-limit-1920.png) |
| DW thiếu một bội | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-nopack-1366.png) | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-nopack-1920.png) |
| Fallback | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-fallback-1366.png) | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-fallback-1920.png) |
| Bảng 50 SKU | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-bulk-sku50-1366.png) | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-bulk-sku50-1920.png) |
| Bảng 100 SKU | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-bulk-sku100-1366.png) | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-bulk-sku100-1920.png) |
| Cấu hình Cửa hàng trưởng | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-bulk-manager-settings-1366.png) | [Ảnh](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/minmax-bulk-manager-settings-1920.png) |

[Hồi quy 214 ca](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/regression-final.log) · [Biên Fixed](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/fixed-boundary.json) · [Fixed trước](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/fixed-before.json) · [Fixed sau](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/fixed-after.json) · [Race và lượng tồn sau lưu kho](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/race-roles.json) · [Log Chrome](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/chrome.json) · [Log Chrome bảng 50/100](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/chrome-bulk.json) · [Thời gian tạo DX](C:/Users/PC/AppData/Local/Temp/gs25-minmax-adaptive-evidence/bulk-setup.json)
