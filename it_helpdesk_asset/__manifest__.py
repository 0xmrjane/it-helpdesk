{
    "name": "IT Helpdesk Asset",
    "summary": "Company-scoped IT equipment registry linked to Helpdesk requests",
    "version": "18.0.1.0.0",
    "category": "Services",
    "license": "LGPL-3",
    "depends": ["it_helpdesk"],
    "data": [
        "security/asset_security.xml",
        "security/ir.model.access.csv",
        "views/asset_views.xml",
        "views/ticket_views.xml",
    ],
    "demo": ["demo/asset_demo.xml"],
    "installable": True,
}
