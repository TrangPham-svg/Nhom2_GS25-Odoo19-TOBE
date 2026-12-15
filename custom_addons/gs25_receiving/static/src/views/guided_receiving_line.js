/** @odoo-module **/

import { Component, useState, xml } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class GuidedReceivingLine extends Component {
    static props = ["record", "*"];
    static template = xml`
        <button type="button" class="btn btn-link py-0 px-1"
                t-att-data-gs25-guided-line="focusKey" t-att-disabled="state.open"
                t-on-click.stop="openLine">
            <t t-esc="label"/>
        </button>`;

    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        this.state = useState({ open: false });
    }

    get focusKey() {
        const { resId, resModel } = this.props.record;
        return `${resModel}:${resId}`;
    }

    get label() {
        return this.props.record.resModel === "gs25.receiving.quality.line"
            ? _t("Mở dòng QC")
            : _t("Mở dòng kiểm đếm");
    }

    async openLine(event) {
        if (this.state.open) {
            return;
        }
        this.state.open = true;
        const key = this.focusKey;
        const form = event.currentTarget.closest(".o_form_view");
        const record = this.props.record;
        try {
            const action = await this.orm.call(record.resModel, "action_gs25_gw_open_line", [[record.resId]], {
                context: record.context,
            });
            await this.action.doAction(action, {
                onClose: async () => {
                    try {
                        if (form?.isConnected) {
                            await record.model.root.load();
                        }
                    } finally {
                        this.state.open = false;
                        browser.requestAnimationFrame(() => browser.requestAnimationFrame(() => {
                            const target = form?.querySelector(`[data-gs25-guided-line="${key}"]`);
                            if (target && !target.disabled) {
                                target.focus({ preventScroll: true });
                                target.scrollIntoView({ block: "nearest" });
                            }
                        }));
                    }
                },
            });
        } catch (error) {
            this.state.open = false;
            throw error;
        }
    }
}

registry.category("view_widgets").add("gs25_guided_receiving_line", { component: GuidedReceivingLine });

