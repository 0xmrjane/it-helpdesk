from unittest import mock

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase

from odoo.addons.it_helpdesk.models import ticket as ticket_module


DENIED = "ไม่สามารถดำเนินการกับรายการนี้ได้"


class TestTicketExtensionPoints(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.user = cls.env["res.users"].create({
            "name": "Extension requester", "login": "helpdesk.ext.requester",
            "groups_id": [Command.set([cls.env.ref("it_helpdesk.group_employee").id])],
            "company_id": cls.company.id, "company_ids": [Command.set([cls.company.id])],
        })
        cls.employee = cls.env["hr.employee"].create({
            "name": cls.user.name, "user_id": cls.user.id, "company_id": cls.company.id,
        })

    def _ticket(self):
        return self.env["it.helpdesk.ticket"].with_user(self.user).create({
            "subject": "Printer issue", "employee_id": self.employee.id,
        })

    def _assert_denied(self, call):
        with self.assertRaises(AccessError) as raised:
            call()
        self.assertEqual(str(raised.exception), DENIED)

    def test_extension_sets_are_fresh_copies(self):
        ticket = self.env["it.helpdesk.ticket"]
        create_fields = ticket._create_allowed_fields()
        write_fields = ticket._write_allowed_fields()
        reserved = ticket._reserved_fields()
        create_fields.add("state")
        write_fields.add("state")
        reserved.discard("state")
        self.assertEqual(ticket._create_allowed_fields(), ticket_module.CREATE_ALLOWED_FIELDS)
        self.assertEqual(ticket._write_allowed_fields(), ticket_module.WRITE_ALLOWED_FIELDS)
        self.assertEqual(ticket._reserved_fields(), ticket_module.RESERVED_FIELDS)
        self.assertNotIn("state", ticket_module.CREATE_ALLOWED_FIELDS)
        self.assertNotIn("state", ticket_module.WRITE_ALLOWED_FIELDS)
        self.assertIn("state", ticket_module.RESERVED_FIELDS)

    def test_allowed_content_still_creates_and_writes(self):
        ticket = self._ticket()
        self.assertEqual(ticket.state, "draft")
        ticket.write({"subject": "Printer issue updated", "requested_urgency": "high"})
        self.assertEqual(ticket.subject, "Printer issue updated")
        self.assertEqual(ticket.requested_urgency, "high")

    def test_forged_fields_are_denied_on_create(self):
        for field, value in [("state", "queued"), ("requester_id", self.env.user.id), ("it_priority", "critical")]:
            with self.subTest(field=field):
                self._assert_denied(lambda f=field, v=value: self.env["it.helpdesk.ticket"].with_user(self.user).create({
                    "subject": "Forged", "employee_id": self.employee.id, f: v,
                }))

    def test_reserved_default_context_is_denied_on_create(self):
        for field in ("state", "assignee_id", "employee_id"):
            with self.subTest(field=field):
                self._assert_denied(lambda f=field: self.env["it.helpdesk.ticket"].with_user(self.user)
                                    .with_context(**{"default_%s" % f: False}).create({
                                        "subject": "Forged default", "employee_id": self.employee.id,
                                    }))

    def test_forged_fields_are_denied_on_write(self):
        ticket = self._ticket()
        self._assert_denied(lambda: ticket.write({"state": "queued"}))
        self._assert_denied(lambda: ticket.write({"subject": "ok", "assignee_id": self.user.id}))
        self.assertEqual(ticket.state, "draft")
        self.assertFalse(ticket.assignee_id)

    def test_prepare_create_hook_receives_prepared_values(self):
        seen = []

        def hook(record, prepared):
            seen.append(list(prepared))
            return prepared

        with mock.patch.object(ticket_module.HelpdeskTicket, "_prepare_trusted_create_values", autospec=True, side_effect=hook):
            ticket = self._ticket()
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0]["state"], "draft")
        self.assertEqual(seen[0][0]["requester_id"], self.user.id)
        self.assertEqual(ticket.state, "draft")

    def test_prepare_write_hook_skipped_on_mail_only_write(self):
        ticket = self._ticket()
        with mock.patch.object(ticket_module.HelpdeskTicket, "_prepare_trusted_write_values", autospec=True,
                               side_effect=lambda record, vals: vals) as hook:
            ticket.write({"message_follower_ids": []})
            hook.assert_not_called()
            ticket.write({"subject": "Changed"})
            hook.assert_called_once()
        self.assertEqual(ticket.subject, "Changed")

    def test_hooks_do_not_shadow_odoo_orm_preparation(self):
        # Odoo core's BaseModel._prepare_create_values(vals_list) runs field preparation
        # inside create(); the addon's trusted hooks must use different names.
        self.assertNotIn("_prepare_create_values", ticket_module.HelpdeskTicket.__dict__)
        self.assertNotIn("_prepare_write_values", ticket_module.HelpdeskTicket.__dict__)
        self.assertIn("_prepare_trusted_create_values", ticket_module.HelpdeskTicket.__dict__)
        self.assertIn("_prepare_trusted_write_values", ticket_module.HelpdeskTicket.__dict__)
        orm_prepare = type(self.env["it.helpdesk.ticket"])._prepare_create_values
        self.assertTrue(orm_prepare.__qualname__.startswith("BaseModel."), orm_prepare.__qualname__)
