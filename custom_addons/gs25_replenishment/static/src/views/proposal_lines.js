/** @odoo-module **/

import { onWillUpdateProps, useState } from "@odoo/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { x2ManyCommands } from "@web/core/orm_service";
import { registry } from "@web/core/registry";
import { Mutex } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { X2ManyField, x2ManyField } from "@web/views/fields/x2many/x2many_field";
import { ListRenderer } from "@web/views/list/list_renderer";

function normalize(value) {
    return String(value || "").toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "").replaceAll("đ", "d");
}

function visibleRecords(list, query) {
    return list.records.filter(({ data }) => !query || [
        data.product_search_name,
        data.product_search_code,
        data.product_search_barcode,
    ].some((value) => normalize(value).includes(query)));
}

function lineId(record) {
    return record.resId || record._virtualId;
}

class ProposalLinesRenderer extends ListRenderer {
    static props = [...ListRenderer.props, "query", "selected"];
    static template = "gs25_replenishment.ProposalLinesList";
    static rowsTemplate = "gs25_replenishment.ProposalLinesRows";
    static recordRowTemplate = "gs25_replenishment.ProposalLinesRow";

    get hasSelectors() {
        return this.props.allowSelectors;
    }

    get visibleRecords() {
        return visibleRecords(this.props.list, this.props.query);
    }

    get selectAll() {
        const records = this.visibleRecords;
        return Boolean(records.length && records.every((record) => this.isSelected(record)));
    }

    get partiallySelected() {
        return !this.selectAll && this.visibleRecords.some((record) => this.isSelected(record));
    }

    isSelected(record) {
        return this.props.selected.has(lineId(record));
    }

    toggleSelection() {
        if (this.hasSelectors && this.canSelectRecord) {
            const update = this.selectAll ? "delete" : "add";
            for (const record of this.visibleRecords) {
                this.props.selected[update](lineId(record));
            }
        }
    }

    toggleRecordSelection(record) {
        if (this.hasSelectors && this.canSelectRecord) {
            const id = lineId(record);
            if (!this.props.selected.delete(id)) {
                this.props.selected.add(id);
            }
        }
    }
}

class ProposalLinesField extends X2ManyField {
    static template = "gs25_replenishment.ProposalLinesField";
    static components = { ...X2ManyField.components, ListRenderer: ProposalLinesRenderer };

    setup() {
        super.setup();
        this.filter = useState({ search: "", selected: new Set() });
        this.searchMutex = new Mutex();
        this.proposalId = lineId(this.props.record);
        this.dialog = useService("dialog");
        onWillUpdateProps(({ record }) => {
            const proposalId = lineId(record);
            if (proposalId !== this.proposalId) {
                this.proposalId = proposalId;
                this.filter.search = "";
                this.filter.selected.clear();
                this.unfilteredPage = undefined;
            }
        });
    }

    get selectedIds() {
        return this.list.currentIds.filter((id) => this.filter.selected.has(id));
    }

    get visibleLines() {
        return visibleRecords(this.list, this.query);
    }

    get query() {
        return normalize(this.filter.search.trim());
    }

    get canRemove() {
        const { can_remove_lines, submitted_date, returned_date } = this.props.record.data;
        return !this.props.readonly && Boolean(can_remove_lines) && !submitted_date && !returned_date
            && this.activeActions.delete;
    }

    get rendererProps() {
        return { ...super.rendererProps, query: this.query, selected: this.filter.selected,
            allowSelectors: this.canRemove };
    }

    onSearch(event) {
        this.filter.search = event.currentTarget.value;
        const list = this.list;
        return this.searchMutex.exec(async () => {
            if (this.list !== list) {
                return;
            }
            if (this.query && (list.offset || list.limit < list.count)) {
                this.unfilteredPage ||= { offset: list.offset, limit: list.limit };
                await list.load({ limit: list.count, offset: 0 });
            } else if (!this.query && this.unfilteredPage) {
                const { offset, limit } = this.unfilteredPage;
                this.unfilteredPage = undefined;
                await list.load({ limit, offset: Math.min(offset, this.lastPageOffset(list.count, limit)) });
            }
        });
    }

    lastPageOffset(count, limit) {
        return Math.floor(Math.max(0, count - 1) / limit) * limit;
    }

    async selectWholeProposal() {
        const list = this.list;
        if (!this.canRemove || !(await list.leaveEditMode()) || this.list !== list) {
            return;
        }
        for (const id of list.currentIds) {
            this.filter.selected.add(id);
        }
    }

    removeSelected() {
        const ids = this.selectedIds;
        if (!this.canRemove || !ids.length) {
            return;
        }
        const list = this.list;
        const visible = new Set(this.visibleLines.map(lineId));
        const hidden = ids.filter((id) => !visible.has(id)).length;
        const warning = hidden ? ` Có ${hidden} dòng đang không hiển thị cũng sẽ bị xóa.` : "";
        this.dialog.add(ConfirmationDialog, {
            title: "Xóa dòng đã chọn",
            body: `Xóa ${ids.length} dòng khỏi phiếu đề xuất?${warning} Thay đổi được áp dụng khi lưu phiếu.`,
            confirmLabel: "Xóa dòng",
            cancelLabel: "Quay lại",
            cancel: () => {},
            confirm: async () => {
                if (this.list !== list || !this.canRemove || !(await list.leaveEditMode())) {
                    return;
                }
                const current = new Set(list.currentIds);
                const toDelete = ids.filter((id) => current.has(id));
                if (!toDelete.length) {
                    return;
                }
                await list.applyCommands(toDelete.map((id) => x2ManyCommands.delete(id)));
                for (const id of toDelete) {
                    this.filter.selected.delete(id);
                }
                if (list.offset && list.offset >= list.count) {
                    await list.load({ offset: this.lastPageOffset(list.count, list.limit) });
                }
            },
        });
    }
}

registry.category("fields").add("gs25_proposal_lines", { ...x2ManyField, component: ProposalLinesField });
