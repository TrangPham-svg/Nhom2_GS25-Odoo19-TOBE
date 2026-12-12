from datetime import timedelta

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
        for key, label, tone in (("normal", "Còn hạn", "success"), ("near_expiry", "Cận hạn", "warning"),
                                 ("expired", "Hết hạn", "danger"), ("no_date", "Chưa có hạn sử dụng", "secondary")):
            matched = buckets.get(key, self.env[LOT])
            rows.append(self._indicator(label, len(matched), "lô", tone=tone, action=self._lot_link(label, matched)))
        return {"scope": "Lô còn tồn bán NVT tại thời điểm tải, phân loại theo hạn của báo cáo Date Check.",
                "cards": rows, "charts": [{"title": "Lô còn tồn bán theo hạn sử dụng", "rows": rows}],
                "empty": not lots, "links": [self._lot_link("Tình trạng hạn sử dụng", lots | self._lot_scope(quarantine=True))]}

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
        rows = [self._indicator(labels.get(method) or "Chưa phân loại", count, "phiếu", tone="success",
                                action=self._result_link("Phiếu đã xử lý", done + [("handling_action", "=", method)]))
                for method, count in record._read_group(done, ["handling_action"], ["__count"])]
        done_count = sum(row["value"] for row in rows)
        waiting_count = record.search_count(waiting)
        return {"scope": "Phiếu đã xử lý theo thời điểm xử lý thực tế. Phiếu chờ xử lý theo ngày kiểm tra. Không tính phiếu đã hủy.",
                "cards": [
                    self._indicator("Đã xử lý", done_count, "phiếu", tone="success", action=self._result_link("Đã xử lý", done)),
                    self._indicator("Đã xác nhận, chờ xử lý", waiting_count, "phiếu", tone="info",
                                    action=self._result_link("Đã xác nhận, chờ xử lý", waiting)),
                ], "charts": [{"title": "Phiếu đã xử lý theo phương án cuối cùng", "rows": rows}],
                "empty": not done_count and not waiting_count}

    def _schedule(self):
        today = fields.Date.context_today(self)
        day_start = self._dashboard_midnight(today)
        day_end = self._dashboard_midnight(today + timedelta(days=1))
        base = self._company_domain() + [("active", "=", True)]
        cards = []
        for label, part, tone in (
            ("Lịch quá hạn", [("next_due_at", "<", day_start)], "danger"),
            ("Lịch đến hạn hôm nay", self._period_domain("next_due_at", day_start, day_end), "warning"),
            ("Lịch sắp đến", [("next_due_at", ">=", day_end)], "info"),
        ):
            domain = base + part
            cards.append(self._indicator(label, self.env[SCHEDULE].search_count(domain), "lịch", tone=tone,
                                         action=self._window(SCHEDULE, label, domain, xml_id=PREFIX + "action_dc_schedule")))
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
        return {"scope": "Lịch định kỳ đang hiệu lực và lô còn tồn bán chưa hoàn tất kiểm tra lại. Mốc ngày theo múi giờ tài khoản.",
                "cards": cards, "empty": not any(card["value"] for card in cards),
                "charts": [{"title": "Lịch định kỳ đang hiệu lực", "rows": cards[:3]}],
                "links": [self._window(SCHEDULE, "Lịch kiểm tra định kỳ", base, xml_id=PREFIX + "action_dc_schedule"),
                          self._lot_link("Theo dõi kiểm tra lại", recheck, "recheck")]}

    def _quarantine(self):
        lots = self._lot_scope(quarantine=True)
        expiry = lots.filtered_domain([("gs25_expiry_status", "=", "expired")])
        link = False
        if "gs25.receiving.report.quarantine" in self.env:
            link = self._window("gs25.receiving.report.quarantine", "Nguồn hồ sơ và vị trí cách ly",
                                self._company_domain() + [("lot_id", "in", lots.ids)],
                                xml_id="gs25_receiving.action_report_quarantine")
        return {"scope": "Tồn cách ly NVT theo cấu hình Receiving. Chỉ hiển thị nguồn hồ sơ khi có quyền báo cáo Receiving.",
                "cards": [
                    self._indicator("Lô có tồn cách ly", len(lots), "lô", tone="warning",
                                    action=self._lot_link("Lô có tồn cách ly", lots)),
                    self._indicator("Lô hết hạn trong cách ly", len(expiry), "lô", tone="danger",
                                    action=self._lot_link("Lô hết hạn trong cách ly", expiry)),
                ], "empty": not lots, "links": [link] if link else []}
