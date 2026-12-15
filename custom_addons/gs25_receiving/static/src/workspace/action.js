/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Workspace } from "@gs25_replenishment/workspace/workspace";

registry.category("actions").add("gs25_receiving.workspace", Workspace);
