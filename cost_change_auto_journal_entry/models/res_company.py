from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    post_cost_change_entries = fields.Boolean(string='Post Cost Change Entries', default=True)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    post_cost_change_entries = fields.Boolean(related='company_id.post_cost_change_entries', readonly=False)
