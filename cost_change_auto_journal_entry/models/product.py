from odoo import Command, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import clean_context


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _change_standard_price(self, old_price, valuation_date=None):
        company = self.env.company
        if not company.post_cost_change_entries:
            return super()._change_standard_price(old_price, valuation_date=valuation_date)

        # Product costs are company-dependent. Ignore stock filters inherited
        # from the screen where the user edited the cost.
        products = self.with_context(
            allowed_company_ids=[company.id], warehouse_id=False, location=False,
            owner_id=None, lot_id=None, package_id=None, from_date=False, to_date=False,
        ).filtered(
            lambda product: product in old_price
            and product.is_storable
            and product.cost_method in ('standard', 'average')
            and product.standard_price != old_price[product]
        )
        # Core updates lot prices below. Lot-valued inventory may contain lots
        # at different costs, so use its change in value directly.
        lot_products = products.filtered('lot_valuated')
        previous_values = {p: p.total_value for p in lot_products}
        result = super()._change_standard_price(old_price, valuation_date=valuation_date)

        regular_products = products - lot_products
        quantities = {}
        if regular_products:
            quantities = regular_products._with_valuation_context()._compute_quantities_dict(
                lot_id=None, owner_id=None, package_id=None,
            )
        if lot_products:
            lot_products.invalidate_recordset(['total_value'])
        for product in products:
            if product in previous_values:
                difference = product.total_value - previous_values[product]
            else:
                quantity = quantities[product.id]['qty_available']
                difference = (product.standard_price - old_price[product]) * quantity
            amount = company.currency_id.round(difference)
            if amount:
                product._post_cost_change_entry(old_price[product], amount)
        return result

    def _post_cost_change_entry(self, old_price, amount):
        self.ensure_one()
        company = self.env.company
        accounts = self.product_tmpl_id.get_product_accounts()
        journal = accounts['stock_journal']
        valuation = accounts['stock_valuation']
        variation = accounts['stock_variation']
        if not (journal and valuation and variation) or valuation == variation:
            raise UserError(self.env._(
                "Configure a stock journal and distinct Stock Valuation and Variation accounts "
                "for %(product)s in %(company)s before changing its cost.",
                product=self.display_name, company=company.display_name,
            ))
        label = self.env._(
            "%(user)s changed cost from %(old)s to %(new)s - %(product)s",
            user=self.env.user.name, old=old_price, new=self.standard_price, product=self.display_name,
        )
        lines = company._prepare_inventory_aml_vals(valuation, variation, amount, label, self.id)
        self.env['account.move'].with_context(clean_context(self.env.context)).create({
            'move_type': 'entry',
            'company_id': company.id,
            'journal_id': journal.id,
            'date': fields.Date.context_today(self),
            'ref': self.env._("Valuation: %(product)s", product=self.display_name),
            'line_ids': [Command.create(line) for line in lines],
        })._post(soft=False)
