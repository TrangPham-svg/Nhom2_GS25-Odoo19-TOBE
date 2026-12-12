# Kế hoạch triển khai tuần 10

## Checkpoint đã có

| Đợt | Trạng thái | Căn cứ |
| --- | --- | --- |
| W10-INIT | IMPLEMENTED · tài liệu | Nhánh tuần 10 xuất phát từ baseline tuần 7. |
| W10-RP01 | TESTED ISOLATED | Chống ghi lặp tồn POS lịch sử. |
| W10-CORE01 | TESTED ISOLATED | Dự báo, nguồn DW, kệ và POS cùng đọc điều kiện tồn. |
| W10-RC01 | PARTIAL · TESTED ISOLATED phần đã sửa | Mở lại đếm, giữ nghĩa vụ gốc và phân quyền thực hiện theo hồ sơ. Hai nhánh FIX-02 còn BLOCKED. |

## Thứ tự tiếp theo

| Thứ tự | Gói | Đầu ra và điều kiện bắt đầu |
| ---: | --- | --- |
| 1 | W10-CONSOLIDATE | Checkpoint RC01, đồng bộ thiết kế, mã và bằng chứng trong hồ sơ. |
| 2 | W10-RC01B | Tích hợp chứng từ Inventory chuẩn cho xuất ghi thừa theo nguồn gốc đã xác minh. Giữ nhánh thất thoát mở cho đến khi có vị trí tổn thất và thẩm quyền ghi giảm được duyệt. |
| 3 | W10-RP02 | Hoàn thiện tiếp nhận yêu cầu, kiểm và bàn giao DW trên DW/OUT. Dùng điều kiện nguồn CORE01. Tách nghiệp vụ bàn giao khỏi trách nhiệm/bồi thường vận chuyển. |
| 4 | W10-RC02 | Hoàn thiện kiểm đếm, video, chứng cứ, QC theo nhóm lượng và hỗ trợ bàn phím. Tận dụng phiên bản, cách ly và hồ sơ RC01. |
| 5 | W10-DC | Chia theo phụ thuộc: DC-02/03 chốt dữ liệu và quyết định; DC-04 tích hợp cách ly/thực thi; DC-01 lịch và thông báo; DC-05 dựng nguồn báo cáo và liên thông. Các phần lịch/cảnh báo độc lập có thể chuẩn bị sớm cùng hợp đồng dữ liệu. |
| 6 | W10-SEC | Kiểm và áp ma trận bằng đúng vai trò thật trên môi trường cách ly. Giữ Inventory cần thiết; kiểm chéo giao diện, backend, thao tác chuẩn và chứng cứ. |
| 7 | W10-UX | Rà thao tác nghiệp vụ còn vướng sau khi chốt workflow và quyền. Dùng action/filter sẵn có. |
| 8 | W10-REPORT | Dashboard và báo cáo dựa trên dữ liệu đã xác minh và quyền UX-RPT-01–04. |
| 9 | W10-TEST | Kiểm thử đầu cuối, giành tồn, chống trùng, migration và hồi quy CORE01 sau DC. Diễn tập rollback ở môi trường cách ly. |
| 10 | W10-DEPLOY | Chờ phê duyệt riêng để backup, nâng cấp phối hợp, smoke và nghiệm thu DEV. Chuẩn bị DEMO theo phê duyệt riêng. |

W10-TEST cần đối chiếu fingerprint của toàn bộ phiếu Date Check legacy trước và sau nâng cấp. Checkpoint W10-DC chỉ xác minh upgrade smoke. W10-TEST cũng cần chạy các giao dịch độc lập tranh chấp giữa reservation mới và ghi sổ cách ly Date Check.

W10-TEST kiểm tải POS lịch sử trên database cách ly với 1.000, 5.000, 10.000, 20.000 và 50.000 dòng tổng hợp. Đo thời gian import, kiểm tra, xác nhận, chống trùng và mở báo cáo, cùng mức dùng tài nguyên. Đối chiếu tồn kho, reservation và chứng từ trước và sau xác nhận lịch sử ở từng cỡ tải.

W10-TEST kiểm thêm URL minh chứng Receiving và Date Check theo nhiều vai trò, cùng phần thao tác Inventory chuẩn còn thiếu trong FIX-06. W10-DEPLOY đối chiếu quyền hiệu lực thực tế, gồm nhóm Purchase/POS chuẩn và quyền kiêm nhiệm trong FIX-08. FIX-02 giữ blocker thất thoát vận chuyển.

Đặt RC01B trước RP02 để chốt ranh giới sai lệch ở chuyến gốc. Nếu chưa có quyết định ghi sổ, RP02 vẫn có thể triển khai checklist và bàn giao độc lập, ghi rõ blocker còn mở. Trong W10-DC, cần hợp đồng dữ liệu lượng, vị trí và phương án trước khi nối cách ly, lịch và báo cáo. Receiving phụ thuộc Replenishment như hiện nay. CORE01 đang đọc quyết định loại bỏ DC hiện hữu; kiểm thay đổi dependency và tránh phụ thuộc vòng trước khi nối cách ly mới.

Khi W10-DEPLOY được duyệt, kiểm backup database/filestore cùng mốc, source/image, rollback, registry, HTTP/assets, quyền, dữ liệu và Sequence. Dùng trạng thái DEPLOYED DEV sau nâng cấp và ACCEPTED DEV sau nghiệm thu. Không suy ra hai trạng thái này từ PASS cách ly.
