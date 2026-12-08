from odoo import fields, models

from .ticket import _deny


class HelpdeskAssignWizard(models.TransientModel):
    _name = "it.helpdesk.assign.wizard"
    _description = "Assign IT request"

    ticket_id = fields.Many2one("it.helpdesk.ticket", required=True, readonly=True)
    action_type = fields.Selection([("assign", "Assign"), ("reassign", "Reassign")], required=True, readonly=True)
    assignee_id = fields.Many2one("res.users", required=True)

    def action_confirm(self):
        self.ensure_one()
        if self.action_type == "assign":
            return self.ticket_id.action_assign(self.assignee_id)
        if self.action_type == "reassign":
            return self.ticket_id.action_reassign(self.assignee_id)
        _deny()
