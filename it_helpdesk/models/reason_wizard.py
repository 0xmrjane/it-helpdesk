from odoo import fields, models

from .ticket import _deny


class HelpdeskReasonWizard(models.TransientModel):
    _name = "it.helpdesk.reason.wizard"
    _description = "Helpdesk reason"

    ticket_id = fields.Many2one("it.helpdesk.ticket", required=True, readonly=True)
    action_type = fields.Selection([
        ("return", "Return"), ("reject", "Reject"),
        ("cancel_company_move", "Cancel after company move"),
    ], required=True, readonly=True)
    reason = fields.Text(required=True)

    def action_confirm(self):
        self.ensure_one()
        if self.action_type == "return":
            return self.ticket_id.action_return(self.reason)
        if self.action_type == "reject":
            return self.ticket_id.action_reject(self.reason)
        if self.action_type == "cancel_company_move":
            return self.ticket_id.action_cancel_company_move(self.reason)
        _deny()
