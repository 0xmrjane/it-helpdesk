from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase


DENIED = "ไม่สามารถดำเนินการกับรายการนี้ได้"


class TestTicketAsset(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env["res.company"].create({"name": "Ticket asset other company"})
        employee_group = cls.env.ref("it_helpdesk.group_employee")
        manager_group = cls.env.ref("it_helpdesk.group_it_manager")
        cls.requester = cls._user("Ticket asset requester", "ticket.asset.requester", employee_group,
                                  [cls.company, cls.other_company])
        cls.other_requester = cls._user("Other ticket requester", "ticket.asset.other", employee_group,
                                        [cls.company])
        cls.it_manager = cls._user("Ticket asset IT manager", "ticket.asset.manager", manager_group,
                                   [cls.company])
        cls.employee = cls.env["hr.employee"].create({
            "name": "Ticket asset employee", "user_id": cls.requester.id,
            "company_id": cls.company.id,
        })
        cls.other_employee = cls.env["hr.employee"].create({
            "name": "Other ticket asset employee", "user_id": cls.other_requester.id,
            "company_id": cls.company.id,
        })
        assets = cls.env["it.helpdesk.asset"]
        cls.mine = assets.create({"name": "My laptop", "company_id": cls.company.id,
                                  "holder_user_id": cls.requester.id})
        cls.theirs = assets.create({"name": "Other laptop", "company_id": cls.company.id,
                                    "holder_user_id": cls.other_requester.id})
        cls.other_company_asset = assets.create({"name": "Other company laptop",
                                                  "company_id": cls.other_company.id,
                                                  "holder_user_id": cls.requester.id})

    @classmethod
    def _user(cls, name, login, group, companies):
        return cls.env["res.users"].create({
            "name": name, "login": login,
            "groups_id": [Command.set([group.id])],
            "company_id": companies[0].id,
            "company_ids": [Command.set([c.id for c in companies])],
        })

    def _ticket_model(self):
        return self.env["it.helpdesk.ticket"].with_user(self.requester).with_context(
            allowed_company_ids=[self.company.id, self.other_company.id])

    def _ticket(self, **vals):
        return self._ticket_model().create(dict(subject="Broken laptop", employee_id=self.employee.id, **vals))

    def _assert_denied(self, call):
        with self.assertRaises(AccessError) as raised:
            call()
        self.assertEqual(str(raised.exception), DENIED)

    def test_requester_links_own_asset_on_create_and_draft_write(self):
        ticket = self._ticket(asset_id=self.mine.id)
        self.assertEqual(ticket.asset_id, self.mine)
        ticket.write({"asset_id": False})
        self.assertFalse(ticket.asset_id)
        ticket.write({"asset_id": self.mine.id})
        self.assertEqual(ticket.asset_id, self.mine)

    def test_other_holder_and_other_company_rejected_on_create_and_write(self):
        ticket = self._ticket()
        for asset in (self.theirs, self.other_company_asset):
            self._assert_denied(lambda: self._ticket(asset_id=asset.id))
            self._assert_denied(lambda: ticket.write({"asset_id": asset.id}))
            self.assertFalse(ticket.asset_id)

    def test_missing_and_inactive_assets_rejected(self):
        ticket = self._ticket()
        self.mine.write({"active": False})
        for asset_id in (self.mine.id, 999999999):
            self._assert_denied(lambda: ticket.write({"asset_id": asset_id}))
        self.assertFalse(ticket.asset_id)

    def test_link_changes_only_in_draft_or_returned(self):
        ticket = self._ticket(asset_id=self.mine.id)
        ticket.sudo().write({"state": "returned"})
        ticket.write({"asset_id": False})
        ticket.write({"asset_id": self.mine.id})
        for state in ("pending_approval", "queued", "assigned", "in_progress", "closed"):
            ticket.sudo().write({"state": state})
            self._assert_denied(lambda: ticket.write({"asset_id": False}))
            self.assertEqual(ticket.asset_id, self.mine)

    def test_reserved_workflow_payload_stays_atomic(self):
        ticket = self._ticket()
        self._assert_denied(lambda: ticket.write({"asset_id": self.mine.id, "state": "queued"}))
        self.assertFalse(ticket.asset_id)
        self.assertEqual(ticket.state, "draft")

    def test_sudo_still_rejects_cross_company_link(self):
        ticket = self._ticket()
        with self.assertRaises(ValidationError):
            ticket.sudo().write({"asset_id": self.other_company_asset.id})
        self.assertFalse(ticket.asset_id)

    def test_open_asset_checks_both_ticket_and_asset_access(self):
        ticket = self._ticket(asset_id=self.mine.id)
        action = ticket.action_open_asset()
        self.assertEqual(action["res_id"], self.mine.id)
        with self.assertRaises(AccessError):
            ticket.with_user(self.other_requester).with_context(
                allowed_company_ids=[self.company.id]).action_open_asset()
        self.mine.write({"holder_user_id": self.other_requester.id})
        with self.assertRaises(AccessError):
            ticket.action_open_asset()

    def test_history_uses_ticket_record_rules(self):
        mine = self._ticket(asset_id=self.mine.id)
        hidden = self.env["it.helpdesk.ticket"].sudo().create({
            "name": "HD-PRIOR-HOLDER", "subject": "Prior holder's private request",
            "employee_id": self.other_employee.id,
            "requester_id": self.other_requester.id,
            "company_id": self.company.id,
            "asset_id": self.mine.id,
            "state": "draft",
        })
        asset = self.mine.with_user(self.requester).with_context(allowed_company_ids=[self.company.id])
        action = asset.action_open_ticket_history()
        self.assertEqual(action["domain"], [("asset_id", "=", self.mine.id)])
        visible = self._ticket_model().search(action["domain"])
        self.assertIn(mine, visible)
        self.assertNotIn(hidden, visible)
        self.assertEqual(asset.visible_ticket_count, 1)

        manager_asset = self.mine.with_user(self.it_manager).with_context(allowed_company_ids=[self.company.id])
        manager_action = manager_asset.action_open_ticket_history()
        manager_visible = self.env["it.helpdesk.ticket"].with_user(self.it_manager).with_context(
            allowed_company_ids=[self.company.id]).search(manager_action["domain"])
        self.assertNotIn(hidden, manager_visible)
        self.assertEqual(manager_asset.visible_ticket_count, 0)
        hidden.sudo().write({"state": "queued"})
        self.assertIn(hidden, self.env["it.helpdesk.ticket"].with_user(self.it_manager).with_context(
            allowed_company_ids=[self.company.id]).search(manager_action["domain"]))

        with self.assertRaises(AccessError):
            self.mine.with_user(self.other_requester).with_context(
                allowed_company_ids=[self.company.id]).action_open_ticket_history()

    def test_history_list_does_not_replace_default_ticket_list(self):
        default_view = self.env["it.helpdesk.ticket"].with_user(self.requester).get_view(view_type="list")
        self.assertEqual(default_view["id"], self.env.ref("it_helpdesk.view_ticket_list").id)
        self.assertNotIn('create="0"', default_view["arch"])
