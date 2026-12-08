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
        it_staff_group = cls.env.ref("it_helpdesk.group_it_staff")
        transfer_group = cls.env.ref("it_helpdesk.group_transfer_admin")
        cls.other_company = cls.env["res.company"].create({"name": "Transferred company"})
        cls.requester = cls._user("Workflow requester", "workflow.requester", employee_group)
        cls.manager_a = cls._user("Approver A", "workflow.approver.a", manager_group)
        cls.manager_b = cls._user("Approver B", "workflow.approver.b", manager_group)
        cls.it_manager = cls._user("IT manager", "workflow.it.manager", it_manager_group)
        cls.it_staff_a = cls._user("IT worker A", "workflow.it.worker.a", it_staff_group)
        cls.it_staff_b = cls._user("IT worker B", "workflow.it.worker.b", it_staff_group)
        cls.it_manager_staff = cls.env["res.users"].create({
            "name": "IT manager and staff", "login": "workflow.it.self",
            "email": "workflow.it.self@example.invalid",
            "groups_id": [Command.set([it_staff_group.id, it_manager_group.id])],
            "company_id": company.id, "company_ids": [Command.set([company.id])],
        })
        cls.other_company_staff = cls.env["res.users"].create({
            "name": "Other company IT worker", "login": "workflow.it.other",
            "email": "workflow.it.other@example.invalid",
            "groups_id": [Command.set([it_staff_group.id])],
            "company_id": cls.other_company.id,
            "company_ids": [Command.set([cls.other_company.id])],
        })
        cls.transfer_admin = cls._user("Transfer admin", "workflow.transfer", transfer_group)
        cls.transfer_it_manager = cls.env["res.users"].create({
            "name": "Transfer and IT manager", "login": "workflow.transfer.it",
            "email": "workflow.transfer.it@example.invalid",
            "groups_id": [Command.set([transfer_group.id, it_manager_group.id])],
            "company_id": company.id, "company_ids": [Command.set([company.id])],
        })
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

    def test_requester_can_cancel_only_before_queue(self):
        draft = self._ticket()
        draft.action_cancel()
        self.assertEqual(draft.state, "cancelled")
        self.assertEqual(draft.cancel_type, "self")
        self.assertEqual(draft.cancelled_by, self.requester)
        self.assertTrue(draft.cancelled_at)
        self._denied(lambda: draft.action_cancel())
        pending = self._ticket()
        pending.action_submit()
        pending.action_cancel()
        self.assertEqual(pending.state, "cancelled")
        self.assertFalse(pending.activity_ids.filtered(lambda a: a.user_id == self.manager_a))
        queued = self._ticket()
        queued.action_submit()
        queued.with_user(self.manager_a).action_approve()
        self._denied(lambda: queued.action_cancel())

    def test_transfer_admin_cancellation_and_multirole_queue_guard(self):
        pending = self._ticket()
        pending.action_submit()
        admin_ticket = pending.with_user(self.transfer_admin)
        self._denied(lambda: admin_ticket.action_cancel_company_move("Moved"))
        self.employee.sudo().write({"company_id": self.other_company.id})
        self.assertTrue(pending.sudo().employee_company_mismatch)
        with self.assertRaises(ValidationError):
            admin_ticket.action_cancel_company_move("  ")
        self.assertEqual(pending.state, "pending_approval")
        wizard_action = admin_ticket.action_open_cancel_company_move_wizard()
        self.assertEqual(wizard_action["context"]["default_action_type"], "cancel_company_move")
        admin_ticket.action_cancel_company_move("Employee transferred")
        self.assertEqual(pending.sudo().state, "cancelled")
        self.assertEqual(pending.sudo().cancel_type, "admin_company_move")
        self.assertEqual(pending.sudo().cancel_reason, "Employee transferred")
        self.assertTrue(self.env["it.helpdesk.ticket"].with_user(self.transfer_admin).search([("id", "=", pending.id)]))
        self._denied(lambda: admin_ticket.action_cancel_company_move("Again"))
        self.employee.sudo().write({"company_id": self.env.company.id})
        queued = self._ticket()
        queued.action_submit()
        queued.with_user(self.manager_a).action_approve()
        self.employee.sudo().write({"company_id": self.other_company.id})
        self.assertTrue(queued.sudo().employee_company_mismatch)
        self._denied(lambda: queued.with_user(self.transfer_it_manager).action_cancel_company_move("Moved"))

    def test_triage_priority_assignment_and_reassignment(self):
        ticket = self._ticket()
        ticket.action_submit()
        ticket.with_user(self.manager_a).action_approve()
        manager_ticket = ticket.with_user(self.it_manager)
        with self.assertRaises(ValidationError):
            manager_ticket.action_set_priority("urgent")
        manager_ticket.action_set_priority("high")
        self.assertEqual(ticket.sudo().it_priority, "high")
        message_count = len(ticket.sudo().message_ids)
        manager_ticket.action_set_priority("high")
        self.assertEqual(len(ticket.sudo().message_ids), message_count)
        self._denied(lambda: manager_ticket.action_assign(self.manager_a))
        self._denied(lambda: manager_ticket.action_assign(self.other_company_staff))
        self.assertEqual(ticket.sudo().state, "queued")
        manager_ticket.action_assign(self.it_staff_a)
        self.assertEqual(ticket.sudo().state, "assigned")
        self.assertEqual(ticket.sudo().assignee_id, self.it_staff_a)
        self.assertTrue(ticket.sudo().activity_ids.filtered(lambda a: a.user_id == self.it_staff_a))
        self._denied(lambda: manager_ticket.action_assign(self.it_staff_b))
        before_messages = len(ticket.sudo().message_ids)
        before_activities = len(ticket.sudo().activity_ids)
        manager_ticket.action_reassign(self.it_staff_a)
        self.assertEqual(len(ticket.sudo().message_ids), before_messages)
        self.assertEqual(len(ticket.sudo().activity_ids), before_activities)
        manager_ticket.action_reassign(self.it_staff_b)
        self.assertEqual(ticket.sudo().state, "assigned")
        self.assertEqual(ticket.sudo().assignee_id, self.it_staff_b)
        self.assertFalse(ticket.sudo().activity_ids.filtered(lambda a: a.user_id == self.it_staff_a))
        self.assertTrue(ticket.sudo().activity_ids.filtered(lambda a: a.user_id == self.it_staff_b))
        ticket.sudo().write({"state": "in_progress"})
        manager_ticket.action_reassign(self.it_staff_a)
        self.assertEqual(ticket.sudo().state, "in_progress")
        self.assertEqual(ticket.sudo().assignee_id, self.it_staff_a)

    def test_self_assign_requires_both_roles(self):
        ticket = self._ticket()
        ticket.action_submit()
        ticket.with_user(self.manager_a).action_approve()
        self._denied(lambda: ticket.with_user(self.it_staff_a).action_assign(self.it_staff_a))
        ticket.with_user(self.it_manager_staff).action_assign(self.it_manager_staff)
        self.assertEqual(ticket.sudo().assignee_id, self.it_manager_staff)

    def test_start_close_and_no_shortcuts(self):
        ticket = self._ticket()
        ticket.action_submit()
        ticket.with_user(self.manager_a).action_approve()
        self._denied(lambda: ticket.with_user(self.it_manager).action_close("Resolved"))
        ticket.with_user(self.it_manager).action_assign(self.it_staff_a)
        staff_ticket = ticket.with_user(self.it_staff_a)
        self._denied(lambda: staff_ticket.action_close("Resolved"))
        self._denied(lambda: ticket.with_user(self.it_staff_b).action_start())
        staff_ticket.action_start()
        self.assertEqual(ticket.sudo().state, "in_progress")
        self._denied(lambda: staff_ticket.action_start())
        with self.assertRaises(ValidationError):
            staff_ticket.action_close("  ")
        self.assertEqual(ticket.sudo().state, "in_progress")
        action = staff_ticket.action_open_close_wizard()
        self.assertEqual(action["context"]["default_ticket_id"], ticket.id)
        wizard = self.env["it.helpdesk.close.wizard"].with_user(self.it_staff_a).create({
            "ticket_id": ticket.id, "resolution_note": "Replaced cable",
        })
        wizard.action_confirm()
        self.assertEqual(ticket.sudo().state, "closed")
        self.assertEqual(ticket.sudo().resolution_note, "Replaced cable")
        self.assertFalse(ticket.sudo().activity_ids.filtered(lambda a: a.user_id == self.it_staff_a))
        self._denied(lambda: staff_ticket.action_start())
        self._denied(lambda: staff_ticket.action_close("Again"))
        self._denied(lambda: ticket.action_cancel())

    def test_reserved_payload_on_returned_ticket_is_atomic(self):
        ticket = self._ticket()
        ticket.action_submit()
        ticket.with_user(self.manager_a).action_return("Add more details")
        self._denied(lambda: ticket.write({"subject": "Tampered", "state": "queued"}))
        self.assertEqual(ticket.subject, "Problem")
        self.assertEqual(ticket.state, "returned")
