/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useEffect, useExternalListener, useRef, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { roundPrecision } from "@web/core/utils/numbers";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";
import { useSetupAction } from "@web/search/action_hook";

const TABLE_TABS = new Set(["products", "shipments", "dispatch_plan", "moves", "count", "quality", "case_lines", "shelf"]);
const EMPTY_COMMANDS = Object.freeze([]);

class WorkspacePager extends Component {
    static template = "gs25_replenishment.WorkspacePager";
    static props = { data: Object, onPage: Function, position: String };
    get lastPage() {
        return Math.max(0, Math.ceil(this.props.data.total / this.props.data.size) - 1);
    }
}

class WorkspaceTable extends Component {
    static template = "gs25_replenishment.WorkspaceTable";
    static components = { WorkspacePager };
    static props = { data: Object, onPage: Function, onSelect: { type: Function, optional: true },
        onToggle: { type: Function, optional: true }, selected: { type: Object, optional: true },
        compactPager: { type: Boolean, optional: true }, actionLabel: { type: String, optional: true },
        orderedProducts: { type: Boolean, optional: true }, proposalProducts: { type: Boolean, optional: true },
        editorsOnly: { type: Boolean, optional: true } };
}

class WorkspaceDrawer extends Component {
    static template = "gs25_replenishment.WorkspaceDrawer";
    static components = { Dialog };
    static props = { close: Function, detail: Object };
}

class GS25Document extends Component {
    static template = "gs25_replenishment.GS25Document";
    static components = { WorkspaceTable, WorkspacePager };
    static props = { record: Object, readonly: Boolean, kind: String };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.heading = useRef("heading");
        this.table = useRef("table");
        this.taskHeading = useRef("taskHeading");
        this.taskTrigger = null;
        this.previewRequest = 0;
        this.state = useState({
            loading: Boolean(this.props.record.resId), error: null, detail: null, tab: "overview",
            task: null, actionError: null, busy: false, uncertain: false, selected: {}, data: null, query: "", filter: "all", dirty: false, showNative: false,
        });
        this.state.countDrafts = {};
        this.request = 0;
        const proposalHeader = this.props.kind === "proposal" && this.env.gs25ProposalCommands;
        if (proposalHeader) {
            useEffect((recordId, commands) => {
                proposalHeader.recordId = recordId;
                proposalHeader.keys = commands.map(({ key }) => key);
                return () => {
                    proposalHeader.recordId = null;
                    proposalHeader.keys = [];
                };
            }, () => [this.props.record.resId, this.proposalCommands]);
        }
        useEffect((task, heading) => {
            if (task && heading) {
                heading.focus();
            }
        }, () => [this.state.task, this.taskHeading.el]);
        useSetupAction({ beforeLeave: () => this.confirmLeave() });
        useExternalListener(browser, "beforeunload", (event) => {
            if (this.state.dirty) {
                event.preventDefault();
                event.returnValue = "";
            }
        });
        useEffect((id) => {
            ++this.request;
            this.dismissTask();
            this.countStorageKey = `gs25.count.${session.db}.${session.uid}.${id}`;
            this.state.countDrafts = this.props.kind === "receipt" ? this.readCountDrafts() : {};
            Object.assign(this.state, {
                detail: null, data: null, error: null, selected: {}, query: "", filter: "all", showNative: false,
            });
            if (id) {
                this.loadDetail(this.props.kind === "proposal" ? "products" : "overview");
            }
            return () => {
                ++this.request;
                ++this.previewRequest;
            };
        }, () => [this.props.record.resId]);
    }

    markDirty(dirty) {
        this.state.dirty = dirty;
    }

    confirmLeave() {
        if (this.state.busy) {
            return false;
        }
        if (!this.state.dirty) {
            return true;
        }
        return new Promise((resolve) => {
            this.dialog.add(ConfirmationDialog, {
                title: _t("Dữ liệu chưa lưu"),
                body: _t("Rời màn hình sẽ bỏ các thay đổi chưa lưu."),
                confirmLabel: _t("Bỏ thay đổi"),
                cancelLabel: _t("Ở lại"),
                confirm: () => {
                    this.dismissTask();
                    resolve(true);
                },
                cancel: () => resolve(false),
                dismiss: () => resolve(false),
            });
        });
    }

    call(method, ...args) {
        return this.orm.call("stock.picking", method, args);
    }

    get filters() {
        return [
            ["all", _t("Tất cả")], ["unprocessed", _t("Chưa đếm")],
            ["counted", _t("Đã đếm")], ["matched", _t("Khớp")],
            ["shortage", _t("Thiếu")], ["excess", _t("Thừa")], ["discrepancy", _t("Sai lệch")],
        ];
    }

    get showTable() {
        return this.state.detail && TABLE_TABS.has(this.state.tab)
            && (!this.stitchDX || this.state.tab === "products");
    }

    get receiptView() {
        return this.state.detail?.receipt;
    }

    readCountDrafts() {
        try {
            return JSON.parse(browser.sessionStorage.getItem(this.countStorageKey)) || {};
        } catch {
            return {};
        }
    }

    writeCountDrafts() {
        browser.sessionStorage.setItem(this.countStorageKey, JSON.stringify(this.state.countDrafts));
    }

    countDraft(row) {
        return this.state.countDrafts[row.id];
    }

    countValue(row) {
        return this.countDraft(row)?.qty ?? row.receipt_line.saved_qty ?? "";
    }

    updateCount(row, field, value) {
        if (!row.editor || this.state.busy) {
            return;
        }
        const existing = this.countDraft(row);
        const draft = existing || {
            id: row.id, revision: row.editor.revision,
            qty: this.countValue(row), confirmed: row.receipt_line.confirmed,
        };
        if (field === "qty" && String(draft.qty) !== String(value)) {
            draft.confirmed = false;
        }
        draft[field] = value;
        this.state.countDrafts[row.id] = draft;
        this.writeCountDrafts();
    }

    discardCountDraft(row) {
        delete this.state.countDrafts[row.id];
        this.writeCountDrafts();
    }

    countEnter(event) {
        if (event.key !== "Enter") {
            return;
        }
        event.preventDefault();
        const table = event.currentTarget.closest("tbody");
        const inputs = [...table.querySelectorAll(".gs25_count_qty:not(:disabled)")];
        inputs[inputs.indexOf(event.currentTarget) + 1]?.focus();
    }

    countDelta(row) {
        const line = row.receipt_line;
        const draft = this.countDraft(row);
        if (!draft) {
            return line.delta;
        }
        if (draft.qty === "" || !line.same_uom || line.result === "wrong") {
            return null;
        }
        return roundPrecision(Number(draft.qty) - line.shipped, line.rounding);
    }

    async saveCountDrafts() {
        if (this.state.busy || !this.state.detail) {
            return;
        }
        const { kind, id } = this.state.detail;
        const edits = Object.values(this.state.countDrafts);
        const errors = [];
        this.state.busy = true;
        this.state.actionError = null;
        try {
            for (const draft of edits) {
                if (draft.qty === "" || !Number.isFinite(Number(draft.qty)) || Number(draft.qty) < 0) {
                    errors.push(_t("Có dòng chưa nhập lượng hợp lệ."));
                    continue;
                }
                try {
                    await this.runWorkspaceOperation(kind, id, "save_count", {
                        id: draft.id, revision: draft.revision, counted_qty: Number(draft.qty),
                        is_counted: draft.confirmed,
                    });
                    this.discardCountDraft(draft);
                } catch (error) {
                    errors.push(error.data?.message || _t("Chưa rõ kết quả lưu. Đối chiếu dòng với máy chủ."));
                    if (!error.data) {
                        break;
                    }
                }
            }
            await this.refreshDocument(kind, id);
        } catch {
            errors.push(_t("Không tải lại được bảng kiểm đếm."));
        } finally {
            this.state.busy = false;
            if (errors.length) {
                this.state.actionError = [...new Set(errors)].join(" ");
            }
        }
    }

    async openReceiptRow(row, event) {
        const trigger = event.currentTarget;
        if (row.editor) {
            return this.openOperationRow(row, event);
        }
        if (await this.confirmLeave()) {
            this.showTask({ key: "receipt_preview", label: row.receipt_line.product, line: row.receipt_line }, trigger);
        }
    }

    get dispatchSurface() {
        return ["dispatch", "source_dispatch"].includes(this.props.kind);
    }

    get dispatchView() {
        return this.state.detail?.dispatch;
    }

    async openDispatchProduct(row, event) {
        const trigger = event.currentTarget;
        if (!(await this.confirmLeave())) {
            return;
        }
        this.showTask({ key: "dispatch_product", label: row.name, row_id: row.id, loading: true }, trigger);
        const ticket = ++this.previewRequest;
        try {
            const details = await this.call("gs25_dispatch_product_details", this.state.detail.id, row.id, this.state.detail.kind);
            if (ticket === this.previewRequest) {
                Object.assign(this.state.task, details);
            }
        } catch (error) {
            if (ticket === this.previewRequest) {
                this.state.actionError = error.data?.message || _t("Không tải được dữ liệu lô.");
            }
        } finally {
            if (ticket === this.previewRequest) {
                this.state.task.loading = false;
            }
        }
    }

    async openDispatchDocument(link) {
        if (!(await this.confirmLeave())) {
            return;
        }
        const ticket = this.request;
        try {
            const action = await this.call("gs25_dispatch_open_document", this.state.detail.id, link.kind, link.id, this.state.detail.kind);
            if (ticket === this.request) {
                return this.action.doAction(action);
            }
        } catch (error) {
            if (ticket === this.request) {
                this.state.actionError = error.data?.message || _t("Không mở được chứng từ.");
            }
        }
    }

    get dx() {
        return this.state.detail?.kind === "proposal" ? this.state.detail.replenishment : null;
    }

    get stitchDX() {
        return this.dx?.ordered || null;
    }

    get supplyComplete() {
        const supply = this.stitchDX;
        const stored = supply?.metrics.at(-1);
        return stored?.total > 0 && stored.value === stored.total && !supply.cases.length && !supply.next.length;
    }

    get proposalStage() {
        const { state, returned_date: returnedDate } = this.props.record.data;
        return state === "draft" && returnedDate ? "returned" : state;
    }

    get proposalPresentation() {
        const stage = this.proposalStage;
        const data = this.props.record.data;
        const steps = this.state.detail.steps;
        const presentation = {
            draft: { owner: _t("Người lập đề xuất"), condition: _t("Kiểm tra số liệu tồn và các dòng đề xuất.") },
            returned: { status: _t("Trả bổ sung"), guidance: _t("Bổ sung đề xuất trước khi gửi lại."), owner: _t("Người lập đề xuất"),
                condition: _t("Bổ sung theo lý do trả và gửi lại để duyệt."), tone: "gs25_stitch_warning" },
            waiting: { owner: _t("Cửa hàng trưởng"), condition: _t("Đối chiếu lượng đề xuất và ghi lý do nếu điều chỉnh."),
                tone: "gs25_stitch_warning" },
            approved: { owner: _t("Cửa hàng trưởng"), condition: _t("Xác nhận đặt hàng để tạo chứng từ cung ứng."),
                tone: "gs25_stitch_done" },
            rejected: { guidance: _t("Phiếu đã được từ chối."), condition: _t("Xem lý do từ chối trong thông tin phiếu."),
                tone: "gs25_rp_closed_status" },
            cancelled: { guidance: _t("Phiếu đã hủy."), condition: _t("Xem lý do hủy trong thông tin phiếu."),
                tone: "gs25_rp_closed_status" },
        }[stage] || {};
        if (stage === "returned") {
            return { ...presentation, steps: [
                { label: steps[0].label, state: "done" },
                { label: steps[1].label, state: "done" },
                { label: presentation.status, state: "current" },
            ] };
        }
        if (stage === "rejected" || stage === "cancelled") {
            const reached = [true, data.submitted_date, data.approved_date];
            return { ...presentation, steps: [
                ...steps.slice(0, 3).filter((step, index) => reached[index]).map((step) => ({
                    ...step, state: "done",
                })),
                { label: this.state.detail.status, state: "current" },
            ] };
        }
        return { ...presentation, steps };
    }

    get orderedTabs() {
        return [
            ["overview", _t("Tổng quan")],
            ["products", _t("Sản phẩm"), this.stitchDX.metrics[0].value],
            ["shipments", _t("Từng chuyến"), this.stitchDX.trips.length],
            ["documents", _t("Chứng từ"), this.stitchDX.documents.length],
        ];
    }

    displayQty(quantity) {
        return typeof quantity === "number" ? new Intl.NumberFormat("vi-VN", {
            maximumFractionDigits: 6,
        }).format(quantity) : quantity ?? "—";
    }

    get commands() {
        return this.dx?.commands || this.state.detail?.operations || [];
    }

    get proposalCommands() {
        return this.env.gs25ProposalCommands && !this.state.error && !this.state.showNative && !this.stitchDX
            ? this.dx?.commands || EMPTY_COMMANDS
            : EMPTY_COMMANDS;
    }

    get surfaceCommands() {
        return this.props.kind === "proposal" ? this.proposalCommands : this.commands;
    }

    get selectedRows() {
        return Object.entries(this.state.selected);
    }

    get tableAction() {
        if (this.dx && (["shipments", "products"].includes(this.state.tab))) {
            return this.openDxRow.bind(this);
        }
        if (this.state.data?.rows.some((row) => row.editor)) {
            return this.openOperationRow.bind(this);
        }
        return undefined;
    }

    async openOperationRow(row, event) {
        const trigger = event?.currentTarget;
        if (row.editor && await this.confirmLeave()) {
            this.openOperation(row.editor, trigger);
        }
    }

    openOperation(command, trigger) {
        const values = Object.fromEntries((command.fields || []).map((field) => [field.name, field.value]));
        if (command.key === "save_count") {
            values.counted_qty = command.count_line.saved_qty ?? "";
            const draft = this.state.countDrafts[command.row_id];
            if (draft) {
                values.counted_qty = draft.qty;
                values.is_counted = draft.confirmed;
                command = { ...command, revision: draft.revision };
            }
        }
        this.showTask({ ...command, operation: true, values }, trigger);
    }

    toggleProduct(row) {
        if (this.state.selected[row.id]) {
            delete this.state.selected[row.id];
        } else {
            this.state.selected[row.id] = row.cells[0];
        }
    }

    dismissTask() {
        this.previewRequest++;
        this.state.task = null;
        this.state.uncertain = false;
        this.state.actionError = null;
        this.markDirty(false);
    }

    showTask(task, trigger = document.activeElement) {
        this.dismissTask();
        this.taskTrigger = trigger;
        this.state.task = task;
    }

    get receivingDrawer() {
        const task = this.state.task;
        return Boolean(task?.case_line || (this.props.kind === "receipt" &&
            ["save_count", "save_quality", "receipt_preview"].includes(task?.key)));
    }

    get documentDrawer() {
        return this.receivingDrawer || Boolean(this.dx && this.state.task);
    }

    drawerBackdropWheel(event) {
        if (this.documentDrawer) {
            event.preventDefault();
        }
    }

    taskKeydown(event) {
        if (event.key === "Escape") {
            event.stopPropagation();
            return this.closeTask();
        }
        if (event.key !== "Tab" || !this.documentDrawer) {
            return;
        }
        const controls = Array.from(event.currentTarget.querySelectorAll(
            "button:enabled, a[href], input:enabled, select:enabled, textarea:enabled, [tabindex='0']"
        )).filter((control) => control.tabIndex >= 0 && control.getClientRects().length);
        const first = controls[0];
        const last = controls.at(-1);
        const focused = document.activeElement;
        if (!controls.includes(focused) || (event.shiftKey ? focused === first : focused === last)) {
            event.preventDefault();
            (event.shiftKey ? last : first)?.focus();
        }
    }

    async closeTask() {
        const trigger = this.taskTrigger;
        const rowId = this.state.task?.row_id;
        if (await this.confirmLeave()) {
            this.dismissTask();
            browser.setTimeout(() => {
                if (!this.state.task && document.activeElement === document.body) {
                    const row = rowId && this.table.el?.querySelector(`button[data-ws-row="${rowId}"]`);
                    (row || (trigger?.isConnected ? trigger : this.heading.el))?.focus();
                }
            }, 50);
        }
    }

    async openDxRow(row, event) {
        const trigger = event?.currentTarget;
        if (!(await this.confirmLeave())) {
            return;
        }
        if (this.stitchDX && row.product && this.state.tab === "products") {
            this.showTask({
                key: "product", label: row.product.name, row, row_id: row.id,
                progressColumns: this.state.data.columns.slice(2), loading: true,
            }, trigger);
            const ticket = ++this.previewRequest;
            try {
                const detail = await this.call("gs25_stitch_dx_product", this.state.detail.id, row.id);
                if (ticket === this.previewRequest) {
                    Object.assign(this.state.task, detail);
                    this.state.task.loading = false;
                }
            } catch {
                if (ticket === this.previewRequest) {
                    this.state.actionError = _t("Không đọc được dữ liệu lô của sản phẩm.");
                    this.state.task.loading = false;
                }
            }
            return;
        }
        if (this.state.tab === "products") {
            this.showTask(row.approval ? {
                key: "adjust", label: _t("Điều chỉnh lượng duyệt"), row,
                quantity: String(row.approval.quantity), reason: row.approval.reason,
            } : { key: "product", label: _t("Chi tiết sản phẩm"), row });
            return;
        }
        this.showTask({ key: "trip", label: row.cells[0], row, preview: null });
        return this.loadTrip();
    }

    async loadTrip(page = 0) {
        const task = this.state.task;
        const ticket = ++this.previewRequest;
        task.loading = true;
        this.state.actionError = null;
        try {
            const { id, kind } = task.row;
            const [detail, preview] = await Promise.all([
                task.detail || this.call("gs25_workspace_detail", kind, id),
                this.call("gs25_workspace_table", kind, id, kind === "receipt" ? "count" : "moves", page, "", "all"),
            ]);
            if (ticket === this.previewRequest) {
                task.detail = detail;
                task.preview = preview;
            }
        } catch (error) {
            if (ticket === this.previewRequest) {
                this.state.actionError = error.data?.message || _t("Không đọc được dữ liệu chuyến hàng.");
            }
        } finally {
            if (ticket === this.previewRequest) {
                task.loading = false;
            }
        }
    }

    async chooseCommand(command) {
        if (command.key === "confirm_count" && Object.keys(this.state.countDrafts).length) {
            this.state.actionError = _t("Lưu các dòng đang chỉnh sửa trước khi xác nhận hoàn tất kiểm đếm.");
            return;
        }
        if (command.key === "shelf_need") {
            return this.chooseTab("shelf");
        }
        if (command.key === "open_pending_quality") {
            if (this.state.tab !== "quality") {
                await this.chooseTab("quality");
            }
            if (this.state.tab === "quality") {
                return this.openPending();
            }
            return;
        }
        if (await this.confirmLeave()) {
            if (command.operation) {
                this.openOperation(command);
            } else {
                this.showTask(command);
            }
        }
    }

    fieldChanged(field) {
        if (this.state.task.key === "save_count" && field.name === "counted_qty") {
            this.state.task.values.is_counted = false;
        }
        this.markDirty(true);
    }

    toggleQualityCalculation(event) {
        this.state.task.calculateQuality = event.currentTarget.checked;
        this.markDirty(true);
    }

    get calculatedQuality() {
        const { quality, values } = this.state.task;
        const failed = values.failed_qty;
        const pending = values.verification_qty;
        if (failed === "" || pending === "") {
            return null;
        }
        const balance = roundPrecision(quality.counted - Number(failed) - Number(pending), quality.rounding);
        return Number.isFinite(balance) && balance >= 0 && Number(failed) >= 0 && Number(pending) >= 0 ? balance : null;
    }

    async openPending(after = 0) {
        if (!after && !(await this.confirmLeave())) {
            return;
        }
        const { id } = this.state.detail;
        const tab = this.state.tab;
        this.state.actionError = null;
        try {
            const row = await this.call("gs25_workspace_pending_line", id, tab, after);
            if (this.state.detail?.id !== id || this.state.tab !== tab) {
                return;
            }
            if (row?.editor) {
                this.openOperation(row.editor);
            } else {
                this.state.actionError = _t("Đã tới cuối danh sách dòng chưa xử lý của phiên này.");
            }
        } catch (error) {
            this.state.actionError = error.data?.message || _t("Không tìm được dòng tiếp theo.");
        }
    }

    async openQualityEvidence(event) {
        if (event.currentTarget.form.reportValidity()) {
            await this.executeProposal("evidence");
        }
    }

    async saveAndContinue(event) {
        if (event.currentTarget.form.reportValidity()) {
            await this.executeProposal("next");
        }
    }

    async runLineAction(command) {
        this.state.task.key = command.key;
        await this.executeProposal();
    }

    async executeProposal(mode) {
        const task = this.state.task;
        if (!task || this.state.busy || this.state.uncertain) {
            return;
        }
        const operationValues = task.operation ? Object.fromEntries((task.fields || []).map((field) => {
            const value = task.values[field.name];
            return [field.name, field.type === "number" ? Number(value) : value];
        })) : null;
        if (task.calculateQuality) {
            const quantity = this.calculatedQuality;
            if (quantity === null) {
                this.state.actionError = _t("Kiểm tra lại lượng không đạt và chờ xác minh so với thực đếm.");
                return;
            }
            operationValues.accepted_qty = quantity;
        }
        if (task.row_id) {
            Object.assign(operationValues, { id: task.row_id, revision: task.revision });
        }
        const values = task.key === "remove" ? this.selectedRows.map(([id]) => Number(id))
            : task.key === "adjust" ? {
                id: task.row.id, quantity: Number(task.quantity), reason: task.reason,
            } : null;
        const { kind, id } = this.state.detail;
        this.state.busy = true;
        this.state.actionError = null;
        try {
            if (await this.props.record.isDirty()) {
                this.state.actionError = _t("Lưu hoặc bỏ thay đổi trên phiếu trước khi thực hiện thao tác này.");
                return;
            }
            const result = task.operation
                ? await this.runWorkspaceOperation(kind, id, mode === "evidence" ? "quality_evidence" : task.key, operationValues)
                : await this.call("gs25_workspace_proposal_action", id, task.key, values);
            if (task.key === "save_count") {
                this.discardCountDraft({ id: task.row_id });
            }
            this.markDirty(false);
            if (result.wizard) {
                this.state.busy = false;
                await this.action.doAction(result.wizard, {
                    onClose: () => this.refreshDocument(kind, id).catch(() => {
                        this.state.actionError = _t("Hãy tải lại để kiểm tra trạng thái phiếu.");
                    }),
                });
                return;
            }
            if (task.key === "remove" || task.key === "refresh") {
                this.state.selected = {};
            }
            this.dismissTask();
            if (result.deleted) {
                this.state.busy = false;
                return await this.action.doAction("gs25_replenishment.action_gs25_replenishment_proposals", { clearBreadcrumbs: true });
            }
            await this.refreshDocument(kind, id);
            if (mode === "next") {
                await this.openPending(task.row_id);
            }
        } catch (error) {
            if (task.operation && !error.data) {
                this.state.uncertain = true;
            }
            this.state.actionError = error.data?.message || _t("Chưa rõ kết quả thao tác. Đối chiếu trạng thái máy chủ trước khi thực hiện lại.");
        } finally {
            this.state.busy = false;
        }
    }

    async runWorkspaceOperation(kind, id, key, values) {
        let timer;
        const response = this.call("gs25_workspace_operate", kind, id, key, values);
        const deadline = new Promise((_resolve, reject) => {
            timer = browser.setTimeout(() => reject(new Error("GS25 operation reply timeout")), 15000);
        });
        try {
            return await Promise.race([response, deadline]);
        } finally {
            browser.clearTimeout(timer);
        }
    }

    async reconcileDocument() {
        if (this.state.busy || !this.state.uncertain) {
            return;
        }
        const { kind, id } = this.state.detail;
        this.state.busy = true;
        try {
            await this.refreshDocument(kind, id);
        } catch {
            this.state.actionError = _t("Chưa đọc được trạng thái máy chủ. Thử đối chiếu lại.");
        } finally {
            this.state.busy = false;
        }
    }

    async refreshDocument(kind, id) {
        const ticket = this.request;
        const detail = await this.call("gs25_workspace_detail", kind, id);
        if (ticket === this.request && this.state.detail?.id === id) {
            this.dismissTask();
            this.state.detail = detail;
            await this.props.record.load();
            if (this.showTable) {
                await this.loadTable(this.state.data?.page || 0);
            }
        }
    }

    get sourceLinks() {
        return this.state.detail?.links.filter((link) => ["proposal", "source_dispatch"].includes(link.kind)) ?? [];
    }

    get visibleLinks() {
        const links = this.state.detail?.links ?? [];
        const kinds = {
            cases: ["case"], storage: ["transfer"], shipments: ["receipt", "source_dispatch"],
        }[this.state.tab];
        return kinds ? links.filter((link) => kinds.includes(link.kind)) : links;
    }

    get emptyDetailText() {
        const messages = {
            cases: _t("Mở hồ sơ liên kết ở bên dưới. Chỉnh sửa hồ sơ tiếp tục trên màn hình nghiệp vụ hiện hành."),
            storage: _t("Chỉ hiển thị chứng từ kho thực tế bạn được phép đọc. Ghi nhận nhập và lưu kho tiếp tục trên màn hình hiện hành."),
            shipments: _t("Liên kết chứng từ hiện có được hiển thị bên dưới. Đối chiếu đầy đủ theo chuyến trên phiếu đề xuất."),
        };
        return messages[this.state.tab];
    }

    async loadDetail(tab = this.state.tab) {
        const ticket = ++this.request;
        const { kind, record } = this.props;
        this.state.loading = true;
        this.state.error = null;
        try {
            const detail = await this.call("gs25_workspace_detail", kind, record.resId);
            if (ticket !== this.request) {
                return;
            }
            this.state.detail = detail;
            const closed = kind === "proposal" && ["rejected", "cancelled"].includes(this.proposalStage);
            const initialTab = detail.replenishment?.ordered || closed ? "overview" : tab;
            this.state.tab = detail.tabs.some((item) => item.key === initialTab) ? initialTab : "overview";
            if (this.showTable) {
                return this.loadTable();
            }
            this.state.loading = false;
        } catch (error) {
            this.fail(error, ticket);
        }
    }

    async openDiscrepancies() {
        await this.chooseTab("count", "discrepancy");
    }

    async chooseTab(key, filter = "all") {
        if (!(await this.confirmLeave())) {
            return;
        }
        this.dismissTask();
        ++this.request;
        this.state.tab = key;
        this.state.query = "";
        this.state.filter = filter;
        this.state.data = null;
        this.state.loading = false;
        this.state.error = null;
        if (this.showTable) {
            return this.loadTable();
        }
    }

    async loadTable(page = 0) {
        const ticket = ++this.request;
        this.state.loading = true;
        this.state.error = null;
        this.state.data = null;
        const { detail, query, tab, filter } = this.state;
        try {
            const table = await this.call("gs25_workspace_table", detail.kind, detail.id, tab, page, query, filter);
            if (ticket === this.request) {
                this.state.data = table;
                this.state.loading = false;
            }
        } catch (error) {
            this.fail(error, ticket);
        }
    }

    async changePage(page) {
        await this.loadTable(page);
        browser.requestAnimationFrame(() => this.table.el?.querySelector(".gs25_ws_table_scroll")?.focus());
    }

    changeFilter(value) {
        this.state.filter = value;
        return this.loadTable();
    }

    fail(error, ticket) {
        if (ticket !== this.request) {
            return;
        }
        const denied = error?.data?.name === "odoo.exceptions.AccessError"
            || error?.data?.name === "odoo.exceptions.MissingError";
        this.state.loading = false;
        this.state.error = denied
            ? { denied, title: _t("Không đủ quyền"), message: _t("Chứng từ hoặc danh sách không thuộc phạm vi được phép.") }
            : { denied, title: _t("Không tải được dữ liệu"), message: _t("Thử tải lại dữ liệu của phiếu.") };
    }

    openDrawer(event) {
        const trigger = event.currentTarget;
        this.dialog.add(WorkspaceDrawer, {
            detail: this.state.detail,
        }, {
            onClose: () => browser.requestAnimationFrame(() => {
                if (trigger.isConnected) {
                    trigger.focus();
                }
            }),
        });
    }

    async openCasePlan(plan) {
        if (!(await this.confirmLeave())) {
            return;
        }
        const ticket = this.request;
        try {
            const action = await this.call("gs25_workspace_case_plan_action", this.state.detail.id, plan.id);
            if (ticket === this.request) {
                return this.action.doAction(action);
            }
        } catch (error) {
            this.fail(error, ticket);
        }
    }

    async openNative(link) {
        if (!(await this.confirmLeave())) {
            return;
        }
        const ticket = this.request;
        try {
            const action = await this.call("gs25_workspace_open", link.kind, link.id);
            if (ticket === this.request) {
                return this.action.doAction(action);
            }
        } catch (error) {
            this.fail(error, ticket);
        }
    }
}

registry.category("view_widgets").add("gs25_document", {
    component: GS25Document,
    extractProps: ({ options }) => ({ kind: options.kind }),
});
