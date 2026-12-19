/** @odoo-module **/

import { useState, useSubEnv } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { FormCompiler } from "@web/views/form/form_compiler";
import { FormRenderer } from "@web/views/form/form_renderer";
import { formView } from "@web/views/form/form_view";

const NATIVE_COMMANDS = {
    action_submit: "submit",
    action_approve: "approve",
    action_create_supply_order: "order",
    action_refresh_lines: "refresh",
    action_open_return_wizard: "return",
    action_open_reject_wizard: "reject",
    action_cancel: "cancel",
    action_delete_draft: "delete",
};

class ProposalFormCompiler extends FormCompiler {
    compileHeader(el, params) {
        const header = super.compileHeader(el, params);
        for (const slot of header.querySelectorAll("StatusBarButtons > t[t-set-slot]")) {
            const button = slot.firstElementChild;
            const name = JSON.parse(button?.getAttribute("clickParams") || "{}").name;
            const command = NATIVE_COMMANDS[name];
            if (command) {
                const visible = slot.getAttribute("isVisible");
                slot.setAttribute("isVisible", `(${visible}) && !__comp__.hasProposalCommand(${JSON.stringify(command)})`);
            }
        }
        return header;
    }
}

class ProposalFormRenderer extends FormRenderer {
    setup() {
        super.setup();
        this.proposalCommands = useState({ recordId: null, keys: [] });
        useSubEnv({ gs25ProposalCommands: this.proposalCommands });
    }

    hasProposalCommand(key) {
        return this.proposalCommands.recordId === this.props.record.resId && this.proposalCommands.keys.includes(key);
    }
}

registry.category("views").add("gs25_replenishment_proposal", {
    ...formView,
    Compiler: ProposalFormCompiler,
    Renderer: ProposalFormRenderer,
});
