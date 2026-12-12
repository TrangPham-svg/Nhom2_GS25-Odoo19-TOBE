# Backlog cải tiến tuần 10

Mức ưu tiên của từng vấn đề chi tiết nằm trong [sổ FIX](09_BUG_FIX_REGISTER.md). Một hạng mục có thể cần kết quả từ nhiều đợt, nhưng giữ nguyên mã FIX.

| Đợt | Quyết định / FIX | Ưu tiên | Điều kiện chấp nhận chính |
| --- | --- | --- | --- |
| W10-INIT | Tài liệu và nhánh | Khởi tạo | Nhánh đúng baseline, đủ 12 file, phân biệt dữ kiện với nguồn đang chờ. |
| W10-RP01 | RP-01 · FIX-01, rà soát FIX-12 | P0/P1 | Đã sửa FIX-01 trên source 19.0.11.0.0, chờ nghiệm thu và triển khai DEV. Lịch sử có luồng xác nhận riêng, chống trùng chéo và bảo toàn tồn kho. FIX-12 vẫn mở ngoài phạm vi thay đổi logic xuất bán. |
| W10-CORE01 | RP-02, RC-05 · FIX-03/04/12 và phần nguồn DW của FIX-05 | P0 | Có cách tính đủ điều kiện dùng chung, dự báo NVT, khả dụng DW, nhu cầu kệ và phân bổ POS. Source chờ nghiệm thu, DEV chưa triển khai. |
| W10-RC01 | RC-01, RC-04 · FIX-02 | P0/P1 | Source đã tách lượng chưa bàn giao, thiếu của chuyến và tiến độ giao bù, bổ sung đếm lại có biên bản và tách quyền chuẩn bị/xác nhận. Còn chờ quyết định chứng từ điều chỉnh xuất thừa và mất hàng. FIX-11 tổng thể vẫn mở. |
| W10-RP02 | RP-03 · Phần còn lại của FIX-05 | P0 | Kiểm tra lại lúc DW xuất, checklist, bàn giao và dấu vết. Kiểm nguồn tại bước đặt đã có trong W10-CORE01. |
| W10-RC02 | RC-02/03 · FIX-11 | P1 | Lưu đếm và QC, chứng cứ đúng điều kiện và quyền, không hồi tố hồ sơ cũ. |
| W10-UX01 | UX-STD | P1 | Giao diện Việt hóa, dễ đi tiếp, kiểm theo actor và trạng thái. Backend giữ chốt quyền. |
| Date Check | DC-01–05 · FIX-09/10 | Chờ | DC-01 có thiết kế chi tiết. DC-02 đến DC-05 chỉ xếp lịch khi có quyết định. |
| Phân quyền tổng thể | FIX-06/07/08 và phần quyền liên quan | P0/P1, chờ | Ma trận DW/NVT được phê duyệt, bảo toàn tác nghiệp chuẩn và xác minh theo từng vai trò. |
| Kiểm thử tích hợp và DEV | Tất cả đợt đã duyệt | Sau đạt tiêu chí | Minh chứng trên môi trường cách ly, kế hoạch nâng cấp phối hợp và rollback đã được chấp thuận. |

Nguồn liên kết với audit: FIX-01 tương ứng A03-04/A04-07. FIX-02 tương ứng RP18/A03-06. FIX-03/04 liên quan A03-09 và AUDIT-04 phần D3. FIX-06–08 tương ứng các mục quyền trong A03-12 và AUDIT-04 phần C. Các việc chỉ sửa BPMN/tài liệu được ghi cùng hạng mục thay vì mở một mã lỗi mới.
