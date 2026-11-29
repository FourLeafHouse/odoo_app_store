from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.addons.stock_account.tests.common import TestStockValuationCommon


@tagged('post_install', '-at_install')
class TestCostChange(TestStockValuationCommon):
    _test_user_groups = (
        'stock.group_stock_manager',
        'product.group_product_manager',
        'account.group_account_manager',
        'account.group_account_readonly',
    )

    def _valuation_lines(self, product):
        return self.env['account.move.line'].search([
            ('product_id', '=', product.id),
            ('account_id', '=', self.account_stock_valuation.id),
            ('parent_state', '=', 'posted'),
        ], order='id')

    def test_batch_zero_and_closing(self):
        standard, average = self.product_standard, self.product_avco_auto
        self._make_in_move(standard, 5)
        self._make_in_move(average, 3, unit_cost=20)
        products = standard | average
        products.write({'standard_price': 0})
        products.write({'standard_price': 12})
        products.write({'standard_price': 12})
        self.assertEqual(self._valuation_lines(standard).mapped('balance'), [-50, 60])
        self.assertEqual(self._valuation_lines(average).mapped('balance'), [-60, 36])
        # Only the receipts (50 + 60) still need to be recognized at closing.
        closing = self._close(at_date=fields.Date.today())
        self.assertEqual(closing.state, 'posted')
        self.assertEqual(sum(closing.line_ids.filtered(
            lambda line: line.account_id == self.account_stock_valuation
        ).mapped('balance')), 110)
        self.assertEqual(self.company.get_inventory_accounting_value()[self.account_stock_valuation], 96)
        self.assertEqual(self.company.get_inventory_value()[self.account_stock_valuation], 96)
        with self.assertRaisesRegex(UserError, 'Everything is correctly closed'):
            self._close(at_date=fields.Date.today())

    def test_company_quantity_and_journal(self):
        product = self.product_standard
        other = self.other_company
        self._make_in_move(product, 2)
        self._make_in_move(product, 5, owner_id=self.owner.id)
        self._make_in_move(product, 11, company=other)
        journal = self.env['account.journal'].create({
            'name': 'Cost Changes', 'code': 'COST', 'type': 'general',
            'company_id': self.company.id,
        })
        self.category_standard.property_stock_journal = journal
        product.with_context(allowed_company_ids=[self.company.id, other.id],
                             location=self.customer_location.id, owner_id=self.owner.id
                             ).product_tmpl_id.standard_price = 14
        line = self._valuation_lines(product)
        self.assertEqual(line.balance, 8)
        self.assertEqual(line.journal_id, journal)
        self.assertEqual(line.company_id, self.company)
        other_product = product.with_company(other)
        old = other_product.standard_price
        other_product.standard_price = old + 2
        other_lines = other_product.env['account.move.line'].search([
            ('product_id', '=', product.id), ('account_id', '=', other.account_stock_valuation_id.id),
            ('parent_state', '=', 'posted'), ('company_id', '=', other.id),
        ])
        self.assertEqual(other_lines.balance, 22)
        self.assertEqual(other_lines.journal_id, other.account_stock_journal_id)

    def test_fifo_empty_stock_and_disabled_company(self):
        self._make_in_move(self.product_fifo, 3)
        self.product_fifo.standard_price = 15
        self.assertFalse(self._valuation_lines(self.product_fifo))
        self.product_standard.standard_price = 15
        self.assertFalse(self._valuation_lines(self.product_standard))
        self.company.sudo().post_cost_change_entries = False
        self._make_in_move(self.product_standard, 2)
        self.product_standard.standard_price = 20
        self.assertFalse(self._valuation_lines(self.product_standard))
        self.assertEqual(self.product_standard.total_value, 40)

    def test_perpetual_closing_after_cost_decrease(self):
        self.company.sudo().inventory_valuation = 'real_time'
        product = self.product_standard_auto
        self._make_in_move(product, 4)
        self._create_bill(product, 4, 10)
        product.product_tmpl_id.standard_price = 7
        self.assertEqual(self._valuation_lines(product)[-1].balance, -12)
        account = self.account_stock_valuation
        self.assertEqual(self.company.get_inventory_value()[account], 28)
        self.assertEqual(self.company.get_inventory_accounting_value()[account], 28)
        self.assertFalse(any(line['account_id'] == account.id
                             for line in self.company._action_close_stock_valuation()))

    def test_configuration_error_rolls_back_cost(self):
        product = self.product_standard
        self._make_in_move(product, 3)
        self.account_stock_valuation.account_stock_variation_id = False
        with self.assertRaisesRegex(UserError, 'Variation accounts'):
            with self.env.cr.savepoint():
                product.standard_price = 15
        self.assertEqual(product.standard_price, 10)
        self.assertFalse(self._valuation_lines(product))

    def test_lot_cost_difference(self):
        product = self.product_standard
        product.product_tmpl_id.write({'tracking': 'lot', 'lot_valuated': True})
        lot = self.env['stock.lot'].create({
            'name': 'Lot A', 'product_id': product.id, 'company_id': self.company.id,
            'standard_price': 8,
        })
        self._make_in_move(product, 5, lot_ids=lot)
        lot.standard_price = 8
        self.assertEqual(product.total_value, 40)
        product.product_tmpl_id.standard_price = 12
        self.assertEqual(product.total_value, 60)
        self.assertEqual(self._valuation_lines(product).balance, 20)

    def test_cost_editor_without_posting_rights(self):
        product = self.product_standard
        self._make_in_move(product, 2)
        editor = self.inventory_user
        editor.sudo().group_ids = [Command.link(self.env.ref('product.group_product_manager').id)]
        with self.assertRaises(AccessError):
            with self.env.cr.savepoint():
                product.with_user(editor).product_tmpl_id.standard_price = 15
        self.assertEqual(product.standard_price, 10)
        self.assertFalse(self._valuation_lines(product))
