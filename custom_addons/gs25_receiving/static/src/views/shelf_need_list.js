/** @odoo-module **/

import { registry } from "@web/core/registry";
import { ListController } from "@web/views/list/list_controller";
import { listView } from "@web/views/list/list_view";

class ShelfNeedListController extends ListController {
    getStaticActionMenuItems() {
        const items = super.getStaticActionMenuItems();
        delete items.archive;
        delete items.unarchive;
        return items;
    }
}

registry.category("views").add("gs25_shelf_need_list", {
    ...listView,
    Controller: ShelfNeedListController,
});
