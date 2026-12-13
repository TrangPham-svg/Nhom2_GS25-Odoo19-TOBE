from ast import literal_eval
from datetime import datetime, time, timedelta
from textwrap import shorten

from pytz import UTC, timezone

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import date_utils, formatLang


class Dashboard(models.AbstractModel):
    _name = "gs25.dashboard"
    _description = "Thành phần báo cáo GS25"
    _dashboard_tabs = ()

    @api.model
    def get_dashboard(self, tab=None, date_from=None, date_to=None):
        if not self._dashboard_tabs:
            raise AccessError("Dashboard này không có nguồn dữ liệu.")
        self._check_dashboard_actor()
        tabs = {key: {"label": label, "period": period} for key, label, period in self._dashboard_tabs}
        tab = tab or next(iter(tabs))
        if not isinstance(tab, str) or tab not in tabs:
            raise ValidationError("Không tìm thấy mục báo cáo.")
        today = fields.Date.context_today(self)
        try:
            date_from = fields.Date.to_date(date_from) if date_from else today - timedelta(days=29)
            date_to = fields.Date.to_date(date_to) if date_to else today
            if date_from > date_to:
                raise ValueError()
            start = self._dashboard_midnight(date_from)
            stop = self._dashboard_midnight(date_to + timedelta(days=1))
        except (TypeError, ValueError, OverflowError):
            raise ValidationError("Chọn khoảng ngày hợp lệ. Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.") from None

        # Always take company and language from the ORM context. The caller can only choose a tab and dates.
        return {
            "company": self.env.company.display_name,
            "tabs": tabs,
            "tab": tab,
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "period_label": "%s – %s" % (date_from.strftime("%d/%m/%Y"), date_to.strftime("%d/%m/%Y")),
            **self._dashboard_section(tab, start, stop),
        }

    def _check_dashboard_actor(self):
        raise AccessError("Bạn không có quyền xem Dashboard GS25.")

    def _dashboard_midnight(self, day):
        tz = timezone(self.env.context.get("tz") or self.env.user.tz or "UTC")
        return tz.localize(datetime.combine(day, time.min)).astimezone(UTC).replace(tzinfo=None)

    def _period_domain(self, field, start, stop):
        return [(field, ">=", fields.Datetime.to_string(start)), (field, "<", fields.Datetime.to_string(stop))]

    def _company_domain(self):
        return [("company_id", "=", self.env.company.id)]

    def _window(self, model, label, domain, *, xml_id=None, view=None, search=None, action=None):
        if not self.env[model].has_access("read"):
            return False
        if xml_id:
            action = self.env["ir.actions.actions"]._for_xml_id(xml_id)
        action = dict(action or {
            "type": "ir.actions.act_window", "res_model": model, "views": [(False, "list"), (False, "form")],
        })
        if action["res_model"] != model:
            raise ValidationError("Nguồn chi tiết không khớp với báo cáo.")
        # A scoped window reuses report views, not the persisted action's URL.
        # Restoring that URL would reload the unscoped action from the server.
        for key in ("id", "path", "xml_id"):
            action.pop(key, None)
        base = action.get("domain") or []
        if isinstance(base, str):
            base = literal_eval(base)
        context = action.get("context") or {}
        if isinstance(context, str):
            context = literal_eval(context)
        action.update(name=label, domain=list(base) + domain, target="current",
                      context={key: value for key, value in context.items() if not key.startswith("search_default_")})
        if view:
            action["views"] = [(self.env.ref(view).id, "list"), (False, "form")]
        if search:
            action["search_view_id"] = (self.env.ref(search).id, "")
        return action

    def _number(self, value, unit=None):
        return formatLang(self.env, value, dp="Product Unit") if unit else formatLang(self.env, value, digits=0)

    def _indicator(self, label, value, unit, *, action=False, tone="", detail=""):
        return {"label": label, "value": value, "unit": unit, "tone": tone, "action": action,
                "display": self._number(value) if value is not None else "—", "detail": detail}

    def _product_axis_label(self, product):
        label = ' · '.join(filter(None, (product.default_code, product.name)))
        return shorten(label, width=27, placeholder='…') if len(label) > 27 else label

    def _status_chart(self, model, domain, field, title, unit, *, xml_id=None, view=None, selection=None, state_tones=None):
        source = self.env[model]
        if not selection:
            selection = source.fields_get([field], ["selection"])[field]["selection"]
        labels = dict(selection)
        tones = {
            "done": "success", "completed": "success", "ordered": "success", "closed": "success",
            "waiting": "warning", "pending": "warning", "approved": "info", "handling": "info",
            "draft": "secondary", "cancel": "secondary_dark", "cancelled": "secondary_dark", "rejected": "danger",
            **(state_tones or {}),
        }
        rows = [
            self._indicator(labels.get(status) or "Chưa phân loại", count, unit,
                            tone=tones.get(status, "neutral" if status else "secondary"),
                            action=self._window(model, title, domain + [(field, "=", status)], xml_id=xml_id, view=view))
            for status, count in source._read_group(domain, [field], ["__count"])
        ]
        return {"title": title, "type": "doughnut", "rows": rows}

    def _activity_chart(self, model, domain, field, start, stop, title, unit, action):
        tz = self.env.context.get("tz") or self.env.user.tz or "UTC"
        start_day = UTC.localize(start).astimezone(timezone(tz)).date()
        stop_day = UTC.localize(stop).astimezone(timezone(tz)).date()
        days = (stop_day - start_day).days
        period, step, label = (
            ("month", {"months": 1}, "%m/%Y") if days > 120 else
            ("week", {"weeks": 1}, "%d/%m/%Y") if days > 45 else
            ("day", {"days": 1}, "%d/%m")
        )
        group = field + ":" + period
        counts = {fields.Date.to_date(bucket): count for bucket, count in
                  self.env[model].with_context(tz=tz)._read_group(domain, [group], ["__count"], order=group)
                  if bucket}
        rows = []
        cursor = fields.Date.to_date(date_utils.start_of(start_day, period))
        while cursor < stop_day:
            end = date_utils.add(cursor, **step)
            lower, upper = self._dashboard_midnight(cursor), self._dashboard_midnight(end)
            bucket_domain = domain + self._period_domain(field, lower, upper)
            count = counts.get(cursor, 0)
            rows.append(self._indicator(cursor.strftime(label), count, unit,
                                        action=action(bucket_domain) if count else False))
            cursor = end
        headings = {"day": "ngày", "week": "tuần", "month": "tháng"}
        return {"title": "%s theo %s" % (title, headings[period]), "type": "line", "rows": rows}
