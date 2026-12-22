from odoo import models, fields, api
import json
import qrcode
import base64
from io import BytesIO

class BinCartStorage(models.Model):
    _name = "bin.storage"
    _description = "Bin Storage"

    name = fields.Char(string="Nombre de BIN", required=True)
    ei = fields.One2many("sale.order.ei", "bin_id", string="Paquetes en BIN")
    moves = fields.One2many("stock.move", "bin_id", string="Productos de Fulfillment en BIN")
    state = fields.Selection([
        ('available', 'Disponible'),
        ('blocked', 'Bloqueado')
    ], string="Estado", default='available')

    qr_code_structure = fields.Char(
        string='QR Code',
        compute='_compute_qr_code',
        store=False
    )

    qr_image = fields.Image(
        string='QR Code Image',
        compute='_compute_qr_code',
        store=False
    )
    
    # ---------------------------------------------------------
    carrier_id = fields.Many2one("carriers.list", string="Carrier")
    origin_doc = fields.Char(string="Documento Origen (Candado)")

    def action_block_bin(self):
        for record in self:
            record.state = 'blocked'

    def action_unblock_bin(self):
        for record in self:
            record.state = 'available'

    @api.depends('name')
    def _compute_qr_code(self):
        for record in self:
            record.qr_code_structure = json.dumps({
                "name": record.name
            })

            if not record.name:
                record.qr_image = False
                continue

            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(record.qr_code_structure)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")

            buffer = BytesIO()
            img.save(buffer, format='PNG')
            qr_base64 = base64.b64encode(buffer.getvalue())

            record.qr_image = qr_base64

class DockStorage(models.Model):
    _name = "dock.storage"
    _description = "Dock Storage"

    name = fields.Char(string="Nombre de DOCK", required=True)
    ei = fields.One2many("sale.order.ei", "dock_id", string="Paquetes en DOCK")
    moves = fields.One2many("stock.move", "dock_id", string="Productos de Fulfillment en DOCK")
    state = fields.Selection([
        ('available', 'Disponible'),
        ('blocked', 'Bloqueado')
    ], string="Estado", default='available')

    qr_code_structure = fields.Char(
        string='QR Code',
        compute='_compute_qr_code',
        store=False
    )

    qr_image = fields.Image(
        string='QR Code Image',
        compute='_compute_qr_code',
        store=False
    )

    @api.depends('name')
    def _compute_qr_code(self):
        for record in self:
            record.qr_code_structure = json.dumps({
                "name": record.name
            })

            if not record.name:
                record.qr_image = False
                continue

            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(record.qr_code_structure)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")

            buffer = BytesIO()
            img.save(buffer, format='PNG')
            qr_base64 = base64.b64encode(buffer.getvalue())

            record.qr_image = qr_base64    

class BinStockMove(models.Model):
    _inherit = "stock.move"

    on_bin = fields.Boolean(string="En bin", default=False)
    bin_id = fields.Many2one("bin.storage", string="BIN Actual", tracking=True)
    on_dock = fields.Boolean(string="Está en DOCK", default=False, tracking=True)
    dock_id = fields.Many2one("dock.storage", string="DOCK Actual", tracking=True)
    dispatched = fields.Boolean(string="Entregado a paquetería", default=False)
    qty_dispatched = fields.Float(string="Cantidad Despachada", default=0.0, tracking=True)
    qty_remaining = fields.Float(string="Cantidad Pendiente", compute="_compute_qty_remaining", store=True)
    wmds_state = fields.Selection([
        ('in_stock', 'En Almacén'),
        ('on_bin', 'En BIN'),
        ('on_dock', 'En DOCK'),
        ('partially_dispatched', 'Despacho Parcial'),
        ('dispatched', 'Despachado')
    ], string="Estado Logístico WMDS", compute="_compute_wmds_state", store=True)

    @api.depends('on_bin', 'on_dock', 'dispatched', 'qty_dispatched', 'quantity')
    def _compute_wmds_state(self):
        for move in self:
            if move.dispatched:
                move.wmds_state = 'dispatched'
            elif move.qty_dispatched > 0 and move.qty_dispatched < move.quantity:
                move.wmds_state = 'partially_dispatched'
            elif move.on_dock:
                move.wmds_state = 'on_dock'
            elif move.on_bin:
                move.wmds_state = 'on_bin'
            else:
                move.wmds_state = 'in_stock'

    @api.depends('quantity', 'qty_dispatched')
    def _compute_qty_remaining(self):
        for move in self:
            move.qty_remaining = move.quantity - move.qty_dispatched

class SaleOrderEIWMDS(models.Model):
    _inherit = "sale.order.ei"

    on_bin = fields.Boolean(string="En bin", default=False)
    bin_id = fields.Many2one("bin.storage", string="BIN Actual", tracking=True)
    on_dock = fields.Boolean(string="Está en DOCK", default=False, tracking=True)
    dock_id = fields.Many2one("dock.storage", string="DOCK Actual", tracking=True)
    dispatched = fields.Boolean(string="Entregado a paquetería", default=False)

    def _wmds_get_order_flow_type(self):
        self.ensure_one()
        if self.so_id:
            return self.so_id._wmds_get_order_flow_type()
        return 'drop'

    def _wmds_requires_dock_for_dispatch(self):
        self.ensure_one()
        if not self.so_id:
            return True
        return self.so_id._wmds_requires_dock_for_dispatch()

    def _wmds_is_ready_in_dock(self):
        self.ensure_one()
        return bool(self.on_dock and self.dock_id)

    def _wmds_get_current_location_label(self):
        self.ensure_one()
        if self.dispatched:
            return "Ya despachado"
        if self.on_dock and self.dock_id:
            return f"DOCK {self.dock_id.name}"
        if self.on_dock:
            return "DOCK sin asignar (DOCK N/A)"
        if self.on_bin and self.bin_id:
            return f"BIN {self.bin_id.name}"
        if self.on_bin:
            return "BIN sin asignar"
        return "Mesa de empaque / Sin BIN ni DOCK"

    def _wmds_dock_block_message(self):
        self.ensure_one()
        return (
            f"Paquete {self.display_name_custom} no está en DOCK "
            f"(ubicación actual: {self._wmds_get_current_location_label()}). "
            f"Debe pasar por BIN y DOCK antes de despachar."
        )

    @api.model_create_multi
    def create(self, vals_list):
        bypass_list = []
        for vals in vals_list:
            if 'sequence_number' in vals and vals.get('so_id'):
                bypass_list.append({
                    'so_id': vals['so_id'],
                    'sequence_number': vals['sequence_number']
                })
                # Temporarily set so_id to False to bypass parent's auto-numbering logic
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
    bin_log_id = fields.Many2one("bin.log", string="BIN Log")
    dock_log_id = fields.Many2one("dock.log", string="Dock Log")

class BinLog(models.Model):
    _name = "bin.log"
    _description = "Bin Log"

    bin_id = fields.Many2one("bin.storage", string="BIN")
    line_ids = fields.One2many("log.line", "bin_log_id")

class DockLog(models.Model):
    _name = "dock.log"
    _description = "Dock Log"

    bin_id = fields.Many2one("bin.storage", string="BIN")
    dock_id = fields.Many2one("dock.storage", string="DOCK")
    line_ids = fields.One2many("log.line", "dock_log_id")
