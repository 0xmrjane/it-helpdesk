from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase


DENIED = "ไม่สามารถดำเนินการกับรายการนี้ได้"


class TestTicketWorkflow(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        employee_group = cls.env.ref("it_helpdesk.group_employee")
        manager_group = cls.env.ref("it_helpdesk.group_dept_manager")
        it_manager_group = cls.env.ref("it_helpdesk.group_it_manager")
        cls.requester = cls._user("Workflow requester", "workflow.requester", employee_group)
        cls.manager_a = cls._user("Approver A", "workflow.approver.a", manager_group)
        cls.manager_b = cls._user("Approver B", "workflow.approver.b", manager_group)
        cls.it_manager = cls._user("IT manager", "workflow.it.manager", it_manager_group)
        cls.manager_employee_a = cls.env["hr.employee"].create({"name": "Manager A", "user_id": cls.manager_a.id, "company_id": company.id})
        cls.manager_employee_b = cls.env["hr.employee"].create({"name": "Manager B", "user_id": cls.manager_b.id, "company_id": company.id})
        cls.department_a = cls.env["hr.department"].create({"name": "Department A", "manager_id": cls.manager_employee_a.id, "company_id": company.id})
        cls.department_b = cls.env["hr.department"].create({"name": "Department B", "manager_id": cls.manager_employee_b.id, "company_id": company.id})
        cls.employee = cls.env["hr.employee"].create({
            "name": "Requester", "user_id": cls.requester.id,
            "company_id": company.id, "department_id": cls.department_a.id,
        })

    @classmethod
    def _user(cls, name, login, group):
        return cls.env["res.users"].create({
            "name": name, "login": login, "email": login + "@example.invalid",
            "groups_id": [Command.set([group.id])],
            "company_id": cls.env.company.id,
            "company_ids": [Command.set([cls.env.company.id])],
        })

    def _ticket(self):
        return self.env["it.helpdesk.ticket"].with_user(self.requester).create({
            "subject": "Problem", "employee_id": self.employee.id,
        })

    def _denied(self, operation):
        with self.assertRaises(AccessError) as raised:
            operation()
        self.assertEqual(str(raised.exception), DENIED)

    def test_submit_approve_and_activity(self):
        ticket = self._ticket()
        ticket.action_submit()
        self.assertEqual(ticket.state, "pending_approval")
        self.assertEqual(ticket.approver_id, self.manager_a)
        self.assertEqual(ticket.department_id, self.department_a)
        self.assertTrue(ticket.activity_ids.filtered(lambda a: a.user_id == self.manager_a))
        self._denied(lambda: ticket.action_submit())
        self._denied(lambda: ticket.with_user(self.manager_b).action_approve())
        ticket.with_user(self.manager_a).action_approve()
        self.assertEqual(ticket.sudo().state, "queued")
        self.assertEqual(ticket.sudo().approved_by, self.manager_a)
        self.assertTrue(ticket.sudo().approved_at)
        self.assertFalse(ticket.sudo().activity_ids.filtered(lambda a: a.user_id == self.manager_a))
        self.assertTrue(ticket.sudo().activity_ids.filtered(lambda a: a.user_id == self.it_manager))

    def test_return_reroute_reject_and_wizard(self):
        ticket = self._ticket()
        ticket.action_submit()
        manager_ticket = ticket.with_user(self.manager_a)
        with self.assertRaises(ValidationError):
            manager_ticket.action_return("  ")
        self.assertEqual(ticket.state, "pending_approval")
        action = manager_ticket.action_open_return_wizard()
        self.assertEqual(action["context"]["default_ticket_id"], ticket.id)
        wizard = self.env["it.helpdesk.reason.wizard"].with_user(self.manager_a).create({
            "ticket_id": ticket.id, "action_type": "return", "reason": "Please clarify",
        })
        wizard.action_confirm()
        self.assertEqual(ticket.state, "returned")
        self.employee.sudo().write({"department_id": self.department_b.id})
        ticket.action_submit()
        self.assertEqual(ticket.approver_id, self.manager_b)
        self.assertEqual(ticket.department_id, self.department_b)
        self._denied(lambda: ticket.with_user(self.manager_a).action_approve())
        with self.assertRaises(ValidationError):
            ticket.with_user(self.manager_b).action_reject("\t")
        ticket.with_user(self.manager_b).action_reject("Cannot proceed")
        self.assertEqual(ticket.sudo().state, "rejected")
        self.assertEqual(ticket.sudo().reject_reason, "Cannot proceed")

    def test_invalid_department_keeps_returned_state(self):
        ticket = self._ticket()
        ticket.action_submit()
        ticket.with_user(self.manager_a).action_return("Need details")
        empty_department = self.env["hr.department"].create({"name": "No manager", "company_id": self.env.company.id})
        self.employee.sudo().write({"department_id": empty_department.id})
        self._denied(lambda: ticket.action_submit())
        self.assertEqual(ticket.state, "returned")
        self.assertEqual(ticket.approver_id, self.manager_a)
        self.assertEqual(ticket.department_id, self.department_a)
