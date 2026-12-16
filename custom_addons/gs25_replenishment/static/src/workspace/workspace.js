/** @odoo-module **/

import { Component, onMounted, onWillStart, useEffect, useExternalListener, useRef, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { router, routerBus } from "@web/core/browser/router";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { useBus, useService } from "@web/core/utils/hooks";
import { useSetupAction } from "@web/search/action_hook";

const TABLE_TABS = new Set(["products", "shipments", "dispatch_plan", "moves", "count", "quality", "case_lines", "shelf"]);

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
        actionLabel: { type: String, optional: true }, editorsOnly: { type: Boolean, optional: true } };
}

class WorkspaceDrawer extends Component {
    static template = "gs25_replenishment.WorkspaceDrawer";
    static components = { Dialog };
    static props = { close: Function, detail: Object, onOpen: Function };
}

export class Workspace extends Component {
    static template = "gs25_replenishment.Workspace";
    static components = { WorkspaceTable };
    static props = ["*"];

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
            loading: true, error: null, context: null, queue: null, detail: null, tab: "overview",
            task: null, actionError: null, busy: false, uncertain: false, selected: {}, data: null, queueRows: [], collapsed: false, query: "", filter: "all", dirty: false,
        });
        this.request = 0;
        useEffect((task, heading) => {
            if (task && heading) {
                heading.focus();
            }
        }, () => [this.state.task, this.taskHeading.el]);
        useSetupAction({ beforeLeave: () => this.confirmLeave() });
        useBus(routerBus, "ROUTE_CHANGE", () => {
            if ([String(this.props.action.id), "gs25-workspace"].includes(String(router.current.action))) {
                this.restoreLocation();
            }
        });
        useExternalListener(browser, "beforeunload", (event) => {
            if (this.state.dirty) {
                event.preventDefault();
                event.returnValue = "";
            }
        });
        onWillStart(() => this.loadContext());
        onMounted(() => this.preserveLocation());
    }

    // Editors can call this when B4 supplies local draft fields.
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
            ["matched", _t("Khớp")], ["discrepancy", _t("Sai lệch")],
        ];
    }

    get showTable() {
        return !this.state.detail || TABLE_TABS.has(this.state.tab);
    }

    get dx() {
        return this.state.detail?.kind === "proposal" ? this.state.detail.replenishment : null;
    }

    get commands() {
        return this.dx?.commands || this.state.detail?.operations || [];
    }

    get selectedRows() {
        return Object.entries(this.state.selected);
    }

    get tableAction() {
        if (!this.state.detail) {
            return this.selectRecord.bind(this);
        }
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

    taskKeydown(event) {
        if (event.key === "Escape") {
            event.stopPropagation();
            return this.closeTask();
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

    async openDxRow(row) {
        if (!(await this.confirmLeave())) {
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
        if (command.key === "shelf_need") {
            return this.chooseTab("shelf");
        }
        if (await this.confirmLeave()) {
            if (command.operation) {
                this.openOperation(command);
            } else {
                this.showTask(command);
            }
        }
    }

    async generateProposal() {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.state.actionError = null;
        try {
            const result = await this.call("gs25_workspace_generate_proposal");
            if (result.id) {
                await this.loadDetail("proposal", result.id, "products", true);
            } else if (result.notification) {
                await this.action.doAction(result.notification);
            }
        } catch (error) {
            this.state.actionError = error.data?.message || _t("Không thể lập đề xuất. Hãy kiểm tra danh sách trước khi thử lại.");
        } finally {
            this.state.busy = false;
        }
    }

    fieldChanged(field) {
        if (this.state.task.key === "save_count" && field.name === "counted_qty") {
            this.state.task.values.is_counted = false;
        }
        this.markDirty(true);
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
            const result = task.operation
                ? await this.runWorkspaceOperation(kind, id, mode === "evidence" ? "quality_evidence" : task.key, operationValues)
                : await this.call("gs25_workspace_proposal_action", id, task.key, values);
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
                return await this.chooseQueue();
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
            timer = browser.setTimeout(() => reject(new Error("Workspace RPC reply timeout")), 15000);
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
            if (this.showTable) {
                await this.loadTable(this.state.data?.page || 0);
            }
        }
    }

    get currentQueue() {
        return this.state.context?.queues.find((queue) => queue.key === this.state.queue);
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

    locationState() {
        return {
            gs25queue: this.state.queue ?? undefined,
            gs25kind: this.state.detail?.kind,
            gs25record: this.state.detail?.id,
            gs25tab: this.state.detail ? this.state.tab : undefined,
        };
    }

    writeLocation() {
        router.pushState(this.locationState(), { sync: true });
        this.preserveLocation();
    }

    preserveLocation() {
        if (this.state.context && !this.state.error) {
            this.props.updateActionState?.(this.locationState());
        }
    }

    async loadContext() {
        const ticket = ++this.request;
        this.state.loading = true;
        this.state.error = null;
        try {
            const context = await this.call("gs25_workspace_context");
            if (ticket !== this.request) {
                return;
            }
            this.state.context = context;
            return this.restoreLocation();
        } catch (error) {
            this.fail(error, ticket);
        }
    }

    async restoreLocation() {
        if (!this.state.context || !(await this.confirmLeave())) {
            return;
        }
        this.dismissTask();
        this.state.selected = {};
        const { gs25queue, gs25kind, gs25record, gs25tab } = router.current;
        const queues = this.state.context.queues;
        this.state.queue = queues.some((queue) => queue.key === gs25queue) ? gs25queue : queues[0].key;
        this.state.query = "";
        this.state.filter = "all";
        if (gs25kind && gs25record) {
            return this.loadDetail(gs25kind, gs25record, gs25tab, false);
        }
        this.state.detail = null;
        this.preserveLocation();
        return this.loadTable();
    }

    async chooseQueue(key = this.state.queue) {
        if (!(await this.confirmLeave())) {
            return;
        }
        this.dismissTask();
        this.state.selected = {};
        this.state.queue = key;
        this.state.queueRows = [];
        this.state.detail = null;
        this.state.query = "";
        this.state.filter = "all";
        this.writeLocation();
        return this.loadTable();
    }

    async selectRecord(row) {
        if (!(await this.confirmLeave())) {
            return;
        }
        this.state.query = "";
        this.state.filter = "all";
        this.dismissTask();
        this.state.selected = {};
        return this.loadDetail(row.kind, row.id, "overview", true);
    }

    async loadDetail(kind, id, tab, updateUrl) {
        const ticket = ++this.request;
        this.state.detail = null;
        this.state.data = null;
        this.state.loading = true;
        this.state.error = null;
        try {
            const [detail, list] = await Promise.all([
                this.call("gs25_workspace_detail", kind, id),
                this.state.queueRows.length
                    ? null : this.call("gs25_workspace_list", this.state.queue, 0, "").catch(() => null),
            ]);
            if (ticket !== this.request) {
                return;
            }
            this.state.detail = detail;
            if (list) {
                this.state.queueRows = list.rows.slice(0, 5);
            }
            this.state.tab = detail.tabs.some((item) => item.key === tab) ? tab : "overview";
            if (updateUrl) {
                this.writeLocation();
            } else {
                this.preserveLocation();
            }
            if (this.showTable) {
                return this.loadTable();
            }
            this.state.loading = false;
            browser.requestAnimationFrame(() => this.heading.el?.focus());
        } catch (error) {
            this.fail(error, ticket);
        }
    }

    async chooseTab(key) {
        if (!(await this.confirmLeave())) {
            return;
        }
        this.dismissTask();
        ++this.request;
        this.state.tab = key;
        this.state.query = "";
        this.state.filter = "all";
        this.state.data = null;
        this.state.loading = false;
        this.state.error = null;
        this.writeLocation();
        if (this.showTable) {
            return this.loadTable();
        }
    }

    async loadTable(page = 0) {
        const ticket = ++this.request;
        this.state.loading = true;
        this.state.error = null;
        this.state.data = null;
        const { detail, queue, query, tab, filter } = this.state;
        try {
            const table = detail
                ? await this.call("gs25_workspace_table", detail.kind, detail.id, tab, page, query, filter)
                : await this.call("gs25_workspace_list", queue, page, query);
            if (ticket === this.request) {
                this.state.data = table;
                if (!detail) {
                    this.state.queueRows = table.rows.slice(0, 5);
                }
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
            : { denied, title: _t("Không tải được dữ liệu"), message: _t("Thử tải lại Workspace hoặc dùng màn hình nghiệp vụ hiện hành.") };
    }

    openDrawer(event) {
        const trigger = event.currentTarget;
        this.dialog.add(WorkspaceDrawer, {
            detail: this.state.detail,
            onOpen: () => this.openNative(),
        }, {
            onClose: () => browser.requestAnimationFrame(() => {
                if (trigger.isConnected) {
                    trigger.focus();
                }
            }),
        });
    }

    async openNative(link = this.state.detail) {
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
