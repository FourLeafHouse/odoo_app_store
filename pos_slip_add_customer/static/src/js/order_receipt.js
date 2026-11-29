import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { patch } from "@web/core/utils/patch";

patch(PosOrder.prototype, {
    export_for_printing(...args) {
        return {
            ...super.export_for_printing(...args),
            customer_name: this.get_partner_name(),
        };
    },
});
