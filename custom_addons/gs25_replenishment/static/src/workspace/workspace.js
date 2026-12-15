/** @odoo-module **/

import { Component, onMounted, onWillStart, useExternalListener, useRef, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { router, routerBus } from "@web/core/browser/router";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { useBus, useService } from "@web/core/utils/hooks";
import { useSetupAction } from "@web/search/action_hook";

const TABLE_TABS = new Set(["products", "moves", "count", "quality"]);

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
    static props = { data: Object, onPage: Function, onSelect: { type: Function, optional: true } };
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
        this.state = useState({
            loading: true, error: null, context: null, queue: null, detail: null, tab: "overview",
            data: null, queueRows: [], collapsed: false, query: "", filter: "all", dirty: false,
        });
        this.request = 0;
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
                    this.markDirty(false);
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
