# GS25 Community · Hồ sơ kỹ thuật và chốt phiên bản

**Baseline 19/12/2026** · `feature/week10-improvements` · `ad1c57d` · `gs25_mis_dev`.

Bộ tài liệu dành cho báo cáo đồ án MIS và slide bảo vệ. Đọc ALG-01–03, ARCH-02 và FLOW-01 trước để trình bày luồng chính. Mỗi thuật toán có công thức hoặc chốt quyết định, dữ liệu vào/ra, ví dụ, sơ đồ và nguồn code. Ví dụ trong tài liệu là số minh họa. [Kết quả nghiệm thu và giới hạn phát hành](04_NGHIEM_THU_VA_FREEZE.md)

## Danh mục tài liệu và ảnh

| Mã | Nội dung và đường dẫn Markdown | SVG dùng cho slide |
|---|---|---|
| ALG-01 | [Smart Replenishment toàn tuyến](01_ALG_01_03_SMART_REPLENISHMENT.md#alg-01--lập-đề-xuất-và-đặt-hàng-toàn-tuyến) | [ALG-01.svg](so_do/ALG-01.svg) |
| ALG-02 | [Min–Max Fixed](01_ALG_01_03_SMART_REPLENISHMENT.md#alg-02--minmax-fixed) | [ALG-02.svg](so_do/ALG-02.svg) |
| ALG-03 | [Min–Max Adaptive](01_ALG_01_03_SMART_REPLENISHMENT.md#alg-03--minmax-adaptive) | [ALG-03.svg](so_do/ALG-03.svg) |
| ALG-04 | [Tồn kho đủ điều kiện](02_ALG_04_10_TON_KHO_NHAN_HANG_DATE_CHECK.md#alg-04--tồn-kho-đủ-điều-kiện) | [ALG-04.svg](so_do/ALG-04.svg) |
| ALG-05 | [Tồn dự báo và tránh cộng trùng](02_ALG_04_10_TON_KHO_NHAN_HANG_DATE_CHECK.md#alg-05--tồn-dự-báo-và-tránh-cộng-trùng) | [ALG-05.svg](so_do/ALG-05.svg) |
| ALG-06 | [Khả năng cung ứng kho tổng](02_ALG_04_10_TON_KHO_NHAN_HANG_DATE_CHECK.md#alg-06--khả-năng-cung-ứng-kho-tổng) | [ALG-06.svg](so_do/ALG-06.svg) |
| ALG-07 | [Phân bổ theo lô và FEFO](02_ALG_04_10_TON_KHO_NHAN_HANG_DATE_CHECK.md#alg-07--phân-bổ-hàng-theo-lô-và-fefo) | [ALG-07.svg](so_do/ALG-07.svg) |
| ALG-08 | [Kiểm đếm, QC và ngoại lệ](02_ALG_04_10_TON_KHO_NHAN_HANG_DATE_CHECK.md#alg-08--sai-lệch-kiểm-đếm-và-qc) | [ALG-08.svg](so_do/ALG-08.svg) |
| ALG-09 | [Kiểm tra HSD và xử lý](02_ALG_04_10_TON_KHO_NHAN_HANG_DATE_CHECK.md#alg-09--kiểm-tra-hsd-và-phương-án-xử-lý) | [ALG-09.svg](so_do/ALG-09.svg) |
| ALG-10 | [Kiểm tồn khả dụng trước Scrap](02_ALG_04_10_TON_KHO_NHAN_HANG_DATE_CHECK.md#alg-10--tồn-khả-dụng-trước-scrap-và-chống-trùng) | [ALG-10.svg](so_do/ALG-10.svg) |
| ARCH-01 | [Kiến trúc GS25 Odoo Community](03_ARCH_FLOW.md#arch-01--kiến-trúc-gs25-odoo-community) | [ARCH-01.svg](so_do/ARCH-01.svg) |
| ARCH-02 | [Liên kết các Add-on](03_ARCH_FLOW.md#arch-02--liên-kết-giữa-các-add-on) | [ARCH-02.svg](so_do/ARCH-02.svg) |
| FLOW-01 | [Quy trình liên thông](03_ARCH_FLOW.md#flow-01--liên-thông-từ-nhu-cầu-đến-tồn-có-thể-bán) | [FLOW-01.svg](so_do/FLOW-01.svg) |
| DATA-01 | [ERD nghiệp vụ theo nhóm](05_DATA_SEC.md#data-01--erd-nghiệp-vụ) | [Replenishment](so_do/DATA-01-RP.svg) · [Receiving](so_do/DATA-01-RC.svg) · [Date Check](so_do/DATA-01-DC.svg) |
| DATA-02 | [Từ điển trường tự trích từ source](DATA_02_TU_DIEN_TRUONG.md) | |
| SEC-01 | [Vai trò và phân quyền](05_DATA_SEC.md#sec-01--ma-trận-vai-trò-và-phân-quyền) | |
| Nghiệm thu | [Baseline, kiểm thử, backlog và đề xuất tag/push](04_NGHIEM_THU_VA_FREEZE.md) | |
| Đóng góp | [Odoo chuẩn, cấu hình, kế thừa, phát triển mới và giá trị AS-IS](06_DONG_GOP_CUA_NHOM.md) | |

Các khối Mermaid trong Markdown là sơ đồ nguồn. SVG vector được dựng cục bộ bằng Mermaid 11.12.0 qua Chrome từ đúng 16 khối Mermaid. Sơ đồ dài có thể chia khung khi đưa vào slide. Các liên kết source và tài liệu dùng đường dẫn tương đối trong repository. Bằng chứng triển khai có dữ liệu nội bộ lưu trong hồ sơ nghiệm thu của nhóm. Gói tài liệu không mang theo dump, filestore, cấu hình runtime hoặc tài khoản.

## Trình tự trình bày đề xuất

1. **Phạm vi và kiến trúc.** ARCH-02 để nêu những gì Odoo đảm nhiệm và các liên kết nhóm phát triển.
2. **Thuật toán.** ALG-01, ALG-02, ALG-03. Minh họa một ví dụ Fixed, một ví dụ Adaptive cô lập và nêu rõ 200 định mức thực tế vẫn Fixed.
3. **Liên thông.** FLOW-01 theo chuỗi DX → DW/OUT → NVT/IN → STOR/kệ, Date Check và Dashboard. Dùng ảnh DX-008/DX-010 hoặc bộ ảnh 7 trạng thái cô lập theo đúng môi trường.
4. **Dữ liệu và an toàn nghiệp vụ.** ERD chọn từng nhóm, SEC-01, ALG-08 và ALG-10 để nêu chốt QC, nguồn tồn, quyền và chống Scrap trùng.
5. **Nghiệm thu.** Phân biệt ca smoke chỉ đọc, suite cô lập và tồn tại backlog. Năm mục Chrome NOT TESTED trên MIS DEV giữ nguyên.
