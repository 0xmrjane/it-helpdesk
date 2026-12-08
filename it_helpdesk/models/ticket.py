from odoo import api, fields, models, _
from odoo.exceptions import AccessError

PRIORITIES = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("critical", "Critical")]


class HelpdeskCategory(models.Model):
    _name = "it.helpdesk.category"
    _description = "IT request category"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)


class HelpdeskTicket(models.Model):
    _name = "it.helpdesk.ticket"
    _description = "Employee IT request"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(required=True, readonly=True, copy=False, index=True)
    requester_id = fields.Many2one("res.users", required=True, readonly=True, copy=False)
    employee_id = fields.Many2one("hr.employee", required=True, ondelete="restrict", copy=False, check_company=False)
    company_id = fields.Many2one("res.company", required=True, readonly=True, copy=False)
    subject = fields.Char(required=True)
    description = fields.Text()
    category_id = fields.Many2one("it.helpdesk.category", ondelete="restrict")
    requested_urgency = fields.Selection(PRIORITIES, default="normal")
    state = fields.Selection([
        ("draft", "Draft"), ("pending_approval", "Pending approval"), ("returned", "Returned"),
        ("queued", "IT queue"), ("assigned", "Assigned"), ("in_progress", "In progress"),
        ("closed", "Closed"), ("rejected", "Rejected"), ("cancelled", "Cancelled"),
    ], required=True, default="draft", readonly=True, tracking=True, copy=False)
    department_id = fields.Many2one("hr.department", readonly=True, copy=False, check_company=False)
    approver_id = fields.Many2one("res.users", readonly=True, copy=False)
    approved_by = fields.Many2one("res.users", readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    assignee_id = fields.Many2one("res.users", readonly=True, tracking=True, copy=False)
    it_priority = fields.Selection(PRIORITIES, readonly=True, tracking=True, copy=False)
    return_reason = fields.Text(readonly=True, copy=False)
    reject_reason = fields.Text(readonly=True, copy=False)
    resolution_note = fields.Text(readonly=True, copy=False)
    cancel_type = fields.Selection([("self", "Requester"), ("admin_company_move", "Company transfer")], readonly=True, copy=False)
    cancel_reason = fields.Text(readonly=True, copy=False)
    cancelled_by = fields.Many2one("res.users", readonly=True, copy=False)
    cancelled_at = fields.Datetime(readonly=True, copy=False)
    employee_company_mismatch = fields.Boolean(compute="_compute_company_mismatch", store=True, copy=False)

    @api.depends("employee_id.company_id", "company_id")
    def _compute_company_mismatch(self):
        for ticket in self:
            company = ticket.employee_id.company_id
            ticket.employee_company_mismatch = bool(company and ticket.company_id and company != ticket.company_id)

    @api.model_create_multi
    def create(self, vals_list):
        prepared = []
        for values in vals_list:
            employee = self.env["hr.employee"].sudo().browse(values.get("employee_id")).exists()
            if not employee or employee.user_id != self.env.user or employee.company_id not in self.env.companies:
                raise AccessError(_("ไม่สามารถดำเนินการกับรายการนี้ได้"))
            company = employee.company_id
            number = self.env["ir.sequence"].with_company(company).next_by_code(self._name)
            prepared.append(dict(values, name=number, state="draft", requester_id=self.env.uid, company_id=company.id))
        return super().create(prepared)
