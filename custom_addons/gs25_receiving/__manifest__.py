{
    'name': 'GS25 Nhập kho và kiểm đếm',
    'summary': 'Tiếp nhận, kiểm đếm và kiểm tra chất lượng hàng nhập GS25',
    'description': """
        GS25 Nhập kho và kiểm đếm
        - Tiếp nhận chứng từ nhập thuộc tuyến DW – NVT
        - Kiểm đếm theo số lượng thực xuất và chuyến giao
        - Kiểm tra chất lượng theo lô và hạn sử dụng
    """,
    'author': 'Nhom 2',
    'category': 'Inventory',
    'version': '19.0.24.0.10',
    'depends': ['stock', 'product_expiry', 'mail', 'gs25_replenishment', 'gs25_dashboard'],
    'data': [
        'security/security.xml',
        'security/exception_security.xml',
        'security/report_security.xml',
        'security/ir.model.access.csv',
        'data/quality_reason_data.xml',
        'data/exception_sequence.xml',
        'views/receiving_views.xml',
        'views/guided_workflow_views.xml',
        'views/guided_receiving_lines_views.xml',
        'views/exception_views.xml',
        'wizard/receiving_operation_views.xml',
        'wizard/exception_operation_views.xml',
        'wizard/stock_operation_views.xml',
        'views/exception_resolution_views.xml',
        'wizard/resolution_wizard_views.xml',
        'wizard/shelf_preview_views.xml',
        'views/shelf_views.xml',
        'views/receiving_report_views.xml',
        'views/dashboard_views.xml',
        'views/guided_worklist_views.xml',
        'views/workspace_actions.xml',
        'data/receiving_cron_data.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'gs25_receiving/static/src/workspace/action.js',
            'gs25_receiving/static/src/views/shelf_need_list.js',
            'gs25_receiving/static/src/views/shelf_need.scss',
            'gs25_receiving/static/src/views/response_lines.js',
            'gs25_receiving/static/src/views/response_lines.scss',
            'gs25_receiving/static/src/views/exception_detail.scss',
            'gs25_receiving/static/src/views/guided_receiving_line.js',
        ],
    },
    'demo': [],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}


