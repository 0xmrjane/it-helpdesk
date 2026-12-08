from odoo import fields, models


class HelpdeskCloseWizard(models.TransientModel):
    _name = "it.helpdesk.close.wizard"
    _description = "Close IT request"

    ticket_id = fields.Many2one("it.helpdesk.ticket", required=True, readonly=True)
    resolution_note = fields.Text(required=True)

    def action_confirm(self):
        self.ensure_one()
        return self.ticket_id.action_close(self.resolution_note)
