/** @odoo-module **/

import { Component, onMounted, useState } from "@odoo/owl";
import { DateTimeInput } from "@web/core/datetime/datetime_input";
import { deserializeDate, serializeDate } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class GS25Dashboard extends Component {
    static template = "gs25_dashboard.Dashboard";
    static components = { DateTimeInput };
    static props = ["action", "*"];

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.state = useState({
            data: null, tab: this.props.action.params.tab || null, dateFrom: "", dateTo: "", loading: true, error: "",
        });
        this.request = 0;
        onMounted(() => this.load());
    }

    async load(tab = this.state.tab) {
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call(this.props.action.params.model, "get_dashboard", [
                tab, this.state.dateFrom || null, this.state.dateTo || null,
            ]);
            if (request === this.request) {
                Object.assign(this.state, { data, tab: data.tab, dateFrom: data.date_from, dateTo: data.date_to });
            }
        } catch (error) {
            if (request === this.request) {
                const expected = ["odoo.exceptions.AccessError", "odoo.exceptions.ValidationError"];
                this.state.error = expected.includes(error.data?.name)
                    ? error.data.message
                    : "Không tải được dữ liệu báo cáo. Hãy thử lại.";
            }
        } finally {
            if (request === this.request) {
                this.state.loading = false;
            }
        }
    }

    apply(event) {
        event.preventDefault();
        return this.load();
    }

    dateValue(value) {
        return value ? deserializeDate(value) : false;
    }

    setDate(field, value) {
        this.state[field] = value ? serializeDate(value) : "";
    }

    open(action) {
        return this.actionService.doAction(action);
    }

    barWidth(chart, row) {
        const maximum = chart.rows.reduce((max, item) => Math.max(max, item.value), 0);
        return maximum ? `${100 * row.value / maximum}%` : "0%";
    }
}

registry.category("actions").add("gs25_dashboard.overview", GS25Dashboard);
