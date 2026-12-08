from odoo import fields, models

from .ticket import PRIORITIES


class HelpdeskPriorityWizard(models.TransientModel):
    _name = "it.helpdesk.priority.wizard"
    _description = "Set IT priority"

    ticket_id = fields.Many2one("it.helpdesk.ticket", required=True, readonly=True)
    priority = fields.Selection(PRIORITIES, required=True)

    def action_confirm(self):
        self.ensure_one()
        return self.ticket_id.action_set_priority(self.priority)
