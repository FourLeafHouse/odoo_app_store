{
    "name": "POS Receipt Customer Name",
    "summary": "Show the selected customer's name on POS receipts",
    "version": "18.0.1.0.0",
    "category": "Sales/Point of Sale",
    "author": "WaiYan-DEVJ@K3R, FourLeafHouse",
    "website": "https://waiyan.fourleafhouse.com",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "images": ["static/description/banner.png"],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_slip_add_customer/static/src/js/order_receipt.js",
            "pos_slip_add_customer/static/src/xml/order_receipt.xml",
        ],
    },
}
