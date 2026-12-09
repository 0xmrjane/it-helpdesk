{
    "name": "IT Helpdesk",
    "summary": "Department-approved employee IT requests",
    "version": "18.0.1.0.0",
    "category": "Services",
    "license": "LGPL-3",
    "depends": ["base", "hr", "mail"],
    "application": True,
    "data": [
        "security/helpdesk_security.xml", "security/ir.model.access.csv",
        "data/sequence.xml", "views/wizard_views.xml", "views/ticket_views.xml",
    ],
    "demo": ["demo/helpdesk_demo.xml"],
    "installable": True,
}
