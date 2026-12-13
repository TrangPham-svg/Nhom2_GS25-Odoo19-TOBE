from odoo import models
from odoo.exceptions import AccessError, ValidationError


PREFIX = "gs25_replenishment."
PROPOSAL = "gs25.replenishment.proposal"
LINES = "gs25.replenishment.proposal.line"
POS = "gs25.pos.sale.line"


class ReplenishmentDashboard(models.AbstractModel):
    _name = "gs25.replenishment.dashboard"
    _inherit = "gs25.dashboard"
    _description = "Dashboard GS25 đặt bổ sung"
    _dashboard_tabs = (("overview", "Tổng quan", True), ("need", "Nhu cầu", False), ("supply", "Cung ứng", True))

    def _check_dashboard_actor(self):
        user = self.env.user
        if user._gs25_inventory_role() == "dw" or not (
            user.has_group(PREFIX + "group_gs25_replenishment_manager") or user.has_group("base.group_system")
        ):
            raise AccessError("Dashboard đặt bổ sung dành cho quản lý cửa hàng.")

    def _dashboard_section(self, tab, start, stop):
        if tab == "need":
            return self._replenishment_need()
        if tab == "supply":
            return self._replenishment_supply(start, stop)
        proposal_domain = self._company_domain() + self._period_domain("proposal_date", start, stop)
        proposals = self._status_chart(
            PROPOSAL, proposal_domain, "state", "Phiếu đề xuất theo trạng thái", "phiếu",
            xml_id=PREFIX + "action_gs25_replenishment_proposals",
        )
        total = sum(item["value"] for item in proposals["rows"])
        cards = [self._indicator("Phiếu đề xuất", total, "phiếu", action=self._window(
            PROPOSAL, "Phiếu đề xuất", proposal_domain, xml_id=PREFIX + "action_gs25_replenishment_proposals",
        ))]
        charts = [proposals]
        if self.env[POS].has_access("read"):
            sales_domain = self._company_domain() + self._period_domain("sale_datetime", start, stop) + [
                ("state", "=", "done"), "|", ("is_processed", "=", True), ("is_historical_confirmed", "=", True),
            ]
            sales = self._status_chart(
                POS, sales_domain, "purpose", "Dòng bán theo mục đích", "dòng",
                xml_id=PREFIX + "action_gs25_pos_sale_lines", state_tones={"stock": "info", "historical": "neutral"},
            )
            sale_count = sum(item["value"] for item in sales["rows"])
            cards.append(self._indicator("Dòng bán hợp lệ đã xác nhận", sale_count, "dòng", tone="success",
                                         detail="Đếm dòng CSV hợp lệ, độc lập với lượng sản phẩm bán.",
                                         action=self._window(POS, "Phân tích bán hàng", sales_domain,
                                                             xml_id=PREFIX + "action_gs25_pos_sale_lines")))
            charts.append(self._activity_chart(
                POS, sales_domain, "sale_datetime", start, stop, "Dòng bán đã xác nhận", "dòng",
                lambda domain: self._window(POS, "Phân tích bán hàng", domain,
                                            xml_id=PREFIX + "action_gs25_pos_sale_lines"),
            ))
            charts.append(sales)
        line_action = self._window(LINES, "Phân tích đề xuất đặt bổ sung", proposal_domain,
                                   xml_id=PREFIX + "action_gs25_replenishment_proposal_lines")
        return {"cards": cards, "charts": charts, "links": [line_action] if line_action else [],
                "empty": not any(card["value"] for card in cards),
                "scope": "Theo ngày đề xuất và thời gian bán. Mỗi dòng POS đã xác nhận được tính một lần."}

    def _replenishment_need(self):
        proposal = self.env[PROPOSAL]
        warehouse = self.env.company._gs25_get_store_warehouse()
        try:
            candidates = proposal._gs25_get_replenishment_candidates(self.env.company)
        except ValidationError as error:
            return {"cards": [], "empty": True, "scope": str(error)}
        orderpoints = self.env["stock.warehouse.orderpoint"].search_fetch(
            [("id", "in", [row["orderpoint_id"] for row in candidates])], ["product_id", "product_uom"],
        )
        data = {row["orderpoint_id"]: row for row in candidates}
        short = orderpoints.filtered(lambda point: data[point.id]["source_shortage_qty"] > 0)
        report = self.env["stock.warehouse.orderpoint"].action_gs25_open_min_levels() if warehouse else False
        cards = []
        for label, points, tone in (("Định mức cần bổ sung", orderpoints, "info"),
                                    ("Định mức thiếu nguồn DW", short, "warning")):
            action = self._need_window(report, points.ids, label)
            cards.append(self._indicator(label, len(points), "định mức", tone=tone, action=action))
        sufficient = orderpoints - short
        composition = [cards[1], self._indicator(
            "Không thiếu nguồn DW", len(sufficient), "định mức", tone="success",
            action=self._need_window(report, sufficient.ids, "Định mức không thiếu nguồn DW"),
        )]
        charts = [{"title": "Cơ cấu nguồn DW trong các định mức cần bổ sung",
                   "type": "doughnut", "rows": composition}]
        for unit, points in list(short.grouped("product_uom").items())[:4]:
            rows = []
            for point in points.sorted(lambda rec: (-data[rec.id]["source_shortage_qty"], rec.id))[:5]:
                qty = data[point.id]["source_shortage_qty"]
                rows.append(dict(self._indicator(point.product_id.display_name, qty, unit.display_name, tone="warning",
                                                 action=self._need_window(report, point.ids, "Định mức thiếu nguồn DW")),
                                 axis_label=self._product_axis_label(point.product_id), display=self._number(qty, unit)))
            charts.append({"title": "Thiếu nguồn DW · Tối đa 5 sản phẩm theo %s" % unit.display_name,
                           "horizontal": True, "axis": "quantity", "rows": rows})
        rows = []
        for point in orderpoints.sorted(lambda rec: (rec not in short, rec.id))[:50]:
            line = data[point.id]
            cells = [point.product_uom.display_name]
            cells.extend(self._number(line[name], point.product_uom) for name in (
                "on_hand_qty", "eligible_on_hand_qty", "forecast_qty", "suggested_qty",
                "source_available_qty", "source_shortage_qty",
            ))
            rows.append({"label": point.product_id.display_name, "cells": cells,
                         "action": self._need_window(report, point.ids, "Định mức của sản phẩm")})
        return {"cards": cards, "empty": not orderpoints,
                "scope": "Tại thời điểm tải, theo kho cửa hàng và nguồn DW. Biểu đồ thiếu nguồn hiển thị tối đa 4 đơn vị tính.",
                "charts": charts,
                "tables": [{"title": "Nhu cầu đặt bổ sung · Tối đa 50 định mức, ưu tiên thiếu nguồn",
                            "columns": ["Sản phẩm", "ĐVT", "Tồn vật lý", "Tồn đủ điều kiện", "Dự báo",
                                        "Đề xuất", "Khả dụng DW", "Thiếu nguồn"], "rows": rows}]}

    def _need_window(self, report, ids, label):
        return self._window("stock.warehouse.orderpoint", label, [("id", "in", ids)], action=report) if report else False

    def _replenishment_supply(self, start, stop):
        company = self.env.company
        store = company._gs25_get_store_warehouse()
        central = company._gs25_get_central_warehouse()
        base = self._company_domain() + [("gs25_proposal_id", "!=", False)]
        outbound = base + ["|", ("picking_type_id", "=", central.out_type_id.id or 0),
                           "&", ("picking_type_id.code", "=", "outgoing"), ("location_dest_id.usage", "=", "transit")]
        dispatch = outbound + [("state", "=", "done")]
        dispatch += self._period_domain("gs25_dispatch_handed_at", start, stop)
        receipt = base + [("picking_type_id", "=", store.in_type_id.id or 0), ("state", "=", "done")]
        receipt += self._period_domain("date_done", start, stop)
        cards = []
        for label, domain, tone in (("Chuyến DW đã bàn giao", dispatch, "info"),
                                    ("Phiếu NVT đã ghi nhận nhập", receipt, "success")):
            action = self._window("stock.picking", label, domain, view=PREFIX + "view_dashboard_supply_list")
            cards.append(self._indicator(label, self.env["stock.picking"].search_count(domain), "chứng từ",
                                         tone=tone, action=action))
        schedule_domain = outbound + self._period_domain("scheduled_date", start, stop)
        Pick = self.env["stock.picking"]
        scheduled = Pick.search(schedule_domain)
        by_status = scheduled.grouped("gs25_dispatch_progress")
        tones = {"request": "warning", "preparing": "info_dark", "checked": "info", "handed": "success",
                 "legacy": "secondary", "cancel": "secondary_dark"}
        rows = []
        for status, label in Pick.fields_get(["gs25_dispatch_progress"], ["selection"])["gs25_dispatch_progress"]["selection"]:
            if status in by_status:
                rows.append(self._indicator(label, len(by_status[status]), "chuyến", tone=tones.get(status, ""),
                                            action=self._window("stock.picking", label,
                                                                [("id", "in", by_status[status].ids)],
                                                                view=PREFIX + "view_dashboard_supply_list")))
        lines_domain = self._company_domain() + self._period_domain("proposal_date", start, stop)
        approved_domain = lines_domain + [("proposal_state", "in", ["approved", "ordered"])]
        line_report = PREFIX + "action_gs25_replenishment_proposal_lines"
        comparison, quantity_charts = self._supply_comparison(lines_domain, approved_domain, line_report)
        tables = [
            comparison,
            self._supply_moves(dispatch, "Lượng DW bàn giao theo ngày bàn giao"),
            self._supply_moves(receipt, "Lượng thực nhập NVT theo ngày hoàn tất NVT/IN"),
        ]
        return {"cards": cards, "tables": tables,
                "charts": [{"title": "Tiến độ xuất DW theo ngày dự kiến", "type": "doughnut", "rows": rows}, *quantity_charts],
                "empty": not scheduled and not any(card["value"] for card in cards) and not any(table["rows"] for table in tables),
                "scope": "So sánh tối đa 4 đơn vị tính; bàn giao và nhập dùng mốc riêng. Chuyến thiếu mốc bàn giao chỉ xuất hiện trong tiến độ. "
                         "NVT/IN chỉ tính một lần, trước chặng lưu kho."}

    def _supply_comparison(self, domain, approved_domain, report):
        Line = self.env[LINES]
        proposed = Line._read_group(domain, ["product_id"], ["suggested_qty:sum"], limit=30, order="product_id")
        products = [product.id for product, _qty in proposed]
        totals = {product.id: (0, 0) for product, _qty in proposed}
        for product, state, qty in Line._read_group(approved_domain + [("product_id", "in", products)],
                                                    ["product_id", "proposal_state"], ["approved_qty:sum"]):
            approved, ordered = totals[product.id]
            totals[product.id] = (approved + qty, ordered + (qty if state == "ordered" else 0))
        rows = []
        by_unit = {}
        for product, suggested in proposed:
            unit = product.uom_id
            values = (suggested, *totals[product.id])
            display = [self._number(qty, unit) for qty in values]
            action = self._window(LINES, "Phân tích theo sản phẩm", domain + [
                ("product_id", "=", product.id),
            ], xml_id=report)
            rows.append({"label": product.display_name, "cells": [unit.display_name, *display], "action": action})
            by_unit.setdefault(unit, []).append({
                "label": product.display_name, "axis_label": self._product_axis_label(product), "unit": unit.display_name,
                "values": values, "displays": display, "action": action,
            })
        table = {"title": "Đề xuất, duyệt và đặt theo ngày đề xuất · Tối đa 30 sản phẩm",
                 "columns": ["Sản phẩm", "ĐVT", "Đề xuất", "Duyệt", "Đặt"], "rows": rows}
        charts = [{"title": "Đề xuất, duyệt và đặt · %s · Tối đa 5 sản phẩm" % unit.display_name,
                   "series": ["Đề xuất", "Duyệt", "Đặt"], "horizontal": True, "axis": "quantity", "rows": points[:5]}
                  for unit, points in list(by_unit.items())[:4]]
        return table, charts

    def _supply_moves(self, picking_domain, title):
        Move = self.env["stock.move"]
        if not Move.has_access("read"):
            return {"title": title, "columns": ["Sản phẩm", "ĐVT", "Số lượng"], "rows": []}
        pickings = self.env["stock.picking"].search(picking_domain)
        domain = [("picking_id", "in", pickings.ids), ("state", "=", "done")]
        groups = Move._read_group(domain, ["product_id", "product_uom"], ["quantity:sum"], limit=30,
                                  order="product_id, product_uom")
        rows = [{"label": product.display_name, "cells": [unit.display_name, self._number(qty, unit)],
                 "action": self._window("stock.picking", title,
                                        picking_domain + [("id", "in", pickings.ids), ("move_ids", "any", [
                                            ("product_id", "=", product.id), ("product_uom", "=", unit.id), ("state", "=", "done"),
                                        ])],
                                        view=PREFIX + "view_dashboard_supply_list")}
                for product, unit, qty in groups]
        return {"title": title + " · Tối đa 30 nhóm", "columns": ["Sản phẩm", "ĐVT", "Số lượng"], "rows": rows}
