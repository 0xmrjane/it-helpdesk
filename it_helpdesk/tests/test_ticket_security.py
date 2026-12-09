from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase


DENIED = "ไม่สามารถดำเนินการกับรายการนี้ได้"


class TestTicketSecurity(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env["res.company"].create({"name": "Other Helpdesk Company"})
        cls.employee_group = cls.env.ref("it_helpdesk.group_employee")
        cls.manager_group = cls.env.ref("it_helpdesk.group_dept_manager")
        cls.staff_group = cls.env.ref("it_helpdesk.group_it_staff")
        cls.it_manager_group = cls.env.ref("it_helpdesk.group_it_manager")
        cls.transfer_group = cls.env.ref("it_helpdesk.group_transfer_admin")
        cls.user = cls._user("Helpdesk requester", "helpdesk.requester", [cls.employee_group])
        cls.other_user = cls._user("Other requester", "helpdesk.other", [cls.employee_group])
        cls.multi_role = cls._user("Requester and approver", "helpdesk.multi", [cls.employee_group, cls.manager_group])
        cls.it_staff = cls._user("IT worker", "helpdesk.it.worker", [cls.staff_group])
        cls.it_manager = cls._user("IT manager", "helpdesk.it.manager", [cls.it_manager_group])
        cls.transfer_admin = cls._user("Transfer administrator", "helpdesk.transfer", [cls.transfer_group])
        cls.employee = cls._employee(cls.user, cls.company)
        cls.other_employee = cls._employee(cls.other_user, cls.company)
        cls.multi_employee = cls._employee(cls.multi_role, cls.company)

    @classmethod
    def _user(cls, name, login, groups):
        return cls.env["res.users"].create({
            "name": name, "login": login,
            "groups_id": [Command.set([g.id for g in groups])],
            "company_id": cls.company.id,
            "company_ids": [Command.set([cls.company.id, cls.other_company.id])],
        })

    @classmethod
    def _employee(cls, user, company):
        return cls.env["hr.employee"].create({"name": user.name, "user_id": user.id, "company_id": company.id})

    def _ticket(self, user=None, employee=None):
        user = user or self.user
        employee = employee or self.employee
        return self.env["it.helpdesk.ticket"].with_user(user).create({"subject": "Laptop issue", "employee_id": employee.id})

    def _assert_denied(self, call):
        with self.assertRaises(AccessError) as raised:
            call()
        self.assertEqual(str(raised.exception), DENIED)

    def test_create_and_content_write(self):
        ticket = self._ticket()
        self.assertEqual(ticket.state, "draft")
        self.assertEqual(ticket.requester_id, self.user)
        self.assertEqual(ticket.company_id, self.company)
        self.assertTrue(ticket.name.startswith("HD-"))
        ticket.write({"subject": "Updated"})
        self.assertEqual(ticket.subject, "Updated")

    def test_create_without_employee_field_uses_own_active_employee(self):
        ticket = self.env["it.helpdesk.ticket"].with_user(self.user).create({"subject": "Web form request"})
        self.assertEqual(ticket.employee_id.sudo(), self.employee)
        self.assertEqual(ticket.requester_id, self.user)

    def test_reserved_create_context_write_and_copy(self):
        model = self.env["it.helpdesk.ticket"].with_user(self.user)
        values = {"subject": "Laptop issue", "employee_id": self.employee.id}
        self._assert_denied(lambda: model.create(dict(values, state="closed")))
        self._assert_denied(lambda: model.with_context(default_state="closed").create(values))
        ticket = self._ticket()
        self._assert_denied(lambda: ticket.write({"state": "closed"}))
        self._assert_denied(lambda: ticket.write({"subject": "Bad", "state": "closed"}))
        self.assertEqual(ticket.subject, "Laptop issue")
        self._assert_denied(lambda: ticket.copy())

    def test_every_reserved_field_is_rejected(self):
        model = self.env["it.helpdesk.ticket"].with_user(self.user)
        values = {"subject": "Laptop issue", "employee_id": self.employee.id}
        ticket = self._ticket()
        for field in (
            "name", "requester_id", "company_id", "state", "department_id", "approver_id",
            "approved_by", "approved_at", "assignee_id", "it_priority", "return_reason",
            "reject_reason", "resolution_note", "cancel_type", "cancel_reason",
            "cancelled_by", "cancelled_at", "employee_company_mismatch",
        ):
            with self.subTest(field=field):
                self._assert_denied(lambda field=field: model.create(dict(values, **{field: False})))
                self._assert_denied(lambda field=field: ticket.write({field: False}))
                self._assert_denied(lambda field=field: model.with_context(**{"default_" + field: False}).create(values))
        self._assert_denied(lambda: ticket.write({"employee_id": self.other_employee.id}))

    def test_batch_write_atomic_and_existence_oracle(self):
        own = self._ticket()
        other = self._ticket(self.other_user, self.other_employee)
        model = self.env["it.helpdesk.ticket"].with_user(self.user)
        self._assert_denied(lambda: model.browse([own.id, other.id]).write({"subject": "Changed"}))
        self.assertEqual(own.subject, "Laptop issue")
        for target in (other.id, 999999999):
            self._assert_denied(lambda target=target: model.browse(target).write({"subject": "Changed"}))

    def test_multi_role_or_rule_and_global_company_rule(self):
        own = self._ticket(self.multi_role, self.multi_employee)
        approved = self._ticket()
        approved.sudo().write({"state": "pending_approval", "approver_id": self.multi_role.id})
        visible = self.env["it.helpdesk.ticket"].with_user(self.multi_role).search([("id", "in", [own.id, approved.id])])
        self.assertEqual(set(visible.ids), {own.id, approved.id})
        cross = self.env["it.helpdesk.ticket"].sudo().create({
            "subject": "Cross company", "employee_id": self.employee.id,
            "requester_id": self.multi_role.id, "company_id": self.other_company.id,
            "name": "HD-CROSS", "state": "draft",
        })
        only_first = self.env["it.helpdesk.ticket"].with_user(self.multi_role).with_context(allowed_company_ids=[self.company.id])
        self.assertFalse(only_first.search([("id", "=", cross.id)]))
        self._assert_denied(lambda: only_first.browse(cross.id).write({"subject": "No"}))

    def test_each_role_visibility_and_category_acl(self):
        draft = self._ticket()
        pending = self._ticket()
        pending.sudo().write({"state": "pending_approval", "approver_id": self.multi_role.id})
        queued = self._ticket()
        queued.sudo().write({"state": "queued"})
        assigned = self._ticket()
        assigned.sudo().write({"state": "assigned", "assignee_id": self.it_staff.id})
        moved_employee = self._employee(self.other_user, self.other_company)
        transferred = self.env["it.helpdesk.ticket"].sudo().create({
            "subject": "Transferred", "employee_id": moved_employee.id,
            "requester_id": self.other_user.id, "company_id": self.company.id,
            "name": "HD-TRANSFER", "state": "draft",
        })
        self.assertTrue(transferred.employee_company_mismatch)
        cases = [draft, pending, queued, assigned, transferred]
        expected = (
            (self.multi_role, {pending.id}),
            (self.it_staff, {assigned.id}),
            (self.it_manager, {queued.id, assigned.id}),
            (self.transfer_admin, {transferred.id}),
        )
        for user, wanted in expected:
            with self.subTest(user=user.login):
                visible = self.env["it.helpdesk.ticket"].with_user(user).search([("id", "in", [c.id for c in cases])])
                self.assertEqual(set(visible.ids), wanted)
        category_model = self.env["it.helpdesk.category"]
        self.assertFalse(category_model.with_user(self.it_staff).has_access("create"))
        self.assertTrue(category_model.with_user(self.it_manager).has_access("create"))
