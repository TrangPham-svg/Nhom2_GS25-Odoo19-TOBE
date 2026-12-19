/** @odoo-module **/

import { Component, onMounted, onWillStart, useEffect, useRef, useState } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { DateTimeInput } from "@web/core/datetime/datetime_input";
import { deserializeDate, serializeDate } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const TONES = {
    success: "#198754", warning: "#997404", danger: "#bb2d3b",
    info: "#0b7285", info_dark: "#13505b", secondary: "#6c757d", secondary_dark: "#424a52",
    neutral: "#714b67", warning_dark: "#81531b", warning_light: "#aa6800", warning_deep: "#6f4800",
    info_light: "#287b6d",
};
const PALETTE = ["#714b67", "#0b7285", "#198754", "#997404", "#bb2d3b", "#6c757d"];

class DashboardChart extends Component {
    static template = "gs25_dashboard.Chart";
    static props = ["chart", "open"];

    setup() {
        this.canvas = useRef("canvas");
        onWillStart(async () => {
            try {
                await loadBundle("web.chartjs_lib");
                this.chartAvailable = Boolean(window.Chart);
            } catch {
                // Keep values and links usable if the chart library fails to load.
            }
        });
        useEffect((canvas, chart) => {
            if (!canvas || !window.Chart) {
                return;
            }
            const plot = this.draw(canvas, chart);
            return () => plot.destroy();
        }, () => [this.canvas.el, this.props.chart]);
    }

    color(row, index) {
        return this.props.chart.type === "line" ? PALETTE[0] : TONES[row.tone] || PALETTE[index % PALETTE.length];
    }

    draw(canvas, chart) {
        const { rows } = chart;
        const type = chart.type || "bar";
        const doughnut = type === "doughnut";
        const color = rows.map((row, index) => this.color(row, index));
        const unit = rows[0].unit;
        const horizontal = chart.horizontal;
        const axis = chart.axis || "count";
        const number = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
        const values = {
            beginAtZero: true,
            title: { display: true, text: unit, font: { size: 13 } },
            ticks: { font: { size: 13 }, callback: (value) => number.format(value) + (axis === "percent" ? "%" : "") },
        };
        if (axis === "count") {
            values.ticks.precision = 0;
        } else if (axis === "percent") {
            Object.assign(values, { min: 0, max: 100 });
            values.ticks.stepSize = 20;
        }
        const categories = { ticks: { font: { size: 13 }, autoSkip: true, maxTicksLimit: 7 } };
        const datasets = chart.series ? chart.series.map((label, index) => ({
            label, data: rows.map((row) => row.values[index]), backgroundColor: PALETTE[index],
        })) : [{
            data: rows.map((row) => row.value),
            backgroundColor: type === "line" ? PALETTE[0] : color,
            borderColor: type === "line" ? PALETTE[0] : undefined,
            borderWidth: doughnut ? 2 : undefined,
            tension: 0.18,
        }];
        return new window.Chart(canvas, {
            type,
            data: { labels: rows.map((row) => row.axis_label || row.label), datasets },
            options: {
                indexAxis: horizontal ? "y" : "x",
                maintainAspectRatio: false,
                animation: false,
                scales: doughnut ? undefined : horizontal ? { x: values, y: categories } : { y: values, x: categories },
                plugins: {
                    legend: { display: Boolean(chart.series), labels: { font: { size: 13 } } },
                    tooltip: { callbacks: {
                        title: ([point]) => point ? rows[point.dataIndex].label : "",
                        label: ({ dataIndex, datasetIndex }) => {
                            const row = rows[dataIndex];
                            if (chart.series) {
                                return chart.series[datasetIndex] + ": " + row.displays[datasetIndex] + " " + unit;
                            }
                            const percent = doughnut ? " · " + this.share(row) : "";
                            return row.display + (unit === "%" ? unit : " " + unit) + percent;
                        },
                    } },
                },
                onClick: (_event, points) => {
                    const action = rows[points[0]?.index]?.action;
                    if (action) {
                        this.props.open(action);
                    }
                },
            },
        });
    }

    share(row) {
        const total = this.props.chart.rows.reduce((sum, item) => sum + item.value, 0);
        return new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: 1 })
            .format(total ? row.value / total : 0);
    }
}

class GS25Dashboard extends Component {
    static template = "gs25_dashboard.Dashboard";
    static components = { DateTimeInput, DashboardChart };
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

    get charts() {
        return (this.state.data?.charts || []).filter((chart) => chart.rows.some((row) =>
            chart.show_zero || (row.values || [row.value]).some((value) => value > 0)));
    }

    get tables() {
        return (this.state.data?.tables || []).filter((table) => table.rows.length);
    }
}

registry.category("actions").add("gs25_dashboard.overview", GS25Dashboard);
