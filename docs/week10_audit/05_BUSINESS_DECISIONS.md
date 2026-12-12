# Quyết định nghiệp vụ tuần 10

| Trạng thái | Ý nghĩa |
| --- | --- |
| APPROVED DESIGN | Quyết định được chủ dự án chốt trong W10-CONSOLIDATE. |
| IMPLEMENTED / TESTED ISOLATED | Đã có source / đã có bằng chứng kiểm thử trên môi trường cách ly cho phạm vi ghi rõ. |
| PARTIAL / PENDING / BLOCKED | Đã có một phần / chờ triển khai hoặc xác minh / còn điều kiện bắt buộc chưa có. |
| DEPLOYED DEV / ACCEPTED DEV | Đã triển khai bản tương ứng lên DEV / đã được nghiệm thu trên DEV. |
| DEFERRED / PENDING_SOURCE | Hoãn khỏi phạm vi tuần 10 / thiếu tài liệu gốc để đối chiếu. |

Mỗi mục dưới đây ghi lại thiết kế đã duyệt. Trạng thái triển khai và bằng chứng áp dụng theo phạm vi ghi trong từng mục và [backlog](06_IMPROVEMENT_BACKLOG.md). Các phiên bản tuần 10 đang chờ triển khai và nghiệm thu DEV.

## RP-01 · POS lịch sử và POS cập nhật tồn

**APPROVED DESIGN · TESTED ISOLATED (W10-RP01)**

- Giữ module POS CSV. Người nhập phải chọn mục đích, không có giá trị mặc định.
- POS lịch sử đã phản ánh trong tồn được nhập, kiểm tra, chống trùng, xác nhận và báo cáo. Không tạo picking, giảm tồn hoặc kích hoạt đặt bổ sung.
- POS cập nhật tồn tiếp tục nghiệp vụ hiện tại. Chống trùng giữa hai mục đích, khóa mục đích sau xác nhận và kiểm tra trên backend, kể cả RPC.
- POS-007/008 là lịch sử, không được trừ tồn lần nữa. Giữ chứng từ và lịch sử đã hoàn thành. W10-INIT không chuyển trạng thái hoặc mục đích của batch cũ.
- Báo cáo dùng dòng hợp lệ đã xác nhận, phân biệt lịch sử với dữ liệu đã cập nhật tồn. Giá mô phỏng không dùng để phân tích doanh thu.

**IMPLEMENTED trên source · Chưa triển khai DEV.** Phiếu mới không có mục đích mặc định. Phiếu đã kiểm tra và đã phân loại phải đặt lại Nháp để đổi mục đích. Phiếu cũ đã kiểm tra nhưng chưa phân loại được chọn mục đích lần đầu. Sau khi xác nhận, khóa mục đích và nội dung.

- Xác nhận lịch sử đặt trạng thái riêng, ghi người và thời điểm xác nhận, không tạo chứng từ kho. Báo cáo sản lượng chỉ lấy dòng hợp lệ đã xác nhận của cả hai luồng. Nhu cầu bổ sung vẫn dùng dữ liệu đã ghi tồn như trước.
- Migration nhận diện phiếu đã cập nhật tồn qua trạng thái và phiếu xuất bán thực tế. Khi triển khai DEV được phê duyệt, kiểm tra POS-007/008 đang chờ phân loại, chọn **Dữ liệu lịch sử – Đã phản ánh trong tồn kho**, đối chiếu mã và mốc 169/207, 173/196, rồi chọn **Xác nhận dữ liệu lịch sử**. Thực hiện trước khi mở lại thao tác POS cho người dùng.

## RP-02 · Tồn đủ điều kiện và nhu cầu đặt bổ sung

**APPROVED DESIGN · TESTED ISOLATED (W10-CORE01)**

- Giữ Inventory và Min–Max chuẩn Odoo. Bổ sung nhu cầu GS25 theo tồn đủ điều kiện bán và dự báo hợp lệ.
- Loại hàng hết hạn, lượng đã duyệt loại bỏ, hàng bị giữ hoặc không đạt và hàng thiếu HSD bắt buộc. Hàng cách ly nằm ngoài tồn bán. Mỗi lượng hàng thuộc nhiều điều kiện chỉ trừ một lần.
- Hàng gần hết hạn, ưu tiên bán và đang theo dõi vẫn hợp lệ khi còn đủ điều kiện bán.
- Hiển thị riêng tồn vật lý, tồn hợp lệ, tồn khả dụng, dự báo hợp lệ, nhu cầu thực tế và khả năng cung ứng DW.
- Kiểm incoming, outgoing, reservation và DX đang mở để tránh tính trùng. Tái kiểm trước đặt. Giữ nhu cầu NVT độc lập với sức cung ứng DW, trình bày riêng nhu cầu, lượng khả dụng và lượng thiếu. Không tự Scrap hoặc ghi quant.
- RP, RC và DC dùng chung nguyên tắc đủ điều kiện. CORE01 đang dùng chung ở RP và RC, có đọc quyết định loại bỏ hiện tại của DC. Tích hợp theo vị trí cách ly mới của DC thuộc W10-DC và dùng lại CORE01, kèm hồi quy.

**IMPLEMENTED trên source · Chưa triển khai DEV.** NVT tính theo cây vị trí Tồn kho cùng công ty. Dự báo `F = S + I − O`, trong đó `S` lấy tồn đủ điều kiện trước giữ chỗ, `I` lấy dịch chuyển đang thực hiện vào phạm vi bán và `O` lấy cam kết xuất từ phạm vi đó. Giữ chỗ của dịch chuyển đã phản ánh trong `O` không trừ lại từ `S`. Nhu cầu bằng Max − F khi F dưới Min, theo đơn vị tồn của sản phẩm.

- DX đang mở tiếp tục chặn đề xuất lặp. Với DX đã đặt, trước khi có NVT/STOR sử dụng lượng NVT/IN dự kiến. Sau khi xác nhận kiểm đếm, giới hạn theo lượng thực nhận đúng hàng. Sau QC, giới hạn theo lượng đạt có căn cứ xuất. Khi đã có NVT/STOR, dự báo lấy chứng từ vào vùng bán. Khi hoàn tất, số lượng chuyển sang tồn thực tế.
- DW giữ hàng theo lô FEFO đủ điều kiện khi quản lý đặt hàng, xét giữ chỗ và ngưỡng HSD tiếp nhận. Nhu cầu NVT, khả năng cung ứng DW và phần thiếu nguồn hiển thị riêng. Tiến độ bàn giao và các kiểm tra lại tại lúc xuất DW thuộc RP-03.
- Date Check hiện có số lượng và lô đã duyệt loại bỏ, chưa có vị trí ở thời điểm duyệt. Phân bổ giữ theo thứ tự vị trí và quant ổn định trong NVT, một lần cho cả kho. Loại trừ đã xác định trên cùng nguồn được tính trước. Các hồ sơ độc lập không có liên kết chứng minh cùng đơn vị vật lý được xử lý thận trọng.

## RP-03 · Soạn và xuất hàng tại DW

**APPROVED DESIGN · TESTED ISOLATED (W10-RP02)**

- Tận dụng DW/OUT. Ghi nhận tiếp nhận yêu cầu, người thực hiện, thời điểm và bàn giao vận chuyển Samsung SDS.
- Chọn hàng theo FEFO và ngưỡng HSD tiếp nhận. Kiểm sản phẩm, lượng, lô, HSD, bao bì và đóng gói trước xuất.
- Tách lượng đặt, thực xuất và thực nhận. Không tạo vai trò quản lý DW mới, module vận tải hoặc tích hợp API vận tải.
- Ghi người chuẩn bị, người bàn giao, thời điểm và thông tin chuyến hoặc minh chứng phù hợp. Phân biệt thiếu cung ứng với sai lệch theo chuyến. Samsung SDS chỉ là đơn vị vận chuyển. Quản trị nội bộ DW nằm ngoài phạm vi.

CORE01 kiểm và giữ nguồn lúc đặt. W10-RP02 bổ sung tiến độ ngay trên DW/OUT, checklist thực tế, soạn lại theo FEFO, kiểm lại dữ liệu dưới khóa lúc xuất, và ghi bàn giao Samsung SDS cùng chứng từ chuẩn. Phần chưa giao tiếp tục bằng backorder; NVT xử lý phần thực giao bằng phiếu nhận riêng. Chuyến giao bù hồ sơ SL giữ workflow riêng của Receiving.

## RC-01 · Đối soát sai lệch số lượng

**APPROVED DESIGN · PARTIAL (W10-RC01)**

- Hàng đạt, hàng không đạt và sai lệch số lượng đi các nhánh song song. Hàng đạt không chờ toàn bộ ngoại lệ mới được nhập kho.
- Phân biệt thiếu do DW thực xuất thiếu, thất thoát vận chuyển, kiểm đếm sai và chưa rõ nguyên nhân.
- Nghĩa vụ gốc và giao bù độc lập. Giao bù không tự đóng hồ sơ.
- Xử lý bằng chứng từ phù hợp khi có căn cứ và thẩm quyền. Không sửa chứng từ done, quant hoặc tạo chứng từ giả.
- Giữ SL-00001 để xác minh. Không tự đóng hoặc xử lý.
- NVT ghi sai lệch, DW xác minh và phản hồi, quản lý NVT thống nhất và theo dõi kết quả. Ưu tiên chứng từ Inventory chuẩn và thẩm quyền đang có, không thêm cấp Admin bắt buộc hay nhóm quản lý DW riêng. Trách nhiệm vận chuyển và bồi thường tài chính nằm ngoài phạm vi.
- Đóng hồ sơ sau khi chứng từ hợp lệ và các nghĩa vụ đã hoàn thành. Hồ sơ tiếp tục mở khi nguyên nhân chưa xác minh, thiếu chứng từ hợp lệ hoặc chưa xác định được thẩm quyền.

**IMPLEMENTED MỘT PHẦN trên source, DEV chưa triển khai.** Số lượng đặt và phần DX chưa bàn giao có phạm vi theo DX/sản phẩm. Số lượng xuất theo chứng từ và sai lệch thực đếm có phạm vi theo chuyến. Phần chưa bàn giao không sinh bản sao nghĩa vụ thiếu tại từng chuyến. Phương án giao bù có sổ tiến độ riêng và không bù trừ nghĩa vụ trung chuyển gốc.

- DW ghi nguyên nhân theo chứng từ và đính biên bản để xác minh sai sót đếm, chứng từ ghi thừa hoặc thất thoát. Nguyên nhân chưa rõ vẫn giữ hồ sơ mở. Xác minh nguyên nhân chưa phải thao tác ghi sổ.
- Nếu xác minh sai sót kiểm đếm khi chưa ghi sổ, quản lý được mở phiên bản mới khi toàn bộ dòng sai lệch hiện hành có phương án đếm lại đã thống nhất. Phiên bản cũ và biên bản được giữ. Nếu vẫn còn chênh lệch, cùng hồ sơ quay lại bổ sung và xác minh. Nếu đã khớp, chỉ đóng sau khi QC và nhập/lưu kho hoàn tất.
- **W10-RC01B – Xuất ghi thừa:** Sau khi NVT ghi sổ phần thực nhận và quản lý NVT thống nhất phương án, nhân viên DW có quyền kho hiện hành đính kèm biên bản xác minh hàng vẫn ở DW. Chứng từ chuẩn Odoo hiệu chỉnh từ trung chuyển về vị trí xuất gốc và liên kết DW/OUT. Hồ sơ ghi nhận tiến độ dựa trên chứng từ hoàn tất.
- **BLOCKED – Thất thoát vận chuyển:** Thiếu vị trí tổn thất và thẩm quyền ghi giảm áp dụng cho tồn trung chuyển. Giữ nguyên tồn trung chuyển và nghĩa vụ. Trường hợp chưa xác định nguyên nhân tiếp tục mở hồ sơ, phần hàng đạt vẫn được xử lý theo RC01.

**PENDING:** Nguyên nhân và cách xử lý thực tế của SL-00001 chờ xác minh nghiệp vụ.

## RC-02 · Kiểm đếm và chứng cứ

**APPROVED DESIGN · TESTED ISOLATED (W10-RC02)**

- NV chủ động đếm, phân biệt chưa đếm với nhận 0, có tìm/lọc, lưu nháp, kiểm đếm lại và lịch sử.
- Một hồ sơ SL tổng hợp mỗi chuyến. Không bắt buộc video với chuyến không sai lệch. Video bắt buộc khi gửi SL, cho phép lưu nháp trước khi bổ sung.
- Tái sử dụng chứng cứ đã đính kèm, kiểm soát truy cập, không áp dụng hồi tố cho hồ sơ lịch sử đã hoàn tất. Không dựng lại hoặc tạo chứng cứ giả.
- Kiểm đếm trực tiếp với tìm kiếm/lọc, tự tính chênh lệch và hỗ trợ lô. Khảo sát máy quét dạng bàn phím khi phù hợp. Camera và AI nằm ngoài phạm vi.

W10-RC02 bổ sung chỉnh tại dòng, tiến độ và tìm kiếm theo tên, mã, barcode hoặc lô. Quét theo kiểu bàn phím chỉ tìm dòng. Video MP4/MOV/WebM được kiểm tại backend trước khi cấp mã hoặc gửi SL. Video đúng chuyến dùng chung attachment với hồ sơ, lưu ID theo lần gửi. Quyền đọc theo phiếu trước khi gửi và theo hồ sơ sau khi gửi. Hồ sơ hoàn tất cũ giữ nguyên.

## RC-03 · Kiểm tra chất lượng

**APPROVED DESIGN · TESTED ISOLATED (W10-RC02)**

- NV kiểm thực tế. Hệ thống hỗ trợ đối chiếu và cảnh báo HSD, lô, số lượng. Không mặc định đánh dấu đạt.
- Có thể xác nhận cả dòng đạt sau kiểm thực tế và kiểm backend. Phân loại đạt, không đạt, chờ xác minh trong cùng lô. Tổng QC phải khớp thực nhận, tiêu chí chung của lô như hết hạn áp dụng cho toàn lượng liên quan.
- Dùng ngưỡng HSD hiện có, lý do/ghi chú/chứng cứ theo ngoại lệ. Không bắt video riêng cho QC. Kế thừa dữ liệu sang KĐ và không ghi trùng lượng giữa ngoại lệ.
- Kiểm bao bì, lô, HSD và số lượng theo từng sản phẩm hoặc danh mục. Nhiều lô và nguyên nhân đi cùng số lượng tương ứng. Tận dụng Receiving hiện có, không tạo module Quality riêng.

W10-RC02 nhập riêng ba lượng trên một dòng QC theo lô và lưu lượng theo nguyên nhân. Tiêu chí HSD áp toàn lô. Lô không rõ căn cứ vẫn cần xác minh; có thể ghi nhận phần đạt và phần cách ly có căn cứ cùng lúc. Lượng chờ xác minh được giữ theo dõi riêng, chưa ghi tăng tồn nếu chưa đủ căn cứ. QC lịch sử giữ phân loại cũ.

## RC-04 · Xử lý ngoại lệ và cách ly

**APPROVED DESIGN · TESTED ISOLATED (phạm vi RC01)**

- Giữ khu hàng không đạt và hàng chờ xác minh, cả hai ngoài tồn đủ điều kiện bán.
- Hỗ trợ trả DW, giao bù, đổi hàng, loại bỏ, kiểm tra lại và giải phóng theo căn cứ. Theo dõi lượng cần, đã xử lý và còn lại, chống xử lý trùng.
- Chỉ giải phóng sau xác minh và QC phù hợp. NV chủ động cách ly, kiểm lại, chuẩn bị và bàn giao vật lý. QL kiểm soát phương án và xác nhận chứng từ trả ngoại lệ, loại bỏ và giải phóng.
- Giữ tác nghiệp nhập kho thường lệ của NV.
- Hàng cách ly nằm ngoài nguồn bán, đặt bổ sung và lên kệ. Giữ chứng từ Inventory chuẩn và lượng còn lại cho từng phương án, không ghi quant trực tiếp.

**IMPLEMENTED trên source cho nhánh đã có chứng từ và thẩm quyền.** Người phụ trách chuẩn bị trả hoặc ghi kết quả kiểm tra lại. Quản lý xác nhận trả, tiêu hủy hoặc giải phóng; tiêu hủy và giải phóng tiếp tục áp dụng thẩm quyền đã cấu hình. DW thực hiện chứng từ giao bù/thay thế và không tự thống nhất phản hồi. Lượng chưa xác minh được nguồn chỉ ghi nhận giữ vật lý. Kiểm tra lại hoặc trao đổi thông tin không ghi nhận xuất kho.

Ma trận mục tiêu đã duyệt tại SEC-02/04. Quyền hiện hành theo cấu hình phê duyệt/thực hiện tiếp tục được giữ, thay đổi quyền tổng thể chờ W10-SEC.

## RC-05 · Bổ sung trên kệ

**APPROVED DESIGN · TESTED ISOLATED (W10-CORE01)**

- Giữ vị trí lưu trữ, kệ và Min/Target. Tính nhu cầu từ tồn đủ điều kiện trên kệ, tính lượng đang chuyển và giữ chỗ đúng một lần.
- Nguồn lưu trữ phải đủ điều kiện, chọn lô FEFO. Hiển thị tồn vật lý, tồn hợp lệ, nhu cầu, lượng có thể chuyển và phần thiếu nguồn.
- NV được lập và xác nhận phiếu hợp lệ thông thường, không đợi QL duyệt từng lần. Không tự tạo điều chuyển, không mở POG hay tối ưu sức chứa.
- NV xem trước đề xuất chuyển. Quản lý duy trì định mức và tham chiếu vị trí. Phạm vi này không tự động loại bỏ hàng.

**IMPLEMENTED trên source · Chưa triển khai DEV.** Tồn hiệu dụng kệ bằng tồn kệ đủ điều kiện cộng lượng chuyển đến đã giữ đúng nguồn hợp lệ và trừ cam kết rời kệ đủ điều kiện. Nguồn lưu trữ áp dụng FEFO và ngưỡng HSD đang cấu hình. Các bước xem trước, giữ hàng và xác nhận đọc lại dữ liệu theo cơ chế khóa hiện hành.

## DC-01 · Lịch kiểm tra và thông báo

**W10-DC · Triển khai trên nhánh feature.** Lịch theo người phụ trách và phạm vi, theo dõi bằng danh sách và Calendar. Lượt kiểm bình thường lưu riêng. Cron hiện có nhắc lịch, cảnh báo HSD và nhắc kiểm tra lại theo từng loại công việc.

**APPROVED DESIGN · PARTIAL ở baseline.** Cảnh báo HSD và nhắc kiểm tra lại đã có. Tách riêng lịch định kỳ, cảnh báo tự động và lịch kiểm tra lại. Quản lý cấu hình lịch, phạm vi và người phụ trách. Nhân viên vẫn kiểm ngoài lịch, có thể ghi kết quả bình thường và tiến độ. Không sinh hàng loạt phiếu DC khi đến lịch. OdooBot gửi đúng người phụ trách và vai trò có quyền mở hồ sơ, loại trùng và không gửi DW. Lịch định kỳ, dữ liệu lượt kiểm và chính sách người nhận mới thuộc W10-DC.

## DC-02 · Kiểm đếm và sai lệch tồn

**W10-DC · Triển khai trên nhánh feature.** Snapshot lưu cả lô theo vị trí tồn bán và giữ từng phiên bản kiểm đếm. Quản lý đối chiếu từng chênh lệch với stock move hoàn tất từ chứng từ Inventory.

**APPROVED DESIGN · PARTIAL ở baseline.** Giữ một phiếu cho một sản phẩm/lô và kiểm lại tồn khả dụng khi xử lý. Mở rộng kiểm toàn bộ lô trong tồn bán NVT, snapshot hệ thống và thực tế theo vị trí. Tách lượng kiểm khỏi lượng xử lý; phát hiện lệch tổng lượng hoặc lệch vị trí. Kiểm đếm lại lưu phiên bản và nguyên mã. Điều chỉnh qua nghiệp vụ Inventory hợp lệ và người có thẩm quyền, không chỉnh quant trực tiếp hoặc dùng Scrap để hợp thức hóa lệch đếm.

## DC-03 · Quyết định phương án

**W10-DC · Triển khai trên nhánh feature.** Quyết định và số lượng cuối lưu riêng với đề xuất. Nhân viên phụ trách nhận liên kết khi duyệt.

**APPROVED DESIGN · PARTIAL ở baseline.** Giữ ưu tiên bán, tiếp tục theo dõi và loại bỏ; hàng hết hạn không được ưu tiên bán hoặc quay lại tồn bán. Nhân viên có thể gửi mà chưa đề xuất. Quản lý quyết định trực tiếp phương án cuối, giữ dữ liệu kiểm và đề xuất ban đầu, ghi lý do nếu thay đổi, không trả phiếu chỉ để nhân viên đổi phương án. Duyệt loại bỏ do con người thực hiện. Gửi thông báo cho nhân viên khi duyệt. Kiểm lại điều kiện gửi/duyệt, phân tách trường và người nhận trong W10-DC.

## DC-04 · Cách ly và xử lý thực tế

**W10-DC · Triển khai trên nhánh feature.** Báo cáo cách ly vật lý và xác nhận ghi sổ là hai mốc riêng. Điều chuyển, giải phóng và Scrap dùng chứng từ chuẩn, số lượng theo tài liệu thực tế và tồn khả dụng.

**APPROVED DESIGN · PARTIAL ở baseline.** Scrap chuẩn đã có. Thiết kế mới dùng vị trí cách ly chung với Receiving cho hàng hết hạn hoặc cần xác minh; nhân viên chủ động đưa hàng đi, có chứng từ điều chuyển hợp lệ và tách lượng giữ vật lý khỏi lượng ghi sổ. Nếu lệch, không tạo tồn giả. Quản lý quyết định, nhân viên thực hiện và báo cáo. Quản lý xác nhận Scrap hoặc giải phóng hợp lệ. Chỉ đánh dấu hoàn thành khi đạt đủ điều kiện; lưu nguồn RC/DC, chống xử lý trùng lượng. Hồi quy CORE01 sau khi có cách ly và kiểm đếm theo vị trí.

## DC-05 · Báo cáo và liên thông

**W10-DC · Triển khai trên nhánh feature.** Bổ sung thông tin cho ba báo cáo hiện có, liên kết nguồn DC vào báo cáo cách ly chung và loại trừ lượng đang giữ đúng vị trí bán trong CORE01.

**APPROVED DESIGN · PARTIAL ở baseline.** Giữ ba báo cáo hiện có. Bổ sung tách tồn bán và cách ly, phương án đề xuất/cuối cùng, lượng đã xử lý/còn lại, lịch kiểm tra lại và người phụ trách. Dùng nguồn báo cáo cách ly của Receiving, nhận diện nguồn nghiệp vụ và dùng lại CORE01 thay vì tạo tồn hay công thức riêng. Giao diện báo cáo theo UX-RPT-04.

## UX-STD · Quy chuẩn giao diện nghiệp vụ

**APPROVED DESIGN · PARTIAL.** Việt hóa nhãn, dùng giao diện chuẩn Odoo, ít tầng menu và wizard khi có thể. Tự điền dữ liệu sẵn có. Nút và bước tiếp theo bám vai trò/trạng thái; chỉ bắt lý do tại mốc cần truy vết. Cảnh báo nêu vấn đề và cách tiếp tục. Hỗ trợ tìm/lọc/chọn nhiều khi phù hợp. Cột sản phẩm, mã hàng, lô và lượng dễ đọc, ẩn tên kỹ thuật. Ưu tiên desktop và kiểm soát tràn bảng ở màn hình nhỏ. Danh sách công việc dùng lại action/filter theo vai trò. Chrome kiểm bằng tài khoản nghiệp vụ, song song với quyền backend. UI đã có từ các đợt trước là baseline; W10-UX chỉ xử lý khoảng trống còn lại.

W10-UX đạt **TESTED ISOLATED** trong phạm vi màn hình đã kiểm. Closeout đã kiểm tài khoản `vi_VN`, bàn phím trong wizard và ba độ rộng. UX-STD tổng thể giữ **PARTIAL**. Xác minh khôi phục focus sau khi đóng wizard trên Chrome có cửa sổ thuộc nghiệm thu DEV. [Kết quả kiểm thử](11_TESTING_RESULTS.md#w10-ux-closeout)

## UX-RPT-01 · Quy chuẩn báo cáo

**APPROVED DESIGN · PENDING.** Mỗi Add-on có một Dashboard Tổng quan. Tận dụng List/Pivot/Graph chuẩn, ưu tiên OWL và ORM/RPC nội bộ. Custom controller và API ngoài nằm ngoài phạm vi. Dùng màu Odoo `#714B67`; xanh lá hợp lệ/hoàn thành, vàng chờ, đỏ lỗi/hết hạn, xanh dương đang xử lý và xám nháp/hủy, kèm nhãn trạng thái. Ngày DD/MM/YYYY. Lọc và mở chi tiết theo quyền. Tách KPI snapshot và KPI theo kỳ. Kiểm UoM trước tổng hợp, dùng công thức backend và dữ liệu thật trong phạm vi, kiểm thư viện biểu đồ với Odoo 19.

## UX-RPT-02 · Replenishment

**APPROVED DESIGN · PENDING dashboard, có báo cáo nguồn.** Dashboard gồm Tổng quan, Nhu cầu và Cung ứng. Báo cáo chi tiết gồm Phân tích bán hàng, Nhu cầu đặt bổ sung, Phân tích đề xuất đặt bổ sung và Theo dõi tiến độ cung ứng. Hiển thị POS hợp lệ, nhu cầu, tồn đủ điều kiện, sức cung ứng DW, phần thiếu; lượng đề xuất, duyệt, đặt, bàn giao và thực nhận. Dùng W10-RP01, CORE01 và dữ liệu bàn giao W10-RP02.

## UX-RPT-03 · Receiving

**APPROVED DESIGN · PENDING dashboard, có báo cáo nguồn.** Bốn tab Tiếp nhận hàng, Chất lượng hàng nhập, Xử lý ngoại lệ và Bổ sung lên kệ. Tám báo cáo chi tiết gồm Tiến độ tiếp nhận hàng, Phân tích sai lệch số lượng, Kết quả kiểm tra chất lượng, Phân tích tỷ lệ đạt chất lượng, Tiến độ và thời hạn xử lý, Theo dõi hàng cách ly, Nhu cầu bổ sung lên kệ và Lịch sử bổ sung lên kệ. Giữ thuật ngữ Ngoại lệ. Đổi tên hiển thị trong phạm vi đã duyệt, giữ XML ID, model, field, mã SL/KĐ và liên kết. Thời hạn phản hồi/xử lý là cấu hình mô phỏng.

## UX-RPT-04 · Date Check

**APPROVED DESIGN · PENDING dashboard, có ba báo cáo nguồn.** Bốn tab Hạn sử dụng, Xử lý hàng hóa, Lịch kiểm tra và Hàng cách ly. Giữ tên Tình trạng hạn sử dụng, Kết quả xử lý hàng hóa và Theo dõi kiểm tra lại. Dùng Calendar chuẩn nếu phù hợp. Theo dõi ngày còn lại, vị trí, trạng thái HSD, tiến độ, lịch định kỳ/kiểm tra lại và hàng cách ly. Dùng chung dữ liệu cách ly với Receiving và nhận diện nguồn.

**W10-REPORT · IMPLEMENTED SOURCE.** UX-RPT-01–04 đã có ba dashboard và các lối vào báo cáo chi tiết. Nguồn, vai trò và giới hạn của từng KPI được ghi trong nhật ký W10-REPORT. Nghiệm thu DEV vẫn chờ phê duyệt triển khai. [Nhật ký](10_IMPLEMENTATION_LOG.md#12122026--w10-report)

## SEC-01 · Replenishment

**W10-SEC · Source.** POS và dòng dữ liệu dành cho quản lý NVT. Người lập đề xuất vẫn dùng số bán tổng hợp theo công ty và kho NVT. Kho tổng chỉ đọc DX đã đặt và dòng liên quan.

**APPROVED DESIGN · PENDING ma trận tuần 10.** NV NVT xem dữ liệu cần dùng, kiểm nhu cầu và lập/chỉnh/gửi đề xuất trong phạm vi. Quản lý import, kiểm và xác nhận POS; duyệt, trả, từ chối, điều chỉnh, xác nhận đặt hàng và cấu hình Min/Max. DW nhận yêu cầu, chuẩn bị, xuất và bàn giao trong phạm vi DW; giới hạn dữ liệu bán hàng và báo cáo nội bộ NVT. Tái sử dụng nhóm hiện có.

## SEC-02 · Receiving

**W10-SEC · Source.** Ưu tiên phạm vi DW trên hồ sơ và lịch sử khi có nhóm kiêm nhiệm. DW chỉ mở hồ sơ đã chuyển. Chốt vai trò tại nghiệp vụ tiếp nhận, QC và quyết định phương án vẫn thực thi phía máy chủ.

**APPROVED DESIGN · PARTIAL qua RC01, PENDING ma trận tổng thể.** NV tiếp nhận, đếm, QC, ghi minh chứng, nhập/lưu hàng đạt, lập SL/KĐ, cách ly và thực hiện phương án được giao; tự lập và xác nhận bổ sung kệ hợp lệ. Quản lý xác nhận hồ sơ, chuyển DW, thống nhất phương án, xác nhận trả/Scrap/giải phóng và đóng hồ sơ. DW nhận hồ sơ đã chuyển, phản hồi, giao bù/thay thế và nhận trả; không sửa đếm/QC NVT. Xóa nháp, hủy hồ sơ hoặc chứng từ có điều kiện và giữ lịch sử/nghĩa vụ. Hai nhánh FIX-02 không thêm cấp phê duyệt Admin bắt buộc.

## SEC-03 · Date Check

**W10-SEC · Source.** Loại DW khỏi hồ sơ, lịch, dòng kiểm đếm, wizard, điểm mở báo cáo và dữ liệu trao đổi. Lịch sử tác giả trước đây được giữ nguyên.

**APPROVED DESIGN · PENDING ma trận tuần 10.** NV kiểm HSD, đếm, ghi lệch, lập, đề xuất, gửi, cách ly, thực hiện và ghi kết quả. Quản lý quyết định phương án, yêu cầu kiểm lại, xác nhận Scrap/giải phóng/điều chỉnh tồn hợp lệ; cấu hình lịch, ngưỡng và xem báo cáo. DW không tham gia DC ở NVT. Khi triển khai chính thức, rà thu Date Check User của Trịnh Điệp và bảo toàn lịch sử.

## SEC-04 · Inventory và dữ liệu dùng chung

**W10-SEC · Source.** Đọc quant, báo cáo tồn, picking và các dòng theo phạm vi. Ghi số đếm tại kho phụ trách, xác nhận kiểm kê NVT bằng quản lý và kiểm kê DW bằng quản trị hệ thống. Chứng từ GS25 có chốt nghiệp vụ riêng và dữ liệu gốc sản phẩm được bảo vệ phía máy chủ.

**APPROVED DESIGN · PENDING ma trận tuần 10.** NVT thao tác tại NVT, DW tại DW; đọc chéo lượng khả dụng hoặc chứng từ liên quan khi cần. Admin quản lý dữ liệu gốc sản phẩm, mã vạch, UoM, phương thức theo dõi và kỹ thuật; quản lý cửa hàng cấu hình nghiệp vụ. NV kiểm kê và ghi lượng đếm, quản lý xác nhận điều chỉnh NVT sau xác minh. Kiểm kê điều chỉnh DW theo thẩm quyền Admin hiện có, độc lập với luồng ngoại lệ Receiving. Ưu tiên Inventory chuẩn, giữ Inventory User cần thiết, kiểm đi vòng qua model chuẩn. Bảo toàn quant và chứng từ Done.

## SEC-05 · Báo cáo, cấu hình và bảo mật

**W10-SEC · Source.** Báo cáo tổng hợp mở theo vai trò. Tệp nghiệp vụ riêng đi qua quyền chứng từ nguồn. Người nhận thông báo của hồ sơ riêng phải có quyền đọc và thuộc công ty của hồ sơ.

**APPROVED DESIGN · PENDING ma trận tuần 10.** NV xem công việc, dữ liệu và lịch sử phục vụ tác nghiệp. Quản lý được xem dashboard, báo cáo tổng hợp và xuất dữ liệu NVT. DW xem/xuất báo cáo tồn DW trong quyền. Admin quản trị hệ thống theo điều kiện nghiệp vụ. Quản lý cấu hình thông số nghiệp vụ; Admin cấu hình kho, route, operation type, Cron, tài khoản và module. OdooBot theo vai trò/phạm vi, có link và chống trùng. Kiểm menu/view, ACL, Record Rules, backend/RPC, wizard, import/export, attachment, chatter và audit cho phép lẫn từ chối.

Ma trận tài khoản là mục tiêu, theo [tài liệu phân quyền](04_SECURITY_INTEGRATION_AUDIT.md). CONSOLIDATE không áp dụng thay đổi lên tài khoản.
