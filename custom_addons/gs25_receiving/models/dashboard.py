from datetime import timedelta

from odoo import fields, models
from odoo.exceptions import AccessError
from odoo.tools import formatLang, format_date


PREFIX = "gs25_receiving."
REPORT = "gs25.receiving.report."
SHELF = "gs25.receiving.shelf.rule"


class ReceivingDashboard(models.AbstractModel):
    _name = "gs25.receiving.dashboard"
    _inherit = "gs25.dashboard"
    _description = "Dashboard GS25 nhập kho và kiểm đếm"
    _dashboard_tabs = (
        ("receipts", "Tiếp nhận hàng", True), ("quality", "Chất lượng hàng nhập", True),
        ("exceptions", "Xử lý ngoại lệ", False), ("shelf", "Bổ sung lên kệ", True),
    )

    def _check_dashboard_actor(self):
        user = self.env.user
        if user._gs25_inventory_role() == "dw" or not (
            user.has_group(PREFIX + "group_receiving_manager") or user.has_group("base.group_system")
        ):
            raise AccessError("Dashboard nhập kho dành cho quản lý cửa hàng.")

    def _report_link(self, key, label, domain):
        models = {"shelf_need": SHELF, "shelf_history": "stock.picking", "quality_rate": REPORT + "quality.rate"}
        return self._window(models.get(key, REPORT + key), label, domain, xml_id=PREFIX + "action_report_" + key)

    def _dashboard_section(self, tab, start, stop):
        if tab == "quality":
            return self._quality(start, stop)
        if tab == "exceptions":
            return self._exceptions()
        if tab == "shelf":
            return self._shelf(start, stop)
        domain = self._company_domain() + self._period_domain("scheduled_date", start, stop)
        chart = self._status_chart(REPORT + "receipt", domain, "receiving_state", "Tiến độ tiếp nhận", "phiếu",
                                   xml_id=PREFIX + "action_report_receipt", state_tones={
                                       "waiting": "warning", "counting": "info_dark", "quality": "info",
                                       "ready": "neutral", "stock_pending": "warning_dark", "completed": "success",
                                   })
        total = sum(row["value"] for row in chart["rows"])
        sl = self.env[REPORT + "receipt"].search_count(domain + [("sl_count", ">", 0)])
        kd = self.env[REPORT + "receipt"].search_count(domain + [("kd_count", ">", 0)])
        cards = [
            self._indicator("Phiếu tiếp nhận", total, "phiếu", action=self._report_link("receipt", "Tiến độ tiếp nhận hàng", domain)),
            self._indicator("Phiếu có sai lệch", sl, "phiếu", tone="warning", action=self._report_link(
                "receipt", "Phiếu tiếp nhận có sai lệch", domain + [("sl_count", ">", 0)],
            )),
            self._indicator("Phiếu có hàng không đạt hoặc chờ xác minh", kd, "phiếu", tone="danger",
                            action=self._report_link("receipt", "Phiếu có ngoại lệ chất lượng", domain + [("kd_count", ">", 0)])),
        ]
        counts = self._company_domain() + self._period_domain("counted_at", start, stop) + [("is_current", "=", True)]
        return {"scope": "Phiếu tiếp nhận theo ngày dự kiến. Chi tiết sai lệch theo ngày xác nhận kiểm đếm.",
                "cards": cards, "charts": [chart, {"title": "Phiếu có ngoại lệ tiếp nhận", "rows": cards[1:]}],
                "empty": not total,
                "links": [self._report_link("count", "Phân tích sai lệch số lượng", counts)]}

    def _quality(self, start, stop):
        domain = self._company_domain() + self._period_domain("checked_at", start, stop) + [("is_current", "=", True)]
        source = self.env[REPORT + "quality"]
        cards = []
        for label, extra, tone in (
            ("Dòng QC hiện hành", [], ""),
            ("Dòng có hàng đạt", [("accepted_qty", ">", 0)], "success"),
            ("Dòng có hàng không đạt", [("rejected_qty", ">", 0)], "danger"),
            ("Dòng có hàng chờ xác minh", [("pending_qty", ">", 0)], "warning"),
        ):
            scope = domain + extra
            cards.append(self._indicator(label, source.search_count(scope), "dòng", tone=tone,
                                         action=self._report_link("quality", label, scope)))
        outcomes = cards[1:]
        missing_sample = domain + [("inspected_qty", "in", [False, 0]), ("accepted_qty", ">", 0)]
        missing_count = source.search_count(missing_sample)
        if missing_count:
            cards.append(self._indicator(
                "Dòng lịch sử thiếu lượng kiểm tra", missing_count, "dòng", tone="warning",
                detail="Có số lượng đạt đã ghi, không đủ mẫu số để tính tỷ lệ.",
                action=self._report_link("quality", "Dòng lịch sử thiếu lượng kiểm tra", missing_sample),
            ))
        # This report's SQL buckets use the Vietnam timezone and whole months.
        viet = self.with_context(tz="Asia/Ho_Chi_Minh")
        first_month = fields.Datetime.context_timestamp(viet, start).date().replace(day=1)
        last_month = fields.Datetime.context_timestamp(viet, stop - timedelta(seconds=1)).date().replace(day=1)
        first_label = format_date(self.env, first_month, date_format="MM/yyyy")
        last_label = format_date(self.env, last_month, date_format="MM/yyyy")
        month_scope = first_label if first_month == last_month else "%s – %s" % (first_label, last_label)
        months = self._company_domain() + [("month", ">=", first_month), ("month", "<=", last_month)]
        rate_report = self.env[REPORT + "quality.rate"].search_fetch(
            months, ["product_id", "uom_id", "warehouse_id", "month", "inspected_qty", "accepted_qty", "acceptance_rate"],
            limit=50,
        )
        summary = [{"label": row.product_id.display_name, "cells": [
            row.warehouse_id.display_name, row.month.strftime("%m/%Y"), row.uom_id.display_name,
            self._number(row.inspected_qty, row.uom_id), self._number(row.accepted_qty, row.uom_id),
            formatLang(self.env, row.acceptance_rate, digits=2) + "%",
        ], "action": self._report_link("quality_rate", "Tỷ lệ đạt chất lượng", months + [("id", "=", row.id)])}
            for row in rate_report]
        rate_rows = []
        for row, entry in zip(rate_report[:8], summary):
            product = row.product_id.display_name
            label = "%s · %s · %s · %s" % (product, row.month.strftime("%m/%Y"),
                                           row.warehouse_id.code, row.uom_id.display_name)
            rate_rows.append(dict(self._indicator(label, row.acceptance_rate, "%", action=entry["action"]),
                                  axis_label=self._product_axis_label(row.product_id),
                                  display=formatLang(self.env, row.acceptance_rate, digits=2)))
        return {"scope": "KPI theo ngày xác nhận QC trong kỳ đã chọn, chỉ lấy phiên bản hiện hành. "
                         "Một dòng có thể thuộc nhiều nhóm. Tỷ lệ QC dùng trọn tháng %s (giờ Việt Nam) "
                         "và chỉ lấy dòng có lượng đã kiểm tra dương." % month_scope,
                "cards": cards, "empty": not cards[0]["value"],
                "empty_message": ("Chưa có dòng QC trong kỳ đã chọn. Tỷ lệ bên dưới dùng dữ liệu tháng trọn."
                                  if rate_report else "Chưa có dữ liệu QC trong phạm vi này."),
                "charts": [{"title": "Dòng QC theo kết quả · Có thể giao nhau", "rows": outcomes},
                           {"title": "Tỷ lệ đạt theo nhóm báo cáo tháng trọn · Tối đa 8 nhóm",
                            "horizontal": True, "axis": "percent", "show_zero": True, "rows": rate_rows}],
                "tables": [{"title": "Tỷ lệ đạt theo tháng trọn, kho, sản phẩm và đơn vị · Tối đa 50 nhóm",
                            "columns": ["Sản phẩm", "Kho", "Tháng", "ĐVT", "Đã kiểm tra", "Đạt", "Tỷ lệ"],
                            "rows": summary}],
                "links": [self._report_link("quality_rate", "Phân tích tỷ lệ đạt theo tháng trọn", months)]}

    def _exceptions(self):
        domain = self._company_domain()
        report = self.env[REPORT + "exception"]
        labels = dict(report.fields_get(["state"], ["selection"])["state"]["selection"])
        counts = report._read_group(domain, ["state"], ["case_id:count_distinct"])
        overdue = domain + [("overdue", "=", True)]
        total_overdue = report._read_group(overdue, [], ["case_id:count_distinct"])[0][0]
        quarantine = self.env[REPORT + "quarantine"].search_count(domain)
        tones = {
            "draft": "secondary", "cancelled": "secondary_dark", "submitted": "warning", "supplement": "warning_dark",
            "sent_dw": "warning_light", "awaiting_info": "warning_deep", "confirmed": "neutral",
            "verifying": "info_dark", "answered": "info_light", "handling": "info", "closed": "success",
        }
        rows = [self._indicator(labels.get(state, state), count, "hồ sơ", tone=tones.get(state, "secondary"), action=self._report_link(
            "exception", "Hồ sơ theo trạng thái", domain + [("state", "=", state)],
        )) for state, count in counts]
        total = sum(row["value"] for row in rows)
        cards = [
            self._indicator("Hồ sơ có dòng nghĩa vụ", total, "hồ sơ", action=self._report_link(
                "exception", "Tiến độ và thời hạn xử lý", domain,
            )),
            self._indicator("Hồ sơ quá hạn", total_overdue, "hồ sơ", tone="danger",
                            action=self._report_link("exception", "Hồ sơ quá hạn", overdue)),
            self._indicator("Dòng tồn cách ly", quarantine, "dòng", tone="warning",
                            action=self._report_link("quarantine", "Theo dõi hàng cách ly", domain),
                            detail="Theo sản phẩm, lô và vị trí; không cộng các đơn vị tồn khác nhau."),
        ]
        case_groups = report._read_group(overdue, ["case_id"], [], limit=12, order="case_id")
        overdue_rows = report.search_fetch(overdue + [("case_id", "in", [case.id for case, in case_groups])],
                                          ["case_id", "state", "response_due_at", "resolution_due_at"],
                                          order="case_id,id")

        def display_date(stamp):
            return fields.Datetime.context_timestamp(self, stamp).strftime("%d/%m/%Y %H:%M") if stamp else "—"

        details = []
        for case, entries in overdue_rows.grouped("case_id").items():
            row = entries[0]
            details.append({"label": case.display_name, "cells": [
                labels.get(row.state, row.state), display_date(row.response_due_at), display_date(row.resolution_due_at),
            ], "action": self._report_link("exception", "Tiến độ hồ sơ quá hạn", overdue + [("case_id", "=", case.id)])})
        return {"scope": "Tiến độ, thời hạn cấu hình và tồn cách ly hiện tại. Mỗi hồ sơ chỉ được tính một lần.",
                "cards": cards, "charts": [{"title": "Hồ sơ theo trạng thái", "type": "doughnut", "rows": rows}],
                "tables": [{"title": "Hồ sơ quá hạn cần xử lý · Tối đa 12 hồ sơ",
                            "columns": ["Hồ sơ", "Trạng thái", "Hạn phản hồi", "Hạn xử lý"], "rows": details}],
                "empty": not total and not quarantine}

    def _shelf(self, start, stop):
        domain = self._company_domain() + [("active", "=", True), ("layout_id.active", "=", True)]
        Rule = self.env[SHELF]
        can_read_rules = Rule.has_access("read") and self.env["gs25.receiving.shelf.layout"].has_access("read")
        rules = Rule.search(domain) if can_read_rules else Rule
        # Prefetch and reuse the same live fields as the existing shelf report.
        if rules:
            rules.read(["need_qty", "transfer_qty", "remaining_qty", "inbound_qty"])
        cards = []
        indicators = (
            ("need_qty", "Cần bổ sung lên kệ", "info"), ("transfer_qty", "Có thể điều chuyển", "success"),
            ("remaining_qty", "Thiếu hàng lưu trữ", "warning"), ("inbound_qty", "Đang bổ sung lên kệ", "secondary"),
        )
        for field, label, tone in indicators if can_read_rules else ():
            matching = rules.filtered(lambda rule: rule[field] > 0)
            cards.append(self._indicator(label, len(matching), "định mức", tone=tone,
                                         action=self._report_link("shelf_need", label, domain + [("id", "in", matching.ids)])))
        indicators = list(cards)
        Picking = self.env["stock.picking"]
        count = 0
        if Picking.has_access("read"):
            history = self._company_domain() + [("gs25_shelf_rule_id", "!=", False), ("state", "=", "done")]
            history += self._period_domain("date_done", start, stop)
            count = Picking.search_count(history)
            cards.append(self._indicator("Phiếu bổ sung kệ hoàn tất trong kỳ", count, "phiếu",
                                         action=self._report_link("shelf_history", "Lịch sử bổ sung lên kệ", history)))
        scope = ("Nhu cầu và tồn kệ tại thời điểm tải. " if can_read_rules else
                 "Tài khoản chưa có quyền xem cấu hình vị trí kệ. ")
        return {"scope": scope + "Phiếu hoàn tất theo kỳ đã chọn.",
                "cards": cards, "empty": not rules and not count,
                "charts": [{"title": "Định mức hiện tại · Các điều kiện có thể giao nhau", "rows": indicators}],
                "links": [self._report_link("shelf_need", "Nhu cầu bổ sung lên kệ", domain)] if can_read_rules else []}
