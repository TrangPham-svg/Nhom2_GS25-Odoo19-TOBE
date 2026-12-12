# Quyết định nghiệp vụ tuần 10

| Trạng thái | Ý nghĩa |
| --- | --- |
| APPROVED_DIRECTION | Hướng nghiệp vụ đã thống nhất theo yêu cầu W10-INIT. |
| PENDING_DETAIL | Còn cần xác minh hoặc thiết kế chi tiết trong phạm vi hướng đã thống nhất. |
| PENDING_DECISION | Nhóm chưa chốt nghiệp vụ hoặc vai trò. |

Hướng đã thống nhất không đồng nghĩa với phê duyệt thay đổi code, quyền hoặc dữ liệu trong W10-INIT.

## RP-01 · POS lịch sử và POS cập nhật tồn

**APPROVED_DIRECTION**

- Giữ module POS CSV. Người nhập phải chọn mục đích, không có giá trị mặc định.
- POS lịch sử đã phản ánh trong tồn được nhập, kiểm tra, chống trùng, xác nhận và báo cáo. Không tạo picking, giảm tồn hoặc kích hoạt đặt bổ sung.
- POS cập nhật tồn tiếp tục nghiệp vụ hiện tại. Chống trùng giữa hai mục đích, khóa mục đích sau xác nhận và kiểm tra trên backend, kể cả RPC.
- POS-007/008 là lịch sử, không được trừ tồn lần nữa. Giữ chứng từ và lịch sử đã hoàn thành. W10-INIT không chuyển trạng thái hoặc mục đích của batch cũ.
- Báo cáo phân biệt dữ liệu lịch sử đã xác nhận với dữ liệu đã cập nhật tồn.

**IMPLEMENTED trên source · Chưa triển khai DEV.** Phiếu mới không có mục đích mặc định. Phiếu đã kiểm tra và đã phân loại phải đặt lại Nháp để đổi mục đích. Phiếu cũ đã kiểm tra nhưng chưa phân loại được chọn mục đích lần đầu. Sau khi xác nhận, khóa mục đích và nội dung.

- Xác nhận lịch sử đặt trạng thái riêng, ghi người và thời điểm xác nhận, không tạo chứng từ kho. Báo cáo sản lượng chỉ lấy dòng hợp lệ đã xác nhận của cả hai luồng. Nhu cầu bổ sung vẫn dùng dữ liệu đã ghi tồn như trước.
- Migration nhận diện phiếu đã cập nhật tồn qua trạng thái và phiếu xuất bán thực tế. Khi triển khai DEV được phê duyệt, kiểm tra POS-007/008 đang chờ phân loại, chọn **Dữ liệu lịch sử – Đã phản ánh trong tồn kho**, đối chiếu mã và mốc 169/207, 173/196, rồi chọn **Xác nhận dữ liệu lịch sử**. Thực hiện trước khi mở lại thao tác POS cho người dùng.

## RP-02 · Tồn đủ điều kiện và nhu cầu đặt bổ sung

**APPROVED_DIRECTION**

- Giữ Inventory và Min–Max chuẩn Odoo. Bổ sung nhu cầu GS25 theo tồn đủ điều kiện bán và dự báo hợp lệ.
- Loại hàng hết hạn, lượng đã duyệt loại bỏ, hàng bị giữ hoặc không đạt và hàng thiếu HSD bắt buộc. Hàng cách ly nằm ngoài tồn bán. Mỗi lượng hàng thuộc nhiều điều kiện chỉ trừ một lần.
- Hàng gần hết hạn, ưu tiên bán và đang theo dõi vẫn hợp lệ khi còn đủ điều kiện bán.
- Hiển thị riêng tồn vật lý, tồn hợp lệ, tồn khả dụng, dự báo hợp lệ, nhu cầu thực tế và khả năng cung ứng DW.
- Kiểm incoming, outgoing, reservation và DX đang mở để tránh tính trùng. Tái kiểm trước đặt. Không tự Scrap hoặc ghi quant.

**PENDING_DETAIL** — Xác minh công thức, thời điểm tính HSD/dự báo và ranh giới phụ thuộc giữa Add-on trước khi viết phần dùng chung.

## RP-03 · Soạn và xuất hàng tại DW

**APPROVED_DIRECTION**

- Tận dụng DW/OUT. Ghi nhận tiếp nhận yêu cầu, người thực hiện, thời điểm và bàn giao vận chuyển Samsung SDS.
- Chọn hàng theo FEFO và ngưỡng HSD tiếp nhận. Kiểm sản phẩm, lượng, lô, HSD, bao bì và đóng gói trước xuất.
- Tách lượng đặt, thực xuất và thực nhận. Không tạo vai trò quản lý DW mới, module vận tải hoặc tích hợp API vận tải.

**PENDING_DETAIL** — Xác định cách lưu checklist và sự kiện, dữ liệu bắt buộc lúc chốt xuất, cách xử lý thiếu nguồn hoặc nhiều lô trong cùng chuyến.

## RC-01 · Đối soát sai lệch số lượng

**APPROVED_DIRECTION**

- Hàng đạt, hàng không đạt và sai lệch số lượng đi các nhánh song song. Hàng đạt không chờ toàn bộ ngoại lệ mới được nhập kho.
- Phân biệt thiếu do DW thực xuất thiếu, thất thoát vận chuyển, kiểm đếm sai và chưa rõ nguyên nhân.
- Nghĩa vụ gốc và giao bù độc lập. Giao bù không tự đóng hồ sơ.
- Xử lý bằng chứng từ phù hợp khi có căn cứ và thẩm quyền. Không sửa chứng từ done, quant hoặc tạo chứng từ giả.
- Giữ SL-00001 để xác minh. Không tự đóng hoặc xử lý.

**PENDING_DETAIL** — Chốt điều kiện tất toán, căn cứ bắt buộc và cách liên kết chứng từ theo từng kết luận.

**PENDING_DECISION** — Nguyên nhân và cách xử lý thực tế của SL-00001 chưa được chọn thay người dùng.

## RC-02 · Kiểm đếm và chứng cứ

**APPROVED_DIRECTION**

- NV chủ động đếm, phân biệt chưa đếm với nhận 0, có tìm/lọc, lưu nháp, kiểm đếm lại và lịch sử.
- Một hồ sơ SL tổng hợp mỗi chuyến. Không bắt buộc video với chuyến không sai lệch. Video bắt buộc khi gửi SL, cho phép lưu nháp trước khi bổ sung.
- Tái sử dụng chứng cứ đã đính kèm, kiểm soát truy cập, không áp dụng hồi tố cho hồ sơ lịch sử đã hoàn tất. Không dựng lại hoặc tạo chứng cứ giả.

**PENDING_DETAIL** — Dung lượng và cách lưu/phát video, kiểm tra điều kiện chứng cứ, cách xử lý khi không có video và kiểm quyền đọc trực tiếp.

## RC-03 · Kiểm tra chất lượng

**APPROVED_DIRECTION**

- NV kiểm thực tế. Hệ thống hỗ trợ đối chiếu và cảnh báo HSD, lô, số lượng. Không mặc định đánh dấu đạt.
- Có thể xác nhận cả dòng đạt sau kiểm thực tế và kiểm backend. Phân loại đạt, không đạt, chờ xác minh trong cùng lô. Tổng QC phải khớp thực nhận, tiêu chí chung của lô như hết hạn áp dụng cho toàn lượng liên quan.
- Dùng ngưỡng HSD hiện có, lý do/ghi chú/chứng cứ theo ngoại lệ. Không bắt video riêng cho QC. Kế thừa dữ liệu sang KĐ và không ghi trùng lượng giữa ngoại lệ.

**PENDING_DETAIL** — Chốt mô hình ba nhóm lượng và giao diện xác nhận cả dòng, cách áp tiêu chí chung khi một dòng có nhiều lượng được phân loại.

## RC-04 · Xử lý ngoại lệ và cách ly

**APPROVED_DIRECTION**

- Giữ khu hàng không đạt và hàng chờ xác minh, cả hai ngoài tồn đủ điều kiện bán.
- Hỗ trợ trả DW, giao bù, đổi hàng, loại bỏ, kiểm tra lại và giải phóng theo căn cứ. Theo dõi lượng cần, đã xử lý và còn lại, chống xử lý trùng.
- Chỉ giải phóng sau xác minh và QC phù hợp. NV chủ động cách ly, kiểm lại, chuẩn bị và bàn giao vật lý. QL kiểm soát phương án và xác nhận chứng từ trả ngoại lệ, loại bỏ và giải phóng.
- Giữ tác nghiệp nhập kho thường lệ của NV.

**PENDING_DETAIL** — Chốt chứng từ, kiểm soát lượng và dấu vết cho từng nhánh.

**PENDING_DECISION** — Ma trận quyền toàn hệ thống và yêu cầu tách người duyệt/thực thi chưa chốt.

## RC-05 · Bổ sung trên kệ

**APPROVED_DIRECTION**

- Giữ vị trí lưu trữ, kệ và Min/Target. Tính nhu cầu từ tồn đủ điều kiện trên kệ, tính lượng đang chuyển và giữ chỗ đúng một lần.
- Nguồn lưu trữ phải đủ điều kiện, chọn lô FEFO. Hiển thị tồn vật lý, tồn hợp lệ, nhu cầu, lượng có thể chuyển và phần thiếu nguồn.
- NV được lập và xác nhận phiếu hợp lệ thông thường, không đợi QL duyệt từng lần. Không tự tạo điều chuyển, không mở POG hay tối ưu sức chứa.

**PENDING_DETAIL** — Chốt cách tính tồn hiệu lực đang chuyển và tái kiểm lô tại lúc xác nhận, đồng bộ với RP-02.

## UX-STD · Tiêu chuẩn chung

**APPROVED_DIRECTION** — Việt hóa, hiển thị thao tác theo vai trò và trạng thái, chỉ rõ bước tiếp theo. Giảm form lồng và nhập lặp, chỉ bắt lý do khi cần. Báo lỗi rõ nguyên nhân và hướng xử lý. Hỗ trợ tìm, lọc và thao tác hàng loạt phù hợp, cột dễ đọc, link chứng từ trực tiếp, tiến độ và lượng còn lại. Dùng nhãn nghiệp vụ dễ hiểu. Backend kiểm quyền độc lập với giao diện. Kiểm giao diện theo vai trò thực tế.

## Date Check

**APPROVED_DIRECTION · DC-01** — QL cấu hình lịch kiểm tra HSD định kỳ. NV có thể kiểm bất cứ lúc nào. OdooBot nhắc và cảnh báo đúng người, đúng phạm vi. Không sinh hàng loạt phiếu xử lý chỉ vì tới lịch. Ghi nhận lượt kiểm tra bình thường.

**PENDING_DETAIL · DC-01** — Lịch, cấu hình người nhận, dữ liệu lượt kiểm và chống lặp khi một đợt trùng với kiểm tra chủ động.

**PENDING_DECISION · DC-02–DC-05** — Chưa thống nhất hoàn toàn. Không suy diễn nội dung hoặc đưa vào triển khai.

## Nguyên tắc phân quyền chung

**APPROVED_DIRECTION** — NV chủ động tác nghiệp thường lệ, kiểm kê và ghi nhận số thực tế. QL kiểm soát quyết định và chứng từ ngoại lệ. Khi rà quyền Inventory, phải giữ được chức năng cần thiết.

**PENDING_DETAIL** — Kiểm tra khả năng tận dụng Odoo chuẩn cho kiểm kê và xác nhận điều chỉnh.

**PENDING_DECISION** — QL xác nhận điều chỉnh chênh lệch kiểm kê là hướng đề xuất, cần chốt cùng ma trận chi tiết, phạm vi DW/NVT, vai trò kiêm nhiệm và quyền theo từng chứng từ.
