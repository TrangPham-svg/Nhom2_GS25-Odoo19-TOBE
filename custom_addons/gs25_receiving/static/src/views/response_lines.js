/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Field } from "@web/views/fields/field";
import { X2ManyField } from "@web/views/fields/x2many/x2many_field";
import { ListRenderer } from "@web/views/list/list_renderer";

const responseInputs = new Set(["proposed_method", "quantity", "verification", "note"]);

class ResponseField extends Field {
    get fieldComponentProps() {
        const props = super.fieldComponentProps;
        if (responseInputs.has(this.props.name)) {
            // The four response inputs can edit the wizard buffer before the list enters row edit mode.
            props.readonly = Boolean(this.props.readonly);
        }
        return props;
    }
}

class ResponseListRenderer extends ListRenderer {
    static components = { ...ListRenderer.components, Field: ResponseField };

    get getEmptyRowIds() {
        return [];
    }

    canUseFormatter(column, record) {
        return !responseInputs.has(column.name) && super.canUseFormatter(column, record);
    }

    onCellClicked(record, column, ev, newWindow) {
        if (!responseInputs.has(column.name) || this.props.readonly) {
            return super.onCellClicked(record, column, ev, newWindow);
        }
    }
}

class ResponseLinesField extends X2ManyField {
    static components = { ...X2ManyField.components, ListRenderer: ResponseListRenderer };
}

const fieldRegistry = registry.category("fields");
fieldRegistry.add("gs25_receiving_response_lines", {
    ...fieldRegistry.get("one2many"),
    component: ResponseLinesField,
});
