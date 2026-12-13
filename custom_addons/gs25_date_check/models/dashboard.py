from datetime import timedelta

from odoo.tools import format_date, formatLang

from odoo import fields, models


PREFIX = "gs25_date_check."
RECORD = "gs25.date.check.record"
LOT = "stock.lot"
SCHEDULE = "gs25.date.check.schedule"


class DateCheckDashboard(models.AbstractModel):
    _name = "gs25.date.check.dashboard"
    _inherit = "gs25.dashboard"
    _description = "Dashboard GS25 hạn sử dụng"
    _dashboard_tabs = (
        ("expiry", "Hạn sử dụng", False), ("results", "Xử lý hàng hóa", True),
        ("schedule", "Lịch kiểm tra", False), ("quarantine", "Hàng cách ly", False),
    )

    def _check_dashboard_actor(self):
        self.env[RECORD]._gs25_check_report_actor()

    def _dashboard_section(self, tab, start, stop):
        if tab == "results":
            return self._results(start, stop)
        if tab == "schedule":
            return self._schedule()
        if tab == "quarantine":
            return self._quarantine()
        return self._expiry()

    def _lot_scope(self, quarantine=False):
        Lot = self.env[LOT]
        Lot.check_access("read")
        Quant = self.env["stock.quant"]
        Quant.check_access("read")
        if quarantine:
            scope = Lot._gs25_dc_report_quarantine_domain()
        else:
            location = Lot._get_gs25_nvt_location()
            if not location:
                return Lot
            scope = Lot._gs25_sales_quant_domain(location)
        rows = Quant._read_group(scope + [("lot_id", "!=", False)], ["lot_id"], ["quantity:sum"])
        return Lot.search([("id", "in", [lot.id for lot, qty in rows if qty > 0])])

    def _lot_link(self, label, lots, report="expiry"):
        return self._window(LOT, label, [("id", "in", lots.ids)],
                            view=PREFIX + "view_gs25_date_check_" + report + "_report_list",
                            search=PREFIX + "view_gs25_date_check_" + report + "_report_search")

    def _expiry(self):
        lots = self._lot_scope()
        buckets = lots.grouped("gs25_expiry_status")
        rows = []
        tones = {"normal": "success", "near_expiry": "warning", "expired": "danger", "no_date": "secondary"}
        for key, label in (("normal", "Còn hạn"), ("near_expiry", "Cận hạn"),
                           ("expired", "Hết hạn"), ("no_date", "Chưa có hạn sử dụng")):
            matched = buckets.get(key, self.env[LOT])
            rows.append(self._indicator(label, len(matched), "lô", tone=tones[key], action=self._lot_link(label, matched)))
        priority = (buckets.get("expired", self.env[LOT]) | buckets.get("near_expiry", self.env[LOT]))
        labels = dict(lots.fields_get(["gs25_expiry_status"], ["selection"])["gs25_expiry_status"]["selection"])
        return {"scope": "Tồn vật lý trong phạm vi bán NVT, gồm lô hết hạn đã bị loại khỏi nguồn đủ điều kiện.",
                "cards": rows, "charts": [{"title": "Cơ cấu hạn sử dụng", "type": "doughnut", "rows": rows}],
                "tables": [{"title": "Ưu tiên kiểm tra · Tối đa 20 lô, hết hạn trước",
                            "columns": ["Lô", "Sản phẩm", "Hạn sử dụng", "Trạng thái"],
                            "rows": [{"label": lot.name, "cells": [lot.product_id.display_name,
                                      self._expiry_date(lot), labels[lot.gs25_expiry_status]],
                                      "status_tone": tones[lot.gs25_expiry_status],
                                      "action": self._lot_link("Lô ưu tiên kiểm tra", lot)}
                                     for lot in priority.sorted(lambda lot: (lot.expiration_date, lot.id))[:20]]}],
                "empty": not lots, "links": [self._lot_link("Tình trạng hạn sử dụng", lots | self._lot_scope(quarantine=True))]}

    def _expiry_date(self, lot):
        return format_date(self.env, fields.Datetime.context_timestamp(lot, lot.expiration_date).date()) if lot.expiration_date else "—"

    def _result_link(self, label, domain):
        view = "view_gs25_date_check_results_report_"
        return self._window(RECORD, label, domain, action={
            "type": "ir.actions.act_window", "res_model": RECORD,
            "views": [(self.env.ref(PREFIX + view + mode).id, mode) for mode in ("list", "pivot", "graph")],
            "search_view_id": (self.env.ref(PREFIX + view + "search").id, ""),
        })

    def _results(self, start, stop):
        done = self._company_domain() + [("state", "=", "done")] + self._period_domain("processed_date", start, stop)
        waiting = self._company_domain() + [("state", "=", "approved")] + self._period_domain("check_date", start, stop)
        record = self.env[RECORD]
        labels = dict(record.fields_get(["handling_action"], ["selection"])["handling_action"]["selection"])
        rows = [self._indicator(labels.get(method) or "Chưa phân loại", count, "phiếu", tone={"monitor": "warning", "priority_sale": "info", "remove": "danger"}.get(method, ""),
                                action=self._result_link("Phiếu đã xử lý", done + [("handling_action", "=", method)]))
                for method, count in record._read_group(done, ["handling_action"], ["__count"])]
        done_count = sum(row["value"] for row in rows)
        waiting_count = record.search_count(waiting)
        return {"scope": "Phiếu đã xử lý theo thời điểm xử lý thực tế. Phiếu chờ xử lý theo ngày kiểm tra. Không tính phiếu đã hủy.",
                "cards": [
                    self._indicator("Đã xử lý", done_count, "phiếu", tone="success", action=self._result_link("Đã xử lý", done)),
                    self._indicator("Đã xác nhận, chờ xử lý", waiting_count, "phiếu", tone="info",
                                    action=self._result_link("Đã xác nhận, chờ xử lý", waiting)),
                ], "charts": [
                    {"title": "Phương án xử lý cuối cùng", "type": "doughnut", "rows": rows},
                    self._activity_chart(RECORD, done, "processed_date", start, stop, "Phiếu đã xử lý", "phiếu",
                                         lambda domain: self._result_link("Phiếu đã xử lý", domain)),
                ],
                "empty": not done_count and not waiting_count}

    def _schedule(self):
        today = fields.Date.context_today(self)
        day_start = self._dashboard_midnight(today)
        day_end = self._dashboard_midnight(today + timedelta(days=1))
        base = self._company_domain() + [("active", "=", True)]
        Schedule = self.env[SCHEDULE]
        can_read_schedule = Schedule.has_access("read")
        cards = []
        conditions = (
            ("Lịch quá hạn", [("next_due_at", "<", day_start)], "danger"),
            ("Lịch đến hạn hôm nay", self._period_domain("next_due_at", day_start, day_end), "warning"),
            ("Lịch sắp đến", [("next_due_at", ">=", day_end)], "info"),
        )
        for label, part, tone in conditions if can_read_schedule else ():
            domain = base + part
            cards.append(self._indicator(label, Schedule.search_count(domain), "lịch", tone=tone,
                                         action=self._window(SCHEDULE, label, domain, xml_id=PREFIX + "action_dc_schedule")))
        scheduled = list(cards)
        lots = self._lot_scope()
        recheck = lots.filtered_domain([("gs25_handling_status", "=", "monitor"),
                                        ("gs25_next_check_date", "!=", False), ("gs25_monitor_completed_at", "=", False)])
        now, end_today = self.env[LOT]._gs25_monitor_today_bounds()
        for label, match, tone in (
            ("Lô kiểm tra lại quá hạn", recheck.filtered(lambda lot: lot.gs25_next_check_date <= now), "danger"),
            ("Lô đến lịch kiểm tra lại hôm nay", recheck.filtered(
                lambda lot: now < lot.gs25_next_check_date < end_today,
            ), "warning"),
        ):
            cards.append(self._indicator(label, len(match), "lô", tone=tone, action=self._lot_link(label, match, "recheck")))
        calendar = self._window(SCHEDULE, "Mở lịch kiểm tra", base, xml_id=PREFIX + "action_dc_schedule")
        if calendar:
            calendar["views"] = sorted(calendar["views"], key=lambda view: view[1] != "calendar")
        scope = ("Lịch định kỳ đang hiệu lực. " if can_read_schedule else
                 "Tài khoản chưa có quyền xem lịch định kỳ. ")
        return {"scope": scope + "Lô còn tồn chưa hoàn tất kiểm tra lại. Mốc ngày theo múi giờ tài khoản.",
                "cards": cards, "empty": not any(card["value"] for card in cards),
                "empty_message": "Chưa có lịch đang hiệu lực hoặc lô đến hạn kiểm tra lại.",
                "charts": [{"title": "Lịch định kỳ đang hiệu lực", "type": "doughnut", "rows": scheduled}],
                "links": [action for action in (calendar, self._lot_link("Theo dõi kiểm tra lại", recheck, "recheck"))
                          if action]}

    def _quarantine(self):
        lots = self._lot_scope(quarantine=True)
        expiry = lots.filtered_domain([("gs25_expiry_status", "=", "expired")])
        source = self.env.get("gs25.receiving.report.quarantine")
        domain = self._company_domain() + [("lot_id", "in", lots.ids)]
        sources = {}
        link = False
        if source is not None and source.has_access("read"):
            link = self._window(source._name, "Nguồn hồ sơ và vị trí cách ly", domain,
                                xml_id="gs25_receiving.action_report_quarantine")
        quant = self.env["stock.quant"]
        groups = quant._read_group(self.env[LOT]._gs25_dc_report_quarantine_domain() + [
            ("lot_id", "in", lots.ids),
        ], ["lot_id", "location_id"], ["quantity:sum"], order="lot_id,location_id",
            having=[("quantity:sum", ">", 0)], limit=30)
        if link and groups:
            sources = {(row.lot_id, row.location_id): row for row in source.search(domain + [
                ("lot_id", "in", [lot.id for lot, _, _ in groups]),
                ("location_id", "in", [location.id for _, location, _ in groups]),
            ])}
        details = []
        for lot, location, qty in groups:
            product = lot.product_id
            row = sources.get((lot, location))
            details.append({"label": product.display_name, "cells": [
                lot.name, self._expiry_date(lot), formatLang(self.env, qty, dp="Product Unit"),
                product.uom_id.display_name, location.display_name,
                " · ".join(filter(None, [row.cases, row.dc_sources])) or "—" if row else "—",
            ], "action": self._window(source._name, "Nguồn hồ sơ cách ly", domain + [("id", "=", row.id)],
                                      xml_id="gs25_receiving.action_report_quarantine") if row else
                         self._lot_link("Lô có tồn cách ly", lot)})
        return {"scope": "Tồn cách ly NVT theo cấu hình Receiving. Chỉ hiển thị nguồn hồ sơ khi có quyền báo cáo Receiving.",
                "cards": [
                    self._indicator("Lô có tồn cách ly", len(lots), "lô", tone="warning",
                                    action=self._lot_link("Lô có tồn cách ly", lots)),
                    self._indicator("Lô hết hạn trong cách ly", len(expiry), "lô", tone="danger",
                                    action=self._lot_link("Lô hết hạn trong cách ly", expiry)),
                ], "empty": not lots, "links": [link] if link else [],
                "tables": [{"title": "Tồn cách ly theo lô và vị trí · Tối đa 30 dòng",
                            "columns": ["Sản phẩm", "Lô", "Hạn sử dụng", "Số lượng", "ĐVT", "Vị trí", "Hồ sơ nguồn"],
                            "rows": details}]}
