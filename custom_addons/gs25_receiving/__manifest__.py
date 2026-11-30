{
    'name': 'GS25 - Receiving Management',
    'summary': 'Quan ly nhap kho va kiem dem tai GS25',
    'description': """
        GS25 Receiving Management
        - Kiem dem va doi chieu so luong nhap
        - Kiem tra chat luong va han su dung
        - Ghi nhan sai lech va xu ly hang khong dat
    """,
    'author': 'Nhom 2',
    'category': 'Inventory',
    'version': '19.0.1.0.0',
    'depends': ['stock', 'purchase'],
    'data': [
    'data/stock_locations.xml',
    'views/receiving_picking_views.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}


