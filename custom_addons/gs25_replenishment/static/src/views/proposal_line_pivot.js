/** @odoo-module **/

import { registry } from "@web/core/registry";
import { PivotModel } from "@web/views/pivot/pivot_model";
import { pivotView } from "@web/views/pivot/pivot_view";

class GS25ProposalLinePivotModel extends PivotModel {
    load(searchParams) {
        // Bộ lọc yêu thích cũ có thể lưu thước đo cộng số lượng khác đơn vị.
        return super.load({
            ...searchParams,
            context: { ...searchParams.context, pivot_measures: ["__count"] },
        });
    }
}

registry.category("views").add("gs25_proposal_line_pivot", {
    ...pivotView,
    Model: GS25ProposalLinePivotModel,
});
