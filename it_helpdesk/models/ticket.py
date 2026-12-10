from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError

PRIORITIES = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("critical", "Critical")]
DENIED = "ไม่สามารถดำเนินการกับรายการนี้ได้"
CREATE_ALLOWED_FIELDS = {"employee_id", "subject", "description", "category_id", "requested_urgency"}
WRITE_ALLOWED_FIELDS = {"subject", "description", "category_id", "requested_urgency"}
# mail.thread updates these when attachments or followers change.
MAIL_INTERNAL_FIELDS = {"message_main_attachment_id", "message_follower_ids", "activity_ids"}
RESERVED_FIELDS = {
    "name", "requester_id", "company_id", "employee_id", "state", "department_id",
    "approver_id", "approved_by", "approved_at", "assignee_id", "it_priority",
    "return_reason", "reject_reason", "resolution_note", "cancel_type", "cancel_reason",
    "cancelled_by", "cancelled_at", "employee_company_mismatch",
}


def _deny():
    raise AccessError(DENIED)


class HelpdeskCategory(models.Model):
    _name = "it.helpdesk.category"
    _description = "IT request category"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)


class HelpdeskTicket(models.Model):
    _name = "it.helpdesk.ticket"
    _description = "Employee IT request"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(required=True, readonly=True, copy=False, index=True, default="New")
    requester_id = fields.Many2one("res.users", required=True, readonly=True, copy=False, default=lambda self: self.env.user)
    employee_id = fields.Many2one("hr.employee", required=True, readonly=True, ondelete="restrict", copy=False, check_company=False)
    company_id = fields.Many2one("res.company", required=True, readonly=True, copy=False, default=lambda self: self.env.company)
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
            company = ticket.employee_id.sudo().company_id
            ticket.employee_company_mismatch = bool(company and ticket.company_id and company != ticket.company_id)

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.su:
            return super().create(vals_list)
        if any("default_%s" % field in self.env.context for field in self._reserved_fields()):
            _deny()
        allowed = self._create_allowed_fields()
        prepared = []
        for values in vals_list:
            if set(values) - allowed:
                _deny()
            employee_id = values.get("employee_id")
            if employee_id:
                employee = self.env["hr.employee"].sudo().browse(employee_id).exists()
            else:
                employee = self.env["hr.employee"].sudo().search([
                    ("user_id", "=", self.env.uid), ("active", "=", True),
                    ("company_id", "=", self.env.company.id),
                ], limit=1)
            if not employee or not employee.active or employee.user_id != self.env.user or employee.company_id not in self.env.companies:
                raise ValidationError(_("Employee must be active and belong to the current user and an enabled company."))
            company = employee.company_id
            number = self.env["ir.sequence"].sudo().with_company(company).next_by_code(self._name)
            prepared.append(dict(values, employee_id=employee.id, name=number, state="draft", requester_id=self.env.uid, company_id=company.id))
        prepared = self._prepare_trusted_create_values(prepared)
        return super().create(prepared)

    # Extension points. Each returns a fresh copy so subclasses cannot mutate the
    # module-level constants, and hooks may add only trusted derived values.
    def _create_allowed_fields(self):
        return set(CREATE_ALLOWED_FIELDS)

    def _write_allowed_fields(self):
        return set(WRITE_ALLOWED_FIELDS)

    def _reserved_fields(self):
        return set(RESERVED_FIELDS)

    def _prepare_trusted_create_values(self, prepared):
        """Receive the list of fully prepared create dicts; return the list to persist."""
        return prepared

    def _prepare_trusted_write_values(self, vals):
        """Receive the validated write dict; return the dict to persist."""
        return vals

    def _check_ticket_write_access(self):
        if not self.ids:
            return
        found = self.search([("id", "in", self.ids)])
        if len(found) != len(self.ids):
            _deny()
        try:
            found.check_access("write")
        except AccessError:
            _deny()
        if any(ticket.company_id not in self.env.companies for ticket in found):
            _deny()

    def write(self, vals):
        if self.env.su:
            return super().write(vals)
        self._check_ticket_write_access()
        if set(vals) <= MAIL_INTERNAL_FIELDS:
            return super().write(vals)
        if set(vals) - self._write_allowed_fields():
            _deny()
        if any(ticket.requester_id != self.env.user or ticket.state not in ("draft", "returned") for ticket in self):
            _deny()
        return super().write(self._prepare_trusted_write_values(vals))

    def copy(self, default=None):
        if not self.env.su:
            _deny()
        return super().copy(default)

    def _guard_action(self, states, actor_field=None, group_xmlid=None):
        self._check_ticket_write_access()
        if group_xmlid and not self.env.user.has_group(group_xmlid):
            _deny()
        for ticket in self:
            if ticket.state not in states or (actor_field and ticket[actor_field] != self.env.user):
                _deny()

    def _write_workflow(self, values):
        # This deliberately bypasses only this model's content-field guard. The
        # inherited write() and all ORM access checks still run as the caller.
        return super().write(values)

    def _approval_activity_done(self):
        self.activity_feedback(["mail.mail_activity_data_todo"], user_id=self.approver_id.id)

    def action_submit(self):
        self._guard_action({"draft", "returned"}, actor_field="requester_id")
        routing = {}
        for ticket in self:
            employee = ticket.employee_id.sudo()
            department = employee.department_id
            manager = department.manager_id.user_id
            if (not employee.active or employee.company_id != ticket.company_id
                    or not department or not manager or not manager.active
                    or ticket.company_id not in manager.company_ids):
                _deny()
            routing[ticket.id] = (department.id, manager.id)
        for ticket in self:
            department_id, manager_id = routing[ticket.id]
            ticket._write_workflow({
                "state": "pending_approval", "department_id": department_id,
                "approver_id": manager_id,
            })
            ticket.activity_schedule("mail.mail_activity_data_todo", user_id=manager_id, summary="Approve IT request")
        return True

    def action_approve(self):
        self._guard_action({"pending_approval"}, actor_field="approver_id")
        for ticket in self:
            managers = self.env["res.users"].search([
                ("groups_id", "in", [self.env.ref("it_helpdesk.group_it_manager").id]),
                ("active", "=", True), ("company_ids", "in", [ticket.company_id.id]),
            ])
            ticket._approval_activity_done()
            for manager in managers:
                ticket.activity_schedule("mail.mail_activity_data_todo", user_id=manager.id, summary="Triage IT request")
            ticket._write_workflow({"state": "queued", "approved_by": self.env.uid, "approved_at": fields.Datetime.now()})
        return True

    def _reason_action(self, reason, state, field):
        self._guard_action({"pending_approval"}, actor_field="approver_id")
        cleaned = (reason or "").strip()
        if not cleaned:
            raise ValidationError(_("A reason is required."))
        for ticket in self:
            ticket._approval_activity_done()
            ticket._write_workflow({"state": state, field: cleaned})
        return True

    def action_return(self, reason):
        return self._reason_action(reason, "returned", "return_reason")

    def action_reject(self, reason):
        return self._reason_action(reason, "rejected", "reject_reason")

    def _open_reason_wizard(self, action_type):
        self._guard_action({"pending_approval"}, actor_field="approver_id")
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": "Reason", "res_model": "it.helpdesk.reason.wizard",
            "view_mode": "form", "target": "new",
            "context": {"default_ticket_id": self.id, "default_action_type": action_type},
        }

    def action_open_return_wizard(self):
        return self._open_reason_wizard("return")

    def action_open_reject_wizard(self):
        return self._open_reason_wizard("reject")

    def action_cancel(self):
        self._guard_action({"draft", "pending_approval", "returned"}, actor_field="requester_id")
        for ticket in self:
            if ticket.approver_id:
                ticket._approval_activity_done()
            ticket._write_workflow({
                "state": "cancelled", "cancel_type": "self",
                "cancelled_by": self.env.uid, "cancelled_at": fields.Datetime.now(),
            })
        return True

    def _guard_company_move(self):
        self._guard_action(
            {"draft", "pending_approval", "returned"},
            group_xmlid="it_helpdesk.group_transfer_admin",
        )
        for ticket in self:
            if ticket.employee_id.sudo().company_id == ticket.company_id:
                _deny()

    def action_cancel_company_move(self, reason):
        self._guard_company_move()
        cleaned = (reason or "").strip()
        if not cleaned:
            raise ValidationError(_("A reason is required."))
        for ticket in self:
            if ticket.approver_id:
                ticket._approval_activity_done()
            ticket._write_workflow({
                "state": "cancelled", "cancel_type": "admin_company_move",
                "cancel_reason": cleaned, "cancelled_by": self.env.uid,
                "cancelled_at": fields.Datetime.now(),
            })
        return True

    def action_open_cancel_company_move_wizard(self):
        self._guard_company_move()
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": "Transfer cancellation",
            "res_model": "it.helpdesk.reason.wizard", "view_mode": "form", "target": "new",
            "context": {"default_ticket_id": self.id, "default_action_type": "cancel_company_move"},
        }

    def action_set_priority(self, priority):
        self._guard_action(
            {"queued", "assigned", "in_progress"},
            group_xmlid="it_helpdesk.group_it_manager",
        )
        if priority not in dict(PRIORITIES):
            raise ValidationError(_("Invalid IT priority."))
        for ticket in self:
            if ticket.it_priority != priority:
                ticket._write_workflow({"it_priority": priority})
        return True

    def _assignee(self, user):
        user_id = user.id if isinstance(user, models.BaseModel) else user
        target = self.env["res.users"].browse(user_id).exists()
        if not target or not target.active or not target.has_group("it_helpdesk.group_it_staff"):
            _deny()
        for ticket in self:
            if ticket.company_id not in target.company_ids:
                _deny()
        return target

    def action_assign(self, user):
        self._guard_action({"queued"}, group_xmlid="it_helpdesk.group_it_manager")
        target = self._assignee(user)
        for ticket in self:
            ticket.activity_feedback(["mail.mail_activity_data_todo"], user_id=self.env.uid)
            ticket._write_workflow({"state": "assigned", "assignee_id": target.id})
            ticket.activity_schedule("mail.mail_activity_data_todo", user_id=target.id, summary="Resolve IT request")
        return True

    def action_reassign(self, user):
        self._guard_action({"assigned", "in_progress"}, group_xmlid="it_helpdesk.group_it_manager")
        target = self._assignee(user)
        for ticket in self:
            if ticket.assignee_id == target:
                continue
            ticket.activity_unlink(["mail.mail_activity_data_todo"], user_id=ticket.assignee_id.id)
            ticket._write_workflow({"assignee_id": target.id})
            ticket.activity_schedule("mail.mail_activity_data_todo", user_id=target.id, summary="Resolve IT request")
        return True

    def _open_assign_wizard(self, action_type, states):
        self._guard_action(states, group_xmlid="it_helpdesk.group_it_manager")
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": "Assign IT request",
            "res_model": "it.helpdesk.assign.wizard", "view_mode": "form", "target": "new",
            "context": {"default_ticket_id": self.id, "default_action_type": action_type},
        }

    def action_open_assign_wizard(self):
        return self._open_assign_wizard("assign", {"queued"})

    def action_open_reassign_wizard(self):
        return self._open_assign_wizard("reassign", {"assigned", "in_progress"})

    def action_open_priority_wizard(self):
        self._guard_action({"queued", "assigned", "in_progress"}, group_xmlid="it_helpdesk.group_it_manager")
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": "Set IT priority",
            "res_model": "it.helpdesk.priority.wizard", "view_mode": "form", "target": "new",
            "context": {"default_ticket_id": self.id},
        }

    def action_start(self):
        self._guard_action({"assigned"}, actor_field="assignee_id")
        for ticket in self:
            ticket._write_workflow({"state": "in_progress"})
        return True

    def action_close(self, note):
        self._guard_action({"in_progress"}, actor_field="assignee_id")
        cleaned = (note or "").strip()
        if not cleaned:
            raise ValidationError(_("A resolution note is required."))
        for ticket in self:
            ticket.activity_feedback(["mail.mail_activity_data_todo"], user_id=self.env.uid)
            ticket._write_workflow({"state": "closed", "resolution_note": cleaned})
        return True

    def action_open_close_wizard(self):
        self._guard_action({"in_progress"}, actor_field="assignee_id")
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": "Close IT request",
            "res_model": "it.helpdesk.close.wizard", "view_mode": "form", "target": "new",
            "context": {"default_ticket_id": self.id},
        }
