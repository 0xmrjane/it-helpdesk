from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

DENIED = "ไม่สามารถดำเนินการกับรายการนี้ได้"
ASSET_TYPES = [("laptop", "Laptop"), ("desktop", "Desktop"), ("monitor", "Monitor"),
               ("printer", "Printer"), ("other", "Other")]


def normalize_serial(value):
    """Strip outer whitespace and uppercase; blank becomes False (stored as SQL NULL)."""
    return (value or "").strip().upper() or False


class HelpdeskAsset(models.Model):
    _name = "it.helpdesk.asset"
    _description = "IT equipment"
    _order = "company_id, name, id"

    name = fields.Char(required=True)
    company_id = fields.Many2one("res.company", required=True, index=True, ondelete="restrict")
    holder_user_id = fields.Many2one("res.users", required=True, index=True, ondelete="restrict")
    asset_type = fields.Selection(ASSET_TYPES, default="laptop")
    serial = fields.Char(index=True)
    assigned_date = fields.Date()
    warranty_until = fields.Date()
    active = fields.Boolean(default=True)
    visible_ticket_count = fields.Integer(string="Visible tickets", compute="_compute_visible_ticket_count",
                                          compute_sudo=False)

    _sql_constraints = [
        ("serial_company_unique", "UNIQUE(company_id, serial)",
         "This serial number is already used in this company."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        seen = set()
        for vals in vals_list:
            if "serial" in vals:
                vals["serial"] = normalize_serial(vals["serial"])
            company_id = vals.get("company_id") or self.env.company.id
            serial = vals.get("serial")
            if serial:
                key = (company_id, serial)
                if key in seen:
                    raise ValidationError(_("This serial number is already used in this company."))
                seen.add(key)
            self._check_serial_available(company_id, serial)
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and "company_id" in vals and any(a.company_id.id != vals["company_id"] for a in self):
            raise AccessError(DENIED)
        if "serial" in vals:
            vals = dict(vals, serial=normalize_serial(vals["serial"]))
        if {"serial", "company_id"} & set(vals):
            seen = set()
            for asset in self:
                company_id = vals.get("company_id", asset.company_id.id)
                serial = vals["serial"] if "serial" in vals else asset.serial
                if serial:
                    key = (company_id, serial)
                    if key in seen:
                        raise ValidationError(_("This serial number is already used in this company."))
                    seen.add(key)
                self._check_serial_available(company_id, serial, exclude_id=asset.id)
        return super().write(vals)

    def _check_serial_available(self, company_id, serial, exclude_id=False):
        # User-visible pre-check that runs before the INSERT/UPDATE. The SQL constraint
        # remains the authoritative guard for duplicates this user cannot see.
        if not serial:
            return
        domain = [("company_id", "=", company_id), ("serial", "=", serial)]
        if exclude_id:
            domain.append(("id", "!=", exclude_id))
        if self.with_context(active_test=False).search_count(domain):
            raise ValidationError(_("This serial number is already used in this company."))

    @api.constrains("holder_user_id", "company_id")
    def _check_holder_company(self):
        for asset in self:
            holder = asset.holder_user_id.sudo()
            if not holder.active or asset.company_id not in holder.company_ids:
                raise ValidationError(_("The holder must be active and belong to the asset's company."))

    @api.constrains("assigned_date", "warranty_until")
    def _check_warranty_dates(self):
        for asset in self:
            if asset.assigned_date and asset.warranty_until and asset.warranty_until < asset.assigned_date:
                raise ValidationError(_("Warranty end date cannot be earlier than the assigned date."))

    @api.depends_context("uid", "allowed_company_ids")
    def _compute_visible_ticket_count(self):
        tickets = self.env["it.helpdesk.ticket"]
        for asset in self:
            asset.visible_ticket_count = tickets.search_count([("asset_id", "=", asset.id)])

    def action_open_ticket_history(self):
        self.ensure_one()
        self.check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Equipment history"),
            "res_model": "it.helpdesk.ticket",
            "view_mode": "list,form",
            "views": [(self.env.ref("it_helpdesk_asset.view_ticket_asset_history_list").id, "list"),
                      (self.env.ref("it_helpdesk.view_ticket_form").id, "form")],
            "domain": [("asset_id", "=", self.id)],
            "context": {"create": False},
        }
