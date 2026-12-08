# -*- coding: utf-8 -*-
from odoo import models, fields, api


class StockMoveWMDS(models.Model):
    _inherit = "stock.move"

    dispatched = fields.Boolean(string="Entregado a paquetería", default=False)
    wmds_state = fields.Selection([
        ('in_stock', 'En Almacén'),
        ('on_bin', 'En BIN'),
        ('on_dock', 'En DOCK'),
        ('partially_dispatched', 'Despacho Parcial'),
        ('dispatched', 'Despachado')
    ], string="Estado Logístico WMDS", compute="_compute_wmds_state", store=True)

    @api.depends('dispatched')
    def _compute_wmds_state(self):
        for move in self:
            move.wmds_state = move._wmds_compute_logistics_state()


class SaleOrderEIWMDS(models.Model):
    _inherit = "sale.order.ei"

    dispatched = fields.Boolean(string="Entregado a paquetería", default=False)

    @api.model_create_multi
    def create(self, vals_list):
        bypass_list = []
        for vals in vals_list:
            if 'sequence_number' in vals and vals.get('so_id'):
                bypass_list.append({
                    'so_id': vals['so_id'],
                    'sequence_number': vals['sequence_number']
                })
                vals['so_id'] = False
            else:
                bypass_list.append(None)

        records = super(SaleOrderEIWMDS, self).create(vals_list)

        for record, bypass in zip(records, bypass_list):
            if bypass:
                record.write({
                    'so_id': bypass['so_id'],
                    'sequence_number': bypass['sequence_number']
                })
        return records


class LogLine(models.Model):
    _name = "log.line"
    _description = "Log Line"

    operator_id = fields.Many2one("res.users", string="Operador")
    qty = fields.Float(string="Cantidad Contada")
    counted_at = fields.Datetime(string="Fecha de Conteo", default=fields.Datetime.now)
    message = fields.Char(string='Mensaje')
