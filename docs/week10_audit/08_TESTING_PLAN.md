# Kế hoạch kiểm thử tuần 10

Các kịch bản dưới đây là đề xuất. Chạy trên môi trường cách ly và fixture được phê duyệt, theo phạm vi từng đợt. Không chạy ca phá hủy trên DEV/DEMO. Không reset Sequence. Trước mỗi lần chạy, ghi commit, phiên bản module, database test, vai trò, dữ liệu đầu vào và trạng thái baseline.

| Mã đợt | Backend và dữ liệu | Phân quyền, đồng thời và giao diện |
| --- | --- | --- |
| W10-RP01 | Thiếu mục đích bị chặn. Lịch sử kiểm/xác nhận/báo cáo được, không picking, không thay quant/giữ chỗ/dự báo hoặc phát sinh DX. POS cập nhật tồn chạy như baseline. Chống trùng cùng loại và chéo loại, kể cả hai thứ tự xác nhận. Giữ batch, mã và chứng từ cũ khi nâng cấp. | Nhân viên không vượt quyền xác nhận. QL xác nhận đúng nút, mục đích khóa sau xác nhận. Kiểm lời gọi ngoài UI theo quyền, hai giao dịch cạnh tranh và rollback khi lỗi. Dùng bản sao/fixture mô phỏng POS-007/008. |
| W10-CORE01 | Hết hạn, giữ, dưới điều kiện, thiếu HSD, hàng cách ly, gần hạn còn hợp lệ, và cùng lượng rơi vào nhiều điều kiện. Đối chiếu incoming/outgoing/reservation/DX, UoM, nguồn DW, Min/Target kệ và giữ nguyên forecast chuẩn. | Tái kiểm trước đặt hoặc chuyển kệ, cạnh tranh POS/kệ/DC khi dùng chung lượng, phân biệt tồn vật lý/khả dụng trong UI. |
| W10-RC01 | Thiếu do từng nguyên nhân đã thống nhất, giao bù không tất toán chuyến gốc, lượng đạt vẫn đi riêng. Trả/loại bỏ/giải phóng theo căn cứ, không vượt số lượng. Kiểm tồn trung chuyển, giữ chỗ và dự báo. | DW/NV/QL đúng actor, kiểm vòng đời và hồ sơ chưa đủ căn cứ, tranh chấp chốt và thao tác lặp, rollback chứng từ liên quan. Không dùng SL-00001 thật để thử. |
| W10-RP02 | Kiểm lot/HSD/FEFO, giữ chỗ, kho và tuyến. Phân biệt lượng đặt, thực xuất, thực nhận. Kiểm lô sắp hết hạn và nhiều đợt giao. | DW tiếp nhận và bàn giao, chặn ngoài phạm vi/nhóm, kiểm dấu vết cả UI và backend. |
| W10-RC02 | Chưa đếm khác nhận 0, kiểm đếm lại giữ lịch sử, SL thiếu video chặn gửi, dùng lại bằng chứng. QC đạt/KĐ/chờ khớp thực nhận, HSD chung, không tính trùng SL–KĐ, giữ hồ sơ cũ. | Đính kèm và đọc tệp theo hồ sơ/role, đường truy cập trực tiếp, kiểm bản ghi bị khóa và trường hợp dữ liệu thay đổi khi xác nhận. |
| W10-UX01 | Hồi quy action, dữ liệu và trạng thái. | Chrome hoặc công cụ được duyệt theo đúng actor. Kiểm bộ lọc, thao tác hàng loạt, lỗi, link và màn hình nhỏ khi cần. |
| Date Check và quyền tổng thể | Lập ca chi tiết sau khi chốt quyết định. Giữ hồi quy cảnh báo, Scrap, phạm vi lô và Sequence. | Ma trận NV/QL/DW/Admin, thao tác trên model chuẩn và custom, cả truy cập bị từ chối. |
| Tích hợp và nâng cấp | Luồng POS → Min–Max → DX → DW/OUT → NVT/IN → NVT/STOR/cách ly → kệ → Date Check. Đối chiếu hiện trạng trước/sau và thử rollback trên môi trường cách ly. | Kiểm trên cùng bộ source/image, đúng dependency và vai trò. Không tạo chứng từ trên DEV trong smoke nếu chưa được giao riêng. |

Ghi từng ca với ID, dữ liệu, actor, kỳ vọng, thực tế, trạng thái `PASS`, `FAIL`, `BLOCKED` hoặc `NOT_RUN` và bằng chứng. Khi chạy lại, liên kết về lần cũ và báo cáo kết quả cuối của ca, không cộng các lần chạy trùng. Chỉ đưa bằng chứng đã kiểm tra không chứa thông tin xác thực vào hồ sơ.
