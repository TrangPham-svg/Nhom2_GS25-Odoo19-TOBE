from datetime import timedelta
from pathlib import Path
from runpy import run_path
from unittest.mock import patch
from uuid import uuid4

from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, MissingError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user
from odoo.tools.safe_eval import safe_eval


@tagged("post_install", "-at_install", "gs25_date_check_numbering")
class TestDateCheckNumbering(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.records = cls.env["gs25.date.check.record"]
        cls.sequence = cls.env.ref("gs25_date_check.seq_gs25_date_check_record")

        user_group = "gs25_date_check.group_gs25_date_check_user,stock.group_stock_user"
        manager_group = "gs25_date_check.group_gs25_date_check_manager,stock.group_stock_user"
        cls.staff = new_test_user(cls.env, login="gs25_numbering_staff", groups=user_group)
        cls.other_staff = new_test_user(cls.env, login="gs25_numbering_other", groups=user_group)
        cls.manager = new_test_user(cls.env, login="gs25_numbering_manager", groups=manager_group)

        company = cls.env.company
        warehouses = cls.env["stock.warehouse"]
        warehouse = warehouses.search([("code", "=", "NVT"), ("company_id", "=", company.id)], limit=1)
        warehouse = warehouse or warehouses.create({"name": "Kho Date Check fixture", "code": "NVT",
                                                     "company_id": company.id})
        if "gs25_store_warehouse_id" in company._fields:
            company.gs25_store_warehouse_id = warehouse
        cls.location = warehouse.lot_stock_id

        product = cls.env["product.product"].create({
            "name": "GS25 Sequence Test", "type": "consu",
            "is_storable": True, "tracking": "lot", "company_id": company.id,
        })
        cls.lot = cls.env["stock.lot"].create({
            "name": "GS25-DC-NUMBERING-TEST", "product_id": product.id, "company_id": company.id,
        })
        cls.env["stock.quant"]._update_available_quantity(product, cls.location, 20, lot_id=cls.lot)

    def setUp(self):
        super().setUp()
        # PostgreSQL không hoàn lại số của Sequence standard khi rollback test.
        self.sequence_next = self.enterContext(patch.object(
            type(self.sequence), "next_by_id", side_effect=lambda: f"DC-{uuid4().int}",
        ))

    def _new_draft(self, **values):
        record = self.records.with_user(self.staff).create({
            "lot_id": self.lot.id, "checked_quantity": 1,
            "quality_result": "good", "proposed_action": "monitor", **values,
        })
        record._gs25_workflow_write({"inspection_required": False})
        return record

    def _assign_legacy_code(self, record):
        # Mô phỏng bản ghi được cấp mã lúc tạo trước phiên bản này.
        code = f"DC-{uuid4().int}"
        record.flush_recordset(["name"])
        self.env.cr.execute(
            "UPDATE gs25_date_check_record SET name = %s WHERE id = %s",
            (code, record.id),
        )
        record.invalidate_recordset(["name"])
        record.modified(["name"])
        return code

    def _return_for_details(self, record):
        manager_record = record.with_user(self.manager)
        manager_record.write({"return_reason": "Bổ sung kết quả kiểm tra"})
        manager_record.action_return_to_draft()

    def test_drafts_store_null_and_ignore_client_code(self):
        self.env.cr.execute("""
            SELECT attnotnull FROM pg_attribute
            WHERE attrelid = 'gs25_date_check_record'::regclass AND attname = 'name'
        """)
        self.assertEqual(self.env.cr.fetchone(), (False,))
        self.env.cr.execute("""
            SELECT pg_get_constraintdef(oid) FROM pg_constraint
            WHERE conrelid = 'gs25_date_check_record'::regclass
              AND conname = 'gs25_date_check_record_unique_name'
        """)
        self.assertEqual(self.env.cr.fetchone(), ("UNIQUE (name)",))
        records = self.records.with_user(self.staff).with_context(default_name="DC-999").create([
            {"lot_id": self.lot.id, "checked_quantity": 1, "name": "DC-998", "has_been_submitted": True},
            {"lot_id": self.lot.id, "checked_quantity": 1},
        ])
        records.flush_recordset(["name"])
        self.env.cr.execute(
            "SELECT name FROM gs25_date_check_record WHERE id IN %s ORDER BY id",
            (tuple(records.ids),),
        )
        self.assertEqual(self.env.cr.fetchall(), [(None,), (None,)])
        self.assertFalse(any(records.mapped("has_been_submitted")))
        self.assertEqual(len(set(records.mapped("display_name"))), 2)
        self.assertTrue(all(label.startswith("Phiếu chưa cấp mã") for label in records.mapped("display_name")))
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            records.write({"name": "DC-997"})
        self.sequence_next.assert_not_called()

    def test_batch_validation_happens_before_first_allocation(self):
        valid = self._new_draft()
        invalid = self._new_draft(checked_quantity=21)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            (valid | invalid).action_submit()
        self.assertEqual(valid.state, "draft")
        self.assertFalse(valid.name)
        self.sequence_next.assert_not_called()

    def test_first_submission_assigns_code_and_resubmission_keeps_it(self):
        record = self._new_draft()
        record.action_submit()
        code = record.name
        self.assertEqual(record.state, "waiting")
        self.assertTrue(record.has_been_submitted)
        self.assertTrue(code.startswith("DC-"))
        self.assertEqual(record.display_name, code)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            record.action_submit()
        self._return_for_details(record)
        self.assertEqual(record.state, "draft")
        self.assertEqual(record.name, code)
        self.assertTrue(record.returned_date)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            record.write({"has_been_submitted": False})
        record.write({"note": "Đã bổ sung"})
        record.action_submit()
        self.assertEqual(record.name, code)
        self.sequence_next.assert_called_once()

    def test_rc7_bare_date_check_role_creates_and_submits_without_scrap_access(self):
        employee = new_test_user(self.env, login="rc7_date_check_only",
                                 groups="gs25_date_check.group_gs25_date_check_user")
        self.assertFalse(employee.has_group("stock.group_stock_user"))
        self.assertFalse(self.env["stock.scrap"].with_user(employee).has_access("read"))
        self.location.name = "Tồn bán RC7 sau đổi tên"
        self.assertEqual(self.lot.with_user(employee).gs25_nvt_quantity, 20)
        record = self.records.with_user(employee).with_context(default_scrap_ids=[(5, 0, 0)]).create({
            "lot_id": self.lot.id, "checked_quantity": 1, "quality_result": "good", "proposed_action": "monitor",
        })
        self.assertFalse(record.sudo().scrap_ids)
        self.assertTrue(record.can_delete_draft)
        self.assertFalse(record.name)
        record.action_gs25_take_snapshot()
        for line in record.current_inspection_line_ids:
            line.write({"counted_qty": max(line.system_qty, 0), "counted": True})
        record.action_submit()
        self.assertEqual(record.state, "waiting")
        with self.assertRaises(AccessError):
            record.action_approve()

    def test_rc7_stock_tree_and_company_record_rule(self):
        company = self.env.company
        child, outside = self.env["stock.location"].create([
            {"name": "Kệ RC7", "usage": "internal", "location_id": self.location.id, "company_id": company.id},
            {"name": "Biệt lập RC7", "usage": "internal", "location_id": self.location.location_id.id,
             "company_id": company.id},
        ])
        for location, quantity in ((child, 4), (outside, 7)):
            self.env["stock.quant"]._update_available_quantity(self.lot.product_id, location, quantity, lot_id=self.lot)
        self.assertEqual(self.lot.gs25_nvt_quantity, 24)
        case = self._new_draft()
        self.assertEqual(case.company_id, company)
        other = self.env["res.company"].create({"name": "RC7 Date Check ngoài công ty"})
        outside_manager = new_test_user(self.env, login="rc7_dc_outside",
                                        groups="gs25_date_check.group_gs25_date_check_manager",
                                        company_id=other.id, company_ids=[(6, 0, other.ids)])
        foreign_case = case.with_user(outside_manager).with_context(allowed_company_ids=other.ids)
        self.assertFalse(foreign_case.has_access("read"))
        self.assertFalse(foreign_case.search([("id", "=", case.id)]))

    def test_rc7_legacy_migration_preserves_code_and_history(self):
        old = self._new_draft()
        code = self._assign_legacy_code(old)
        old.flush_recordset()
        self.env.cr.execute("UPDATE gs25_date_check_record SET company_id = NULL WHERE id = %s", (old.id,))
        old.invalidate_recordset(["company_id"])
        migration = Path(__file__).resolve().parents[1] / "migrations" / "19.0.9.0.0" / "pre-migration.py"
        run_path(str(migration))["migrate"](self.env.cr, "19.0.8.0.0")
        old.invalidate_recordset(["company_id"])
        self.assertEqual((old.name, old.state, old.lot_id, old.company_id),
                         (code, "draft", self.lot, self.env.company))
        self.sequence_next.assert_not_called()

    def test_multiple_records_receive_distinct_codes(self):
        records = self._new_draft() | self._new_draft()
        records.action_submit()
        self.assertEqual(records.mapped("state"), ["waiting", "waiting"])
        self.assertEqual(len(set(records.mapped("name"))), 2)
        self.assertEqual(self.sequence_next.call_count, 2)

    def test_eligible_legacy_drafts_keep_code_or_can_be_deleted(self):
        record = self._new_draft()
        code = self._assign_legacy_code(record)
        record.action_submit()
        self.assertEqual(record.name, code)
        self.assertTrue(record.has_been_submitted)

        deletable = self._new_draft()
        self._assign_legacy_code(deletable)
        self.assertTrue(deletable.can_delete_draft)
        deletable.action_delete_draft()
        self.assertFalse(deletable.exists())
        self.sequence_next.assert_not_called()

    def test_access_and_returned_legacy_history_block_batch_unlink(self):
        fresh = self._new_draft()
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            fresh.with_user(self.other_staff).unlink()

        returned = self._new_draft()
        self._assign_legacy_code(returned)
        returned.action_submit()
        self._return_for_details(returned)
        # Phiếu được trả lại trước phiên bản này chưa có cờ gửi mới.
        returned.flush_recordset(["has_been_submitted"])
        self.env.cr.execute(
            "UPDATE gs25_date_check_record SET has_been_submitted = FALSE WHERE id = %s",
            (returned.id,),
        )
        returned.invalidate_recordset(["has_been_submitted"])
        returned.modified(["has_been_submitted"])
        self.assertFalse(returned.can_delete_draft)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            (fresh | returned).with_user(self.manager).unlink()
        self.assertEqual(len((fresh | returned).exists()), 2)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            returned.unlink()
        fresh.with_user(self.manager).unlink()
        self.assertFalse(fresh.exists())
        self.sequence_next.assert_not_called()

    def test_stale_delete_after_submit_and_stale_submit_after_delete(self):
        submitted = self._new_draft()
        stale_delete = submitted.with_user(self.staff)
        self.assertTrue(stale_delete.can_delete_draft)
        submitted.action_submit()
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            stale_delete.unlink()
        self.assertTrue(submitted.exists())

        deleted = self._new_draft()
        stale_submit = deleted.with_user(self.staff)
        deleted.unlink()
        try:
            with self.env.cr.savepoint():
                stale_submit.action_submit()
        except (AccessError, MissingError):
            pass
        else:
            self.fail("Deleted draft was submitted from a stale recordset")
        self.sequence_next.assert_called_once()

    def test_cancel_keeps_audit_and_existing_code_without_allocation(self):
        draft = self._new_draft()
        action = draft.action_open_cancel_wizard()
        wizard = self.env["gs25.date.check.cancel.wizard"].with_user(self.staff).with_context(
            **action["context"],
        ).create({"cancel_reason": "Hủy bản nháp thử nghiệm"})
        wizard.action_confirm_cancel()
        self.assertEqual(draft.state, "cancelled")
        self.assertFalse(draft.name)
        self.assertEqual(draft.cancel_reason, "Hủy bản nháp thử nghiệm")
        self.assertEqual(draft.cancelled_by_id, self.staff)
        self.assertTrue(draft.cancelled_date)

        legacy_draft = self._new_draft()
        code = self._assign_legacy_code(legacy_draft)
        legacy_action = legacy_draft.action_open_cancel_wizard()
        legacy_wizard = self.env["gs25.date.check.cancel.wizard"].with_user(self.staff).with_context(
            **legacy_action["context"],
        ).create({"cancel_reason": "Hủy nháp cũ"})
        legacy_wizard.action_confirm_cancel()
        self.assertEqual(legacy_draft.state, "cancelled")
        self.assertEqual(legacy_draft.name, code)
        self.sequence_next.assert_not_called()

    def test_draft_and_cancel_buttons_follow_submission_history(self):
        view = self.env.ref("gs25_date_check.view_gs25_date_check_record_form")
        arch = self.records.with_user(self.staff).get_view(view.id, "form")["arch"]
        form = etree.fromstring(arch.encode())
        modifiers = [
            form.xpath(f"//button[@name='{action}']")[0].get("invisible")
            for action in ("action_delete_draft", "action_open_cancel_wizard")
        ]

        def assert_buttons(record, user, delete, cancel):
            record = record.with_user(user)
            values = {"can_delete_draft": record.can_delete_draft, "can_cancel": record.can_cancel}
            visible = [not safe_eval(modifier, values) for modifier in modifiers]
            with self.subTest(state=record.state, user=user.id, number=record.name):
                self.assertEqual(visible, [delete, cancel])

        fresh = self._new_draft()
        legacy = self._new_draft()
        self._assign_legacy_code(legacy)
        for record in (fresh, legacy):
            assert_buttons(record, self.staff, True, False)
            assert_buttons(record, self.manager, True, False)
            # Việc ẩn nút không thu hồi quyền hủy hiện có của chủ phiếu.
            self.assertEqual(record.action_open_cancel_wizard()["res_model"], "gs25.date.check.cancel.wizard")

        fresh.action_submit()
        assert_buttons(fresh, self.manager, False, True)
        assert_buttons(fresh, self.staff, False, False)
        self._return_for_details(fresh)
        assert_buttons(fresh, self.manager, False, True)
        assert_buttons(fresh, self.staff, False, True)

        fresh.action_submit()
        fresh.with_user(self.manager).action_approve()
        assert_buttons(fresh, self.manager, False, True)
        assert_buttons(fresh, self.staff, False, False)
        fresh.with_user(self.manager)._gs25_process(
            next_check_date=fields.Datetime.now() + timedelta(days=1),
        )
        for user in (self.staff, self.manager):
            assert_buttons(fresh, user, False, False)

        legacy._gs25_cancel("Hủy nháp cũ")
        for user in (self.staff, self.manager):
            assert_buttons(legacy, user, False, False)
