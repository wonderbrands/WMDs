# -*- coding: utf-8 -*-
from unittest.mock import MagicMock

from odoo.tests import tagged
from odoo.tests.common import TransactionCase
import odoo.addons.wmds.controllers.barcode_controller as bc


@tagged('post_install', '-at_install')
class TestDestLocationScanLock(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        warehouse = cls.env['stock.warehouse'].search([], limit=1)

        cls.product = cls.env['product.product'].create({
            'name': 'Colchon Test WH/STOR/25023',
            'default_code': 'KHCESPIB_TEST',
            'type': 'consu',
            'is_storable': True,
        })

        cls.loc_src = cls.env['stock.location'].create({
            'name': 'Recepcion Test 25023',
            'location_id': warehouse.lot_stock_id.id,
            'usage': 'internal',
        })
        cls.loc_p12 = cls.env['stock.location'].create({
            'name': 'S-P12-F2-N2',
            'barcode': 'TEST-S-P12-F2-N2',
            'location_id': warehouse.lot_stock_id.id,
            'usage': 'internal',
        })
        cls.loc_p11 = cls.env['stock.location'].create({
            'name': 'S-P11-F1-N3',
            'barcode': 'TEST-S-P11-F1-N3',
            'location_id': warehouse.lot_stock_id.id,
            'usage': 'internal',
        })

        cls.picking_type_rackeo = cls.env['stock.picking.type'].create({
            'name': 'Rackeo',
            'code': 'internal',
            'sequence_code': 'RACK_TEST_25023',
            'warehouse_id': warehouse.id,
        })

        cls.po_origin = 'PO00385_TEST'
        if 'purchase.order' in cls.env:
            partner = cls.env['res.partner'].create({'name': 'Proveedor Test COMEX'})
            po_vals = {
                'partner_id': partner.id,
                'name': cls.po_origin,
            }
            if 'check_commertial' in cls.env['purchase.order']._fields:
                po_vals['check_commertial'] = False
            cls.po = cls.env['purchase.order'].create(po_vals)

    def _create_rackeo_picking(self, qty=30.0):
        self.env['stock.quant']._update_available_quantity(self.product, self.loc_src, qty)
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.picking_type_rackeo.id,
            'location_id': self.loc_src.id,
            'location_dest_id': self.loc_p12.id,
            'origin': self.po_origin,
        })
        move = self.env['stock.move'].create({
            'name': 'Rackeo Test 25023',
            'product_id': self.product.id,
            'product_uom_qty': qty,
            'product_uom': self.product.uom_id.id,
            'picking_id': picking.id,
            'location_id': self.loc_src.id,
            'location_dest_id': self.loc_p12.id,
        })
        picking.action_confirm()
        picking.action_assign()
        return picking, move, move.move_line_ids[0]

    def _call_process_dest_location_scan(self, line_id, barcode):
        controller = bc.BarcodeController()
        original_request = bc.request
        mock_request = MagicMock()
        mock_request.env = self.env
        bc.request = mock_request
        try:
            return controller.process_dest_location_scan(
                line_id=line_id,
                barcode=barcode,
                operator_email=self.env.user.login,
                check_empty=False,
            )
        finally:
            bc.request = original_request

    def test_process_dest_location_scan_allowed_before_validate(self):
        """Antes de validar (assigned), cambiar ubicación destino por escaneo debe funcionar."""
        picking, move, line = self._create_rackeo_picking(qty=30.0)
        self.assertEqual(picking.state, 'assigned')
        self.assertEqual(line.state, 'assigned')

        res = self._call_process_dest_location_scan(line.id, self.loc_p11.barcode)
        self.assertEqual(res.get('status'), 'ok')
        self.assertEqual(line.location_dest_id.id, self.loc_p11.id)
        self.assertEqual(move.location_dest_id.id, self.loc_p11.id)

    def test_process_dest_location_scan_rejected_after_validate_wh_stor_25023(self):
        """Caso WH/STOR/25023 / PO00385: tras validar rackeo, rechazar cambio de destino."""
        picking, move, line = self._create_rackeo_picking(qty=30.0)
        line.quantity = 30.0
        picking.button_validate()

        self.assertEqual(picking.state, 'done')
        self.assertEqual(line.state, 'done')

        res = self._call_process_dest_location_scan(line.id, self.loc_p11.barcode)
        self.assertEqual(res.get('status'), 'error')
        self.assertIn('ya fue validada', res.get('message', ''))

        self.assertEqual(line.location_dest_id.id, self.loc_p12.id)
        self.assertEqual(move.location_dest_id.id, self.loc_p12.id)

        qty_p12 = sum(self.env['stock.quant'].search([
            ('location_id', '=', self.loc_p12.id),
            ('product_id', '=', self.product.id),
        ]).mapped('quantity'))
        qty_p11 = sum(self.env['stock.quant'].search([
            ('location_id', '=', self.loc_p11.id),
            ('product_id', '=', self.product.id),
        ]).mapped('quantity'))
        self.assertEqual(qty_p12, 30.0)
        self.assertEqual(qty_p11, 0.0)

    def test_process_dest_location_scan_rejected_when_cancelled(self):
        """Si la operación está cancelada, rechazar cambio de destino."""
        picking, move, _line = self._create_rackeo_picking(qty=30.0)
        picking.action_cancel()

        self.assertEqual(picking.state, 'cancel')
        cancelled_line = self.env['stock.move.line'].create({
            'picking_id': picking.id,
            'move_id': move.id,
            'product_id': self.product.id,
            'product_uom_id': self.product.uom_id.id,
            'location_id': self.loc_src.id,
            'location_dest_id': self.loc_p12.id,
            'state': 'cancel',
        })

        res = self._call_process_dest_location_scan(cancelled_line.id, self.loc_p11.barcode)
        self.assertEqual(res.get('status'), 'error')
        self.assertIn('ya fue cancelada', res.get('message', ''))
        self.assertEqual(cancelled_line.location_dest_id.id, self.loc_p12.id)
