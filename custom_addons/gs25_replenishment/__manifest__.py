{
    'name': 'GS25 Đặt bổ sung hàng hóa',
    'summary': 'Quản lý đặt bổ sung hàng hóa tại GS25',
    'description': """
        GS25 Đặt bổ sung hàng hóa
        - Cấu hình kho cho đặt bổ sung hàng hóa
        - Nhập dữ liệu bán hàng từ POS (tệp CSV)
        - Cập nhật tồn kho từ dữ liệu bán hàng, chống ghi nhận trùng
        - Thiết lập mức tồn kho tối thiểu và tối đa theo sản phẩm
        - Kiểm tra tồn kho và phát hiện sản phẩm cần bổ sung
        - Đề xuất số lượng đặt theo Min – Max và tồn dự báo của Odoo
        - Tổng hợp phiếu đề xuất đặt hàng
        - Điều chỉnh số lượng dự kiến duyệt
        - Duyệt, trả bổ sung, từ chối hoặc hủy phiếu theo quyền
        - Tạo chứng từ cung ứng liên kho DW – NVT
        - Theo dõi chứng từ xuất kho, nhận hàng và lưu kho
        - Tự động kiểm tra tồn kho hằng ngày khi bật Cron
    """,
    'author': 'Nhom 2',
    'category': 'Inventory',
    'version': '19.0.17.0.11',
    'depends': ['stock', 'product_expiry', 'mail', 'gs25_dashboard'],
    'data': [
    'security/security.xml',
    'security/access_scope.xml',
    'security/ir.model.access.csv',
    'data/ir_sequence_data.xml',
    'data/ir_cron_data.xml',
    'views/views.xml',
    'views/pos_sale_import_views.xml',
    'views/stock_orderpoint_views.xml',
    'views/replenishment_proposal_views.xml',
    'views/stock_picking_views.xml',
    'views/dashboard_views.xml',
    'wizard/reject_proposal_wizard_views.xml',
    'wizard/proposal_lifecycle_wizard_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'gs25_replenishment/static/src/document/proposal_form.js',
            'gs25_replenishment/static/src/document/document.js',
            'gs25_replenishment/static/src/document/document.xml',
            'gs25_replenishment/static/src/document/dispatch_document.xml',
            'gs25_replenishment/static/src/document/receipt_document.xml',
            'gs25_replenishment/static/src/document/case_document.xml',
            'gs25_replenishment/static/src/document/document.scss',
            'gs25_replenishment/static/src/views/proposal_lines.js',
            'gs25_replenishment/static/src/views/proposal_lines.xml',
            'gs25_replenishment/static/src/views/proposal_lines.scss',
        ],
        'web.assets_backend_lazy': [
            'gs25_replenishment/static/src/views/proposal_line_pivot.js',
        ],
    },
    'demo': [],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
