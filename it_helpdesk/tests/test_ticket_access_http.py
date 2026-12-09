import json

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestTicketAccessHttp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.requester = cls.env["res.users"].create({
            "name": "HTTP requester", "login": "helpdesk.http.requester",
            "password": "test-only-password",
            "groups_id": [Command.set([cls.env.ref("it_helpdesk.group_employee").id])],
            "company_id": cls.env.company.id,
        })
        cls.outsider = cls.env["res.users"].create({
            "name": "HTTP outsider", "login": "helpdesk.http.outsider",
            "password": "test-only-password",
            "groups_id": [Command.set([cls.env.ref("it_helpdesk.group_employee").id])],
            "company_id": cls.env.company.id,
        })
        employee = cls.env["hr.employee"].create({
            "name": "HTTP requester", "user_id": cls.requester.id,
            "company_id": cls.env.company.id,
        })
        cls.ticket = cls.env["it.helpdesk.ticket"].with_user(cls.requester).create({
            "subject": "Private helpdesk subject", "employee_id": employee.id,
        })
        other_company = cls.env["res.company"].create({"name": "HTTP other company"})
        cls.cross_company_ticket = cls.env["it.helpdesk.ticket"].sudo().create({
            "subject": "Other company private subject", "employee_id": employee.id,
            "requester_id": cls.outsider.id, "company_id": other_company.id,
            "name": "HD-HTTP-OTHER", "state": "draft",
        })

    def _rpc(self, method, ids, extra_args=None):
        payload = {"params": {
            "model": "it.helpdesk.ticket", "method": method,
            "args": [ids] + (extra_args or []),
            "kwargs": {"specification": {"name": {}, "subject": {}, "state": {}}} if method == "web_read" else {},
        }}
        response = self.url_open(
            "/web/dataset/call_kw/it.helpdesk.ticket/%s" % method,
            headers={"Content-Type": "application/json"},
            data=json.dumps(payload),
        )
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_web_read_cannot_reveal_another_request(self):
        self.authenticate(self.outsider.login, "test-only-password")
        response = self._rpc("web_read", [self.ticket.id])
        self.assertIn("error", response)
        self.assertNotIn("result", response)
        self.assertNotIn(self.ticket.subject, json.dumps(response))
        self.assertEqual(self.ticket.state, "draft")

    def test_rpc_write_has_uniform_denial_for_hidden_and_missing_ids(self):
        self.authenticate(self.outsider.login, "test-only-password")
        errors = []
        for ticket_id in (self.ticket.id, self.cross_company_ticket.id, 999999999):
            response = self._rpc("write", [ticket_id], [{"subject": "Overwritten"}])
            self.assertNotIn("result", response)
            errors.append(response["error"]["data"]["message"])
        self.assertEqual(errors, ["ไม่สามารถดำเนินการกับรายการนี้ได้"] * 3)
        self.assertEqual(self.ticket.subject, "Private helpdesk subject")
