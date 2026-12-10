from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


DENIED = "ไม่สามารถดำเนินการกับรายการนี้ได้"


class HelpdeskTicket(models.Model):
    _inherit = "it.helpdesk.ticket"

    asset_id = fields.Many2one("it.helpdesk.asset", ondelete="restrict", index=True, copy=False)

    def _create_allowed_fields(self):
        return super()._create_allowed_fields() | {"asset_id"}

    def _write_allowed_fields(self):
        return super()._write_allowed_fields() | {"asset_id"}

    def _check_selected_asset(self, asset_id, company_id, requester_id):
        if not asset_id:
            return
        asset = self.env["it.helpdesk.asset"].search([
            ("id", "=", asset_id), ("active", "=", True),
            ("company_id", "=", company_id), ("holder_user_id", "=", requester_id),
        ], limit=1)
        if not asset:
            raise AccessError(DENIED)

    def _prepare_trusted_create_values(self, prepared):
        prepared = super()._prepare_trusted_create_values(prepared)
        for values in prepared:
            if values.get("asset_id"):
                self._check_selected_asset(values["asset_id"], values["company_id"], values["requester_id"])
        return prepared

    def _prepare_trusted_write_values(self, vals):
        vals = super()._prepare_trusted_write_values(vals)
        if "asset_id" in vals and vals["asset_id"]:
            for ticket in self:
                self._check_selected_asset(vals["asset_id"], ticket.company_id.id, ticket.requester_id.id)
        return vals

    @api.constrains("asset_id", "company_id")
    def _check_asset_company(self):
        for ticket in self:
            if ticket.asset_id and ticket.asset_id.sudo().company_id != ticket.company_id:
                raise ValidationError(_("Ticket and equipment must belong to the same company."))

    def action_open_asset(self):
        self.ensure_one()
        self.check_access("read")
        if not self.asset_id:
            raise AccessError(DENIED)
        self.asset_id.check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": _("Equipment"),
            "res_model": "it.helpdesk.asset",
            "res_id": self.asset_id.id,
            "view_mode": "form",
            "target": "current",
        }
