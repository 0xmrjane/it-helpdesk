from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase

DENIED = "ไม่สามารถดำเนินการกับรายการนี้ได้"


class TestAsset(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env["res.company"].create({"name": "Asset Other Company"})
        g = cls.env.ref
        cls.employee_group = g("it_helpdesk.group_employee")
        cls.staff_group = g("it_helpdesk.group_it_staff")
        cls.manager_group = g("it_helpdesk.group_it_manager")
        cls.requester = cls._user("Asset requester", "asset.requester", [cls.employee_group], [cls.company])
        cls.other_requester = cls._user("Other requester", "asset.other", [cls.employee_group], [cls.company])
        cls.both_companies_holder = cls._user("Multi holder", "asset.multi", [], [cls.company, cls.other_company])
        cls.it_staff = cls._user("Asset IT staff", "asset.staff", [cls.staff_group], [cls.company, cls.other_company])
        cls.it_manager = cls._user("Asset IT manager", "asset.manager", [cls.manager_group], [cls.company, cls.other_company])
        cls.plain_user = cls._user("Plain user", "asset.plain", [], [cls.company])
        cls.both = [cls.company.id, cls.other_company.id]

    @classmethod
    def _user(cls, name, login, groups, companies):
        return cls.env["res.users"].create({
            "name": name, "login": login,
            "groups_id": [Command.set([x.id for x in groups])],
            "company_id": companies[0].id,
            "company_ids": [Command.set([c.id for c in companies])],
        })

    def _model(self, user, companies=None):
        return self.env["it.helpdesk.asset"].with_user(user).with_context(
            allowed_company_ids=companies or [self.company.id])

    def _asset(self, holder, company=None, serial=None, **extra):
        company = company or self.company
        return self.env["it.helpdesk.asset"].create(dict(
            name="Laptop", company_id=company.id, holder_user_id=holder.id, serial=serial, **extra))

    def _assert_denied(self, call):
        with self.assertRaises(AccessError) as raised:
            call()
        self.assertEqual(str(raised.exception), DENIED)

    # ---- serial normalization and uniqueness ----

    def test_serial_normalized_on_create_and_write(self):
        asset = self._asset(self.requester, serial="  ab-12 \t")
        self.assertEqual(asset.serial, "AB-12")
        asset.write({"serial": " xy-9 "})
        self.assertEqual(asset.serial, "XY-9")

    def test_blank_serials_are_null_and_coexist(self):
        created = self.env["it.helpdesk.asset"]
        for raw in (None, "", "   "):
            asset = self._asset(self.requester, serial=raw)
            self.assertFalse(asset.serial)
            created |= asset
        self.env.cr.execute("SELECT serial FROM it_helpdesk_asset WHERE id IN %s", (tuple(created.ids),))
        self.assertEqual(self.env.cr.fetchall(), [(None,), (None,), (None,)])
        rows = self.env["it.helpdesk.asset"].search([("company_id", "=", self.company.id), ("serial", "=", False)])
        self.assertGreaterEqual(len(rows), 3)

    def test_duplicate_serial_in_batch_create_rejected(self):
        with self.assertRaises(ValidationError):
            self.env["it.helpdesk.asset"].create([
                {"name": "A", "company_id": self.company.id, "holder_user_id": self.requester.id, "serial": "BATCH-1"},
                {"name": "B", "company_id": self.company.id, "holder_user_id": self.requester.id, "serial": " batch-1 "},
            ])
        self.assertEqual(self.env["it.helpdesk.asset"].search_count([("serial", "=", "BATCH-1")]), 0)

    def test_duplicate_serial_in_batch_write_rejected(self):
        a = self._asset(self.requester, serial="W-1")
        b = self._asset(self.requester, serial="W-2")
        with self.assertRaises(ValidationError):
            (a | b).write({"serial": " w-same "})
        self.assertEqual(a.serial, "W-1")
        self.assertEqual(b.serial, "W-2")

    def test_duplicate_serial_same_company_rejected_after_normalization(self):
        self._asset(self.requester, serial="DUP-1")
        with self.assertRaises(ValidationError):
            self._asset(self.requester, serial="  dup-1 ")

    def test_same_serial_allowed_in_other_company(self):
        self._asset(self.requester, serial="SHARED-1")
        other = self._asset(self.both_companies_holder, company=self.other_company, serial="SHARED-1")
        self.assertEqual(other.serial, "SHARED-1")

    def test_archived_duplicate_still_blocks_serial(self):
        old = self._asset(self.requester, serial="ARCH-1")
        old.active = False
        with self.assertRaises(ValidationError):
            self._asset(self.requester, serial="arch-1")

    # ---- data rules ----

    def test_holder_must_belong_to_asset_company(self):
        with self.assertRaises(ValidationError):
            self._asset(self.requester, company=self.other_company)

    def test_warranty_before_assigned_date_rejected(self):
        with self.assertRaises(ValidationError):
            self._asset(self.requester, assigned_date="2026-06-01", warranty_until="2026-05-31")

    def test_company_is_immutable_for_ordinary_users(self):
        asset = self._asset(self.both_companies_holder, company=self.company)
        self._assert_denied(lambda: self._model(self.it_manager, self.both).browse(asset.id).write(
            {"company_id": self.other_company.id}))
        self.assertEqual(asset.company_id, self.company)

    # ---- ACL and record rules ----

    def test_user_without_helpdesk_group_cannot_read(self):
        self._asset(self.requester)
        with self.assertRaises(AccessError):
            self._model(self.plain_user).search([])

    def test_employee_sees_only_current_holder_assets(self):
        mine = self._asset(self.requester, serial="E-1")
        theirs = self._asset(self.other_requester, serial="E-2")
        visible = self._model(self.requester).search([])
        self.assertIn(mine, visible)
        self.assertNotIn(theirs, visible)

    def test_employee_cannot_create_or_edit(self):
        mine = self._asset(self.requester)
        with self.assertRaises(AccessError):
            self._model(self.requester).create(
                {"name": "Sneak", "company_id": self.company.id, "holder_user_id": self.requester.id})
        with self.assertRaises(AccessError):
            self._model(self.requester).browse(mine.id).write({"name": "Hacked"})

    def test_it_staff_reads_but_cannot_write(self):
        asset = self._asset(self.requester)
        self.assertIn(asset, self._model(self.it_staff).search([]))
        with self.assertRaises(AccessError):
            self._model(self.it_staff).create(
                {"name": "Staff", "company_id": self.company.id, "holder_user_id": self.requester.id})
        with self.assertRaises(AccessError):
            self._model(self.it_staff).browse(asset.id).write({"name": "Staff edit"})

    def test_it_manager_manages_assets_in_allowed_company(self):
        asset = self._model(self.it_manager).create(
            {"name": "Printer", "company_id": self.company.id, "holder_user_id": self.requester.id})
        self._model(self.it_manager).browse(asset.id).write({"holder_user_id": self.other_requester.id})
        self.assertEqual(asset.holder_user_id, self.other_requester)

    def test_cross_company_asset_hidden_when_company_not_enabled(self):
        in_other = self._asset(self.both_companies_holder, company=self.other_company)
        self.assertIn(in_other, self._model(self.it_manager, self.both).search([]))
        self.assertNotIn(in_other, self._model(self.it_manager, [self.company.id]).search([]))

    def test_unlink_denied_but_archive_allowed(self):
        asset = self._asset(self.requester)
        with self.assertRaises(AccessError):
            self._model(self.it_manager).browse(asset.id).unlink()
        self._model(self.it_manager).browse(asset.id).write({"active": False})
        self.assertFalse(asset.active)
