from datetime import timedelta

from odoo import _, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import format_datetime


# Proposed for release review: ceil(28 * 0.80) complete business days.
MIN_COMPLETE_DAYS = 23


class GS25AdaptiveOrderpoint(models.Model):
    _inherit = "stock.warehouse.orderpoint"

    def _gs25_adaptive_calculation(self, forecast, ads, supply, lead):
        self.ensure_one()
        unit = self.product_uom
        low = self.product_min_qty
        high = self.product_max_qty
        safety = self.gs25_safety_stock
        pack = self.gs25_pack_qty
        horizon = lead + self.gs25_cycle_days
        threshold = min(high, max(low, ads * lead + safety))
        target = min(high, max(threshold, ads * horizon + safety))
        raw = target - forecast if unit.compare(forecast, threshold) < 0 else 0.0
        pack_qty = unit.round(fields.Float.round(raw / pack, precision_digits=0, rounding_method="UP") * pack)
        max_room = max(0.0, high - forecast)
        cap = unit.round(fields.Float.round(min(supply, max_room) / pack, precision_digits=0, rounding_method="DOWN") * pack)
        quantity = min(pack_qty, cap)
        warnings = []
        if unit.compare(quantity, raw) < 0:
            if unit.compare(supply, pack_qty) < 0:
                warnings.append("supply")
            if unit.compare(max_room, pack_qty) < 0:
                warnings.append("max")
            if unit.compare(cap, 0) == 0:
                warnings.append("no_pack")
            else:
                warnings.append("pack")
        if unit.compare(quantity, raw) > 0:
            warnings.append("rounded_up")
        return {
            "threshold": threshold, "target": target, "raw": raw,
            "packed": pack_qty, "cap": cap, "quantity": quantity,
            "unmet": max(0.0, raw - quantity), "pack_increase": max(0.0, quantity - raw),
            "warnings": warnings,
        }


class GS25AdaptiveProposal(models.Model):
    _inherit = "gs25.replenishment.proposal"

    def _gs25_replenishment_decisions(self, orderpoints, company, warehouse, forecasts, supply):
        now = fields.Datetime.now()
        lead = company.gs25_lead_days
        adaptive = orderpoints.filtered(lambda op: op.gs25_minmax_method == "adaptive")
        sales = (self.env["gs25.pos.sale.import"]._gs25_adaptive_sales(adaptive.product_id, company, warehouse, now)
                 if adaptive else {})
        decisions = {}
        horizons = {}
        for op in orderpoints:
            product = op.product_id
            base = forecasts[product.id]
            fixed = op._gs25_get_suggested_qty(base["forecast"])
            calc = {
                "configured": op.gs25_minmax_method, "method": "fixed", "as_of": str(now),
                "min": op.product_min_qty, "max": op.product_max_qty, "pack": op.gs25_pack_qty,
                "supply": supply[product.id], "raw": fixed, "quantity": fixed, "warnings": [],
                **{key: base[key] for key in ("eligible", "incoming", "outgoing", "forecast")},
            }
            if op in adaptive:
                dates = {key: sales[key] for key in ("date_from", "date_to", "complete_days", "coverage")}
                complete = sales["complete_days"]
                total = sales["totals"].get(product.id, 0.0)
                calc.update(dates, total=total, ads=max(0.0, total / complete) if complete else None,
                            lead=lead, cycle=op.gs25_cycle_days,
                            safety=op.gs25_safety_stock if op.gs25_safety_stock_set else None)
                if (not op.active or not op.gs25_is_replenishment or lead < 0 or op.gs25_cycle_days <= 0
                        or not op.gs25_safety_stock_set or op.gs25_safety_stock < 0
                        or op.gs25_pack_qty <= 0
                        or not op._gs25_is_order_multiple(op.gs25_pack_qty, op.product_uom.rounding)):
                    calc["fallback"] = "configuration"
                elif complete < MIN_COMPLETE_DAYS:
                    calc["fallback"] = "coverage"
                else:
                    horizon = lead + op.gs25_cycle_days
                    horizons[product.id] = now + timedelta(days=horizon)
                    calc.update(method="adaptive", horizon=horizon)
            decisions[op.id] = calc

        usable = adaptive.filtered(lambda op: decisions[op.id]["method"] == "adaptive")
        timed = warehouse._gs25_adaptive_forecast(usable.product_id, forecasts, now, horizons)
        for op in usable:
            product = op.product_id
            calc = decisions[op.id]
            calc.update(timed[product.id])
            calc.update(op._gs25_adaptive_calculation(calc["forecast"], calc["ads"], calc["supply"], lead))
            unit = product.uom_id
            if unit.compare(calc["minimum_projected"], 0) < 0:
                calc["warnings"].append("before_eta")
            if (unit.compare(calc["late_incoming"], 0) > 0
                    and unit.compare(calc["late_peak"] + calc["quantity"], calc["max"]) > 0):
                calc["warnings"].append("late_overflow")
            for flag in ("late_incoming", "unknown_incoming", "overdue_incoming"):
                if unit.compare(calc[flag], 0) > 0:
                    calc["warnings"].append(flag)
        return decisions

    def _gs25_check_replenishment_decision(self, line, actual):
        previous = line.replenishment_basis or {}
        if previous.get("method", "fixed") != actual["method"]:
            raise ValidationError(_("Phương pháp tính đã thay đổi. Yêu cầu rà soát và duyệt lại %s.", line.product_id.display_name))
        if actual["method"] == "adaptive":
            unit = line.uom_id
            if (unit.compare(line.approved_qty, actual["quantity"]) > 0
                    or not line.orderpoint_id._gs25_is_order_multiple(line.approved_qty, actual["pack"])):
                raise ValidationError(_("Lượng đã duyệt của %s vượt mức hiện tại hoặc sai bội đặt. Yêu cầu duyệt lại.",
                                        line.product_id.display_name))


class GS25AdaptiveProposalLine(models.Model):
    _inherit = "gs25.replenishment.proposal.line"

    replenishment_basis = fields.Json(string="Căn cứ bổ sung", readonly=True, copy=False)

    def _gs25_replenishment_basis_facts(self):
        self.ensure_one()
        basis = self.replenishment_basis
        if not basis:
            return []
        modes = {"fixed": _("Min–Max cố định"), "adaptive": _("Min–Max thích ứng")}
        facts = [
            {"label": _("Phương pháp cấu hình"), "value": modes[basis["configured"]]},
            {"label": _("Phương pháp sử dụng"), "value": modes[basis["method"]]},
            {"label": _("Thời điểm tính"), "value": format_datetime(self.env, fields.Datetime.to_datetime(basis["as_of"]))},
        ]
        fallback = {
            "coverage": _("Chưa có đủ bằng chứng ngày POS đầy đủ (tối thiểu đề xuất 23/28 ngày)."),
            "configuration": _("Thiếu chu kỳ đặt, tồn an toàn hoặc bội số hợp lệ."),
        }.get(basis.get("fallback"))
        if fallback:
            facts.append({"label": _("Lý do dùng cố định"), "value": fallback})
        if "date_from" in basis:
            facts += [{"label": _("Cửa sổ ADS"), "value": "%s – %s" % (basis["date_from"], basis["date_to"])},
                      {"label": _("Ngày POS đầy đủ"), "value": "%s/28 (%s%%)" %
                       (basis["complete_days"], round(basis["coverage"] * 100, 1))}]
        fields_and_labels = [
            ("total", _("Tổng bán hợp lệ")), ("ads", _("ADS")), ("min", _("Min")), ("max", _("Max")),
            ("lead", _("Lead time (ngày)")), ("cycle", _("Chu kỳ (ngày)")), ("horizon", _("Kỳ bảo vệ (ngày)")),
            ("safety", _("Tồn an toàn")), ("pack", _("Bội đặt")), ("eligible", _("Tồn đủ điều kiện E")),
            ("incoming", _("Đang về I")), ("outgoing", _("Đang ra O")), ("forecast", _("Dự báo F")),
            ("threshold", _("Điểm đặt s")), ("target", _("Mức mục tiêu S")), ("raw", _("Lượng thô Qraw")),
            ("packed", _("Lượng theo bội Qpack")), ("cap", _("Giới hạn Qcap")), ("quantity", _("Lượng đề xuất Q")),
            ("supply", _("Khả dụng DW")), ("unmet", _("Nhu cầu chưa đáp ứng")), ("pack_increase", _("Tăng do quy cách")),
            ("late_incoming", _("Về ngoài kỳ")), ("overdue_incoming", _("Đang về quá ETA")),
            ("unknown_incoming", _("Chưa có ETA")), ("minimum_projected", _("Tồn dự báo thấp nhất trong kỳ")),
        ]
        facts += [{"label": label, "value": basis[key] if basis[key] is not None else "—"}
                  for key, label in fields_and_labels if key in basis]
        reasons = {
            "supply": _("DW thiếu nguồn"), "max": _("Giới hạn Max"), "no_pack": _("Chưa đủ một bội đặt"),
            "pack": _("Giữ nguyên quy cách đóng gói"), "rounded_up": _("Tăng lượng theo bội đặt"),
            "before_eta": _("Nguy cơ thiếu hàng trước khi nhận"), "late_overflow": _("Nguy cơ vượt Max khi chuyến muộn về"),
            "late_incoming": _("Hàng ngoài kỳ không cộng vào I"),
            "overdue_incoming": _("Hàng quá ETA chưa được tính vào I"),
            "unknown_incoming": _("Hàng thiếu ETA chưa được tính vào I"),
        }
        if basis["warnings"]:
            facts.append({"label": _("Cảnh báo"), "value": " · ".join(reasons[key] for key in basis["warnings"])})
        return facts
