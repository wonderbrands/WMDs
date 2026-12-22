# -*- coding: utf-8 -*-
"""Pruebas locales de validación estricta BIN -> DOCK -> Despacho solo para drop.

Ejecución local sin contenedor:
    python3 -m unittest -v tests/test_dispatch_dock_validation.py
"""
import contextlib
import importlib.util
import json
import os
import sys
import types
import unittest
from datetime import datetime
from unittest.mock import patch


WMDS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def _install_odoo_stubs():
    """Instala stubs mínimos de `odoo` cuando se ejecuta fuera del runtime de Odoo."""
    if 'odoo' in sys.modules:
        return

    odoo_mod = types.ModuleType('odoo')
    odoo_mod.SUPERUSER_ID = 1

    class UserError(Exception):
        pass

    exceptions_mod = types.ModuleType('odoo.exceptions')
    exceptions_mod.UserError = UserError

    http_mod = types.ModuleType('odoo.http')
    http_mod.Controller = object
    http_mod.route = lambda *a, **kw: (lambda fn: fn)
    http_mod.request = types.SimpleNamespace(env=None)

    class _Field:
        def __init__(self, *a, **kw):
            self.default = kw.get('default', False)

    fields_mod = types.ModuleType('odoo.fields')
    for name in ('Boolean', 'Char', 'Integer', 'Float', 'Text', 'Selection', 'Many2one', 'One2many', 'Image'):
        setattr(fields_mod, name, _Field)

    class _Datetime(_Field):
        @staticmethod
        def now():
            return datetime(2026, 12, 22, 16, 0, 0)

        @staticmethod
        def to_string(dt):
            return dt.strftime('%Y-%m-%d %H:%M:%S') if hasattr(dt, 'strftime') else str(dt)

    fields_mod.Datetime = _Datetime

    class _Model:
        pass

    models_mod = types.ModuleType('odoo.models')
    models_mod.Model = _Model
    models_mod.TransientModel = _Model
    models_mod.AbstractModel = _Model

    api_mod = types.ModuleType('odoo.api')
    api_mod.model = lambda fn: fn
    api_mod.depends = lambda *a: (lambda fn: fn)
    api_mod.model_create_multi = lambda fn: fn

    service_mod = types.ModuleType('odoo.service')
    service_model_mod = types.ModuleType('odoo.service.model')
    service_model_mod.PG_CONCURRENCY_EXCEPTIONS_TO_RETRY = (RuntimeError,)

    odoo_mod.models = models_mod
    odoo_mod.fields = fields_mod
    odoo_mod.api = api_mod
    odoo_mod.http = http_mod
    odoo_mod.exceptions = exceptions_mod
    odoo_mod.service = service_mod

    sys.modules['odoo'] = odoo_mod
    sys.modules['odoo.models'] = models_mod
    sys.modules['odoo.fields'] = fields_mod
    sys.modules['odoo.api'] = api_mod
    sys.modules['odoo.http'] = http_mod
    sys.modules['odoo.exceptions'] = exceptions_mod
    sys.modules['odoo.service'] = service_mod
    sys.modules['odoo.service.model'] = service_model_mod
    if 'qrcode' not in sys.modules:
        sys.modules['qrcode'] = types.ModuleType('qrcode')


def _load_module(rel_path, mod_name):
    full_path = os.path.join(WMDS_ROOT, rel_path)
    spec = importlib.util.spec_from_file_location(mod_name, full_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_install_odoo_stubs()
sale_flow_mod = _load_module('models/sale_flow_edit.py', 'wmds_test_sale_flow')
dock_n_bin_model_mod = _load_module('models/dock_n_bin.py', 'wmds_test_dock_n_bin_model')
queued_tasks_mod = _load_module('models/wmds_queued_tasks.py', 'wmds_test_queued_tasks')
dock_n_bin_ctrl_mod = _load_module('controllers/dock_n_bin.py', 'wmds_test_dock_n_bin_ctrl')
session_ctrl_mod = _load_module('controllers/dispatch_session_controller.py', 'wmds_test_session_ctrl')
dispatch_ctrl_mod = _load_module('controllers/dispatch.py', 'wmds_test_dispatch_ctrl')


class FakeRecord:
    """Registro ORM ligero con enlace a modelo y colección en FakeEnv."""

    def __init__(self, model, **attrs):
        object.__setattr__(self, '_model', model)
        object.__setattr__(self, '_attrs', dict(attrs))

    def __getattr__(self, name):
        if name == 'env':
            return self._model.env
        if name in self._attrs:
            return self._attrs[name]
        if name in self._model.__dict__:
            attr = self._model.__dict__[name]
            if isinstance(attr, staticmethod):
                return attr.__func__
            if callable(attr):
                return lambda *a, **kw: attr(self, *a, **kw)
            return attr
        if name.startswith('_'):
            raise AttributeError(name)
        return False

    def __setattr__(self, name, value):
        self._attrs[name] = value

    def __bool__(self):
        return bool(self._attrs.get('id'))

    def __eq__(self, other):
        return isinstance(other, FakeRecord) and self._model is other._model and self.id == other.id

    def __hash__(self):
        return hash((id(self._model), self.id))

    @property
    def ids(self):
        return [self.id]

    @property
    def _fields(self):
        return self._model._fields

    def ensure_one(self):
        return self

    def exists(self):
        return self in self._model._records

    def sudo(self):
        return self

    def with_context(self, **kw):
        return self

    def write(self, vals):
        self._attrs.update(vals)
        return True

    def unlink(self):
        if self in self._model._records:
            self._model._records.remove(self)
        return True

    def mapped(self, key):
        val = self._attrs.get(key)
        return [val] if val else []


class FakeRecordset:
    """Recordset ORM en memoria con operaciones de colección y delegación al modelo."""

    def __init__(self, model, records=None):
        self._model = model
        self._records = list(records or [])
        self._fields = model._fields

    def __iter__(self):
        return iter(self._records)

    def __len__(self):
        return len(self._records)

    def __bool__(self):
        return len(self._records) > 0

    def __getitem__(self, idx):
        res = self._records[idx]
        return FakeRecordset(self._model, res) if isinstance(idx, slice) else res

    def __or__(self, other):
        combined = list(self._records)
        for r in other:
            if r not in combined:
                combined.append(r)
        return FakeRecordset(self._model, combined)

    def __sub__(self, other):
        other_set = set(other)
        return FakeRecordset(self._model, [r for r in self._records if r not in other_set])

    @property
    def id(self):
        return self._records[0].id if len(self._records) == 1 else False

    @property
    def ids(self):
        return [r.id for r in self._records]

    def sudo(self):
        return self

    def browse(self, ids=None):
        if not ids:
            return FakeRecordset(self._model, [])
        if isinstance(ids, int):
            found = [r for r in self._model._records if r.id == ids]
            return found[0] if found else FakeRecord(self._model, id=0)
        return FakeRecordset(self._model, [r for r in self._model._records if r.id in ids])

    def search(self, domain, limit=None, order=None):
        matched = [r for r in self._model._records if self._match_domain(r, domain)]
        if order and 'desc' in order:
            matched = list(reversed(matched))
        if limit:
            matched = matched[:limit]
        return FakeRecordset(self._model, matched)

    def search_count(self, domain):
        return len(self.search(domain))

    def read_group(self, domain, fields_list, groupby):
        matched = self.search(domain)
        counts = {}
        for r in matched:
            so = r.so_id
            if so:
                counts[so.id] = counts.get(so.id, 0) + 1
        return [{'so_id': (so_id, ''), 'so_id_count': cnt} for so_id, cnt in counts.items()]

    def create(self, vals_list):
        if isinstance(vals_list, dict):
            vals_list = [vals_list]
            single = True
        else:
            single = False
        created = []
        for vals in vals_list:
            self._model._seq += 1
            merged = dict(self._model._defaults)
            merged.update(vals)
            rec = FakeRecord(self._model, id=self._model._seq, **merged)
            if self._model._name == 'sale.order.ei' and not rec._attrs.get('display_name_custom'):
                so = rec.so_id
                seq = rec.sequence_number or 1
                rec._attrs['display_name_custom'] = f"{so.name}/{seq}" if so else f"EI/{seq}"
            if self._model._name == 'wmds.dispatch.session' and isinstance(rec._attrs.get('carrier_id'), int):
                rec._attrs['carrier_id'] = self._model.env['carriers.list'].browse(rec._attrs['carrier_id'])
            self._model._records.append(rec)
            created.append(rec)
        return created[0] if single else FakeRecordset(self._model, created)

    def write(self, vals):
        for r in self._records:
            r.write(vals)
        return True

    def filtered(self, fn):
        if isinstance(fn, str):
            return FakeRecordset(self._model, [r for r in self._records if getattr(r, fn, False)])
        return FakeRecordset(self._model, [r for r in self._records if fn(r)])

    def mapped(self, key):
        vals = [getattr(r, key) for r in self._records]
        if vals and isinstance(vals[0], FakeRecord):
            uniq = []
            for v in vals:
                if v and v not in uniq:
                    uniq.append(v)
            return FakeRecordset(vals[0]._model, uniq)
        if vals and isinstance(vals[0], FakeRecordset):
            uniq = []
            for rs in vals:
                for v in rs:
                    if v not in uniq:
                        uniq.append(v)
            return FakeRecordset(vals[0]._model, uniq)
        return vals

    def __getattr__(self, name):
        if name in self._model.__dict__:
            attr = self._model.__dict__[name]
            if isinstance(attr, staticmethod):
                return attr.__func__
            if callable(attr):
                return lambda *a, **kw: attr(self, *a, **kw)
            return attr
        if len(self._records) == 1:
            return getattr(self._records[0], name)
        if len(self._records) == 0:
            return False
        raise AttributeError(name)

    def _match_domain(self, rec, domain):
        tokens = list(domain)
        idx = 0

        def eval_node():
            nonlocal idx
            if idx >= len(tokens):
                return True
            tok = tokens[idx]
            if tok == '|':
                idx += 1
                left = eval_node()
                right = eval_node()
                return left or right
            if tok == '&':
                idx += 1
                left = eval_node()
                right = eval_node()
                return left and right
            idx += 1
            field, op, val = tok
            cur = rec
            for part in field.split('.'):
                cur = getattr(cur, part, False) if cur else False
            if isinstance(cur, FakeRecord):
                cur = cur.id
            if op == '=':
                return cur == val
            if op == '!=':
                return cur != val
            if op == 'in':
                return cur in val
            if op == 'not in':
                return cur not in val
            if op == 'ilike':
                return str(val).lower() in str(cur or '').lower()
            if op == '>=':
                return str(cur or '') >= str(val)
            return False

        results = []
        while idx < len(tokens):
            results.append(eval_node())
        return all(results)


class FakeModel(FakeRecordset):
    def __init__(self, env, name, fields_dict=None, defaults=None):
        self.env = env
        self._name = name
        self._fields = fields_dict or {}
        self._defaults = defaults or {}
        self._records = []
        self._seq = 0
        super().__init__(self, self._records)


class FakeCursor:
    def __init__(self):
        self.queries = []
        self.commits = 0

    def execute(self, sql, params=None):
        self.queries.append((sql, params))

    def commit(self):
        self.commits += 1

    def rollback(self):
        pass

    @contextlib.contextmanager
    def savepoint(self):
        yield


class FakeEnv(dict):
    def __init__(self):
        super().__init__()
        self.cr = FakeCursor()
        self.user = None
        self.uid = 1
        self._setup_models()

    def invalidate_all(self):
        pass

    def _setup_models(self):
        so_model = FakeModel(self, 'sale.order', defaults={
            'state': 'sale', 'ei_total': 1, 'data_is_wholesale_sale': False,
            'data_is_fulfillment': False, 'fulfillment': '', 'team_id': False,
            'data_carrier_selection_relational': False, 'order_line': [],
        })
        so_model._wmds_get_order_flow_type = sale_flow_mod.SOWMDS._wmds_get_order_flow_type
        so_model._wmds_requires_dock_for_dispatch = sale_flow_mod.SOWMDS._wmds_requires_dock_for_dispatch
        so_model._wmds_dispatch_allows_cancelled = lambda rec: getattr(rec, '_allow_cancelled', False)

        ei_model = FakeModel(self, 'sale.order.ei', fields_dict={'dispatch_status': True}, defaults={
            'on_bin': False, 'bin_id': False, 'on_dock': False, 'dock_id': False,
            'dispatched': False, 'dispatch_status': 'pending',
        })
        ei_model._wmds_get_order_flow_type = dock_n_bin_model_mod.SaleOrderEIWMDS._wmds_get_order_flow_type
        ei_model._wmds_requires_dock_for_dispatch = dock_n_bin_model_mod.SaleOrderEIWMDS._wmds_requires_dock_for_dispatch
        ei_model._wmds_is_ready_in_dock = dock_n_bin_model_mod.SaleOrderEIWMDS._wmds_is_ready_in_dock
        ei_model._wmds_get_current_location_label = dock_n_bin_model_mod.SaleOrderEIWMDS._wmds_get_current_location_label
        ei_model._wmds_dock_block_message = dock_n_bin_model_mod.SaleOrderEIWMDS._wmds_dock_block_message
        ei_model._wmds_scan_extra_values = lambda rec: {'cancel_hold': True} if getattr(rec.so_id, '_allow_cancelled', False) else {}

        def _prefilter(recset, operator=None):
            for tag in recset:
                if getattr(tag, '_cone_block', False):
                    return recset, "Bloqueo de cono activo"
            return recset, False

        def _handle(recset, operator=None):
            empty = FakeRecordset(ei_model, [])
            handled = FakeRecordset(ei_model, [t for t in recset if t.so_id and getattr(t.so_id, '_allow_cancelled', False)])
            if handled:
                handled.write({'dispatched': True})
            return {'consumed': handled, 'handled': handled, 'errors': [], 'log': ['Cancelada resuelta'] if handled else []}

        ei_model._wmds_dispatch_prefilter = _prefilter
        ei_model._wmds_dispatch_handle = _handle

        tasks_model = FakeModel(self, 'wmds.queued_tasks', defaults={
            'status': 'pending',
            'date_created': datetime(2026, 12, 22, 16, 0, 0),
        })
        tasks_model._normalize_barcode = staticmethod(lambda raw: queued_tasks_mod.WmdsQueuedTasks._normalize_barcode(None, raw))
        tasks_model._trigger_async_process = lambda rec: None
        tasks_model._update_progress = queued_tasks_mod.WmdsQueuedTasks._update_progress
        tasks_model._notify_dispatch_failure = queued_tasks_mod.WmdsQueuedTasks._notify_dispatch_failure
        tasks_model._execute_dispatch_package = queued_tasks_mod.WmdsQueuedTasks._execute_dispatch_package
        tasks_model._process_task = queued_tasks_mod.WmdsQueuedTasks._process_task

        picking_type_model = FakeModel(self, 'stock.picking.type', defaults={'code': 'outgoing', 'name': 'Delivery Orders'})
        picking_model = FakeModel(self, 'stock.picking', defaults={'state': 'assigned', 'move_ids': []})

        def _action_assign(rec):
            return True

        def _button_validate(rec):
            rec.state = 'done'
            return True

        picking_model.action_assign = _action_assign
        picking_model.button_validate = _button_validate

        move_model = FakeModel(self, 'stock.move', defaults={
            'state': 'assigned', 'product_uom_qty': 1, 'quantity': 1,
            'qty_dispatched': 0, 'qty_remaining': 1, 'on_dock': False, 'dock_id': False, 'dispatched': False,
        })

        bus_model = FakeModel(self, 'bus.bus')
        bus_model.sent = []
        bus_model._sendone = staticmethod(lambda partner, channel, payload: bus_model.sent.append((partner, channel, payload)))

        self.update({
            'sale.order': so_model,
            'sale.order.ei': ei_model,
            'wmds.queued_tasks': tasks_model,
            'res.users': FakeModel(self, 'res.users'),
            'res.partner': FakeModel(self, 'res.partner'),
            'crm.team': FakeModel(self, 'crm.team'),
            'carriers.list': FakeModel(self, 'carriers.list'),
            'bin.storage': FakeModel(self, 'bin.storage'),
            'dock.storage': FakeModel(self, 'dock.storage'),
            'wmds.dispatch.session': FakeModel(self, 'wmds.dispatch.session', defaults={'line_ids': []}),
            'wmds.dispatch.session.line': FakeModel(self, 'wmds.dispatch.session.line'),
            'wmds.log': FakeModel(self, 'wmds.log'),
            'stock.picking.type': picking_type_model,
            'stock.picking': picking_model,
            'stock.move': move_model,
            'bus.bus': bus_model,
        })

        partner = self['res.partner'].create({'name': 'Operador Partner'})
        self.user = self['res.users'].create({'login': 'op@wb.co', 'name': 'Operador', 'partner_id': partner})


class TestDispatchDockValidation(unittest.TestCase):

    def setUp(self):
        self.env = FakeEnv()
        self.carrier = self.env['carriers.list'].create({'name': 'DHL'})
        self.bin_rec = self.env['bin.storage'].create({'name': 'BIN-01'})
        self.dock_rec = self.env['dock.storage'].create({'name': 'DOCK-01'})
        self.pt_out = self.env['stock.picking.type'].create({'code': 'outgoing', 'name': 'Delivery Orders'})
        self.dock_ctrl = dock_n_bin_ctrl_mod.DockNBin()
        self.sess_ctrl = session_ctrl_mod.DispatchSessionController()
        self.disp_ctrl = dispatch_ctrl_mod.Dispatch()

    def _make_so(self, name, ei_total=1, **kw):
        so = self.env['sale.order'].create(dict({
            'name': name,
            'ei_total': ei_total,
            'state': 'sale',
            'data_carrier_selection_relational': self.carrier,
        }, **kw))
        move = self.env['stock.move'].create({'product_id': types.SimpleNamespace(display_name='SKU-1'), 'product_uom_qty': 1})
        out_pick = self.env['stock.picking'].create({
            'name': f'OUT/{name}',
            'sale_id': so,
            'picking_type_id': self.pt_out,
            'state': 'assigned',
            'move_ids': FakeRecordset(self.env['stock.move'], [move]),
        })
        return so, out_pick

    def test_01_drop_in_mesa_blocked_everywhere(self):
        so, out_pick = self._make_so('SO10001')
        tag = self.env['sale.order.ei'].create({'so_id': so, 'sequence_number': 1})

        with patch.object(dock_n_bin_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(session_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(dispatch_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)):
            val = self.dock_ctrl.validate_attachment_guide(attachment_id='SO10001/1', purpose='dispatch')
            self.assertTrue(val['requires_dock'])
            self.assertFalse(val['state']['on_dock'])
            self.assertIn('Mesa de empaque', val['location_label'])

            sess_res = self.sess_ctrl.save_dispatch_session_line(
                operator_login='op@wb.co', carrier_id=self.carrier.id,
                ei_name='SO10001/1', so_name='SO10001', total=1, current=1,
            )
            self.assertFalse(sess_res['ok'])
            self.assertTrue(sess_res['dock_blocked'])
            self.assertIn('Mesa de empaque', sess_res['dock_message'])

            disp_res = self.disp_ctrl.dispatch_packet(picks_ids=['SO10001/1'], operator_login='op@wb.co')
            self.assertEqual(disp_res['status'], 'error')
            self.assertEqual(disp_res['code'], 'dock_required')
            self.assertIn('Mesa de empaque', disp_res['message'])
            self.assertFalse(tag.dispatched)
            self.assertEqual(out_pick.state, 'assigned')

    def test_02_drop_in_bin_without_dock_blocked_with_bin_location(self):
        so, out_pick = self._make_so('SO10002')
        tag = self.env['sale.order.ei'].create({
            'so_id': so, 'sequence_number': 1, 'on_bin': True, 'bin_id': self.bin_rec,
        })

        with patch.object(dock_n_bin_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(session_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(dispatch_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)):
            val = self.dock_ctrl.validate_attachment_guide(attachment_id='SO10002/1', purpose='dispatch')
            self.assertEqual(val['location_label'], 'BIN BIN-01')

            sess_res = self.sess_ctrl.save_dispatch_session_line(
                operator_login='op@wb.co', carrier_id=self.carrier.id,
                ei_name='SO10002/1', so_name='SO10002', total=1, current=1,
            )
            self.assertFalse(sess_res['ok'])
            self.assertTrue(sess_res['dock_blocked'])
            self.assertIn('BIN BIN-01', sess_res['dock_message'])

            disp_res = self.disp_ctrl.dispatch_packet(picks_ids=['SO10002/1'], operator_login='op@wb.co')
            self.assertEqual(disp_res['status'], 'error')
            self.assertIn('BIN BIN-01', disp_res['message'])
            self.assertFalse(tag.dispatched)
            self.assertEqual(out_pick.state, 'assigned')

    def test_03_drop_in_dock_dispatches_and_closes_out(self):
        so, out_pick = self._make_so('SO10003')
        tag = self.env['sale.order.ei'].create({
            'so_id': so, 'sequence_number': 1, 'on_dock': True, 'dock_id': self.dock_rec,
        })

        with patch.object(dock_n_bin_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(session_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(dispatch_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)):
            val = self.dock_ctrl.validate_attachment_guide(attachment_id='SO10003/1', purpose='dispatch')
            self.assertTrue(val['valid'])
            self.assertTrue(val['state']['on_dock'])

            sess_res = self.sess_ctrl.save_dispatch_session_line(
                operator_login='op@wb.co', carrier_id=self.carrier.id,
                ei_name='SO10003/1', so_name='SO10003', total=1, current=1,
            )
            self.assertTrue(sess_res['ok'])

            disp_res = self.disp_ctrl.dispatch_packet(picks_ids=['SO10003/1'], operator_login='op@wb.co')
            self.assertEqual(disp_res['status'], 'success')
            self.assertTrue(tag.dispatched)
            self.assertEqual(tag.dispatch_status, 'success')
            self.assertEqual(out_pick.state, 'done')

    def test_04_batch_lte_10_and_gt_10_with_one_without_dock_never_enqueues_or_dispatches(self):
        tags = []
        outs = []
        for i in range(1, 13):
            so, out_pick = self._make_so(f'SO101{i:02d}')
            is_bad = (i == 12)
            tag = self.env['sale.order.ei'].create({
                'so_id': so,
                'sequence_number': 1,
                'on_dock': False if is_bad else True,
                'dock_id': False if is_bad else self.dock_rec,
                'on_bin': True if is_bad else False,
                'bin_id': self.bin_rec if is_bad else False,
            })
            tags.append(tag)
            outs.append(out_pick)

        with patch.object(dispatch_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)):
            # Lote <= 10 (9 buenos + 1 malo)
            res_small = self.disp_ctrl.dispatch_packet(
                picks_ids=[t.display_name_custom for t in tags[:9] + [tags[11]]],
                operator_login='op@wb.co',
            )
            self.assertEqual(res_small['status'], 'error')
            self.assertEqual(res_small['code'], 'dock_required')
            self.assertFalse(any(t.dispatched for t in tags))
            self.assertTrue(all(o.state == 'assigned' for o in outs))

            # Lote > 10 (11 buenos + 1 malo) -> pre-check síncrono bloquea antes de encolar
            res_large = self.disp_ctrl.dispatch_packet(
                picks_ids=[t.display_name_custom for t in tags],
                operator_login='op@wb.co',
            )
            self.assertEqual(res_large['status'], 'error')
            self.assertEqual(res_large['code'], 'dock_required')
            self.assertEqual(self.env['wmds.queued_tasks'].search_count([]), 0)

    def test_05_nonexistent_ei_never_autocreated_or_dispatched(self):
        so, out_pick = self._make_so('SO10484285', ei_total=2)
        before_count = self.env['sale.order.ei'].search_count([])

        with patch.object(dock_n_bin_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(session_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(dispatch_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)):
            # Escaneo en BIN (sin purpose='dispatch'): sigue permitiendo valid=True sin crear en BD
            val_bin = self.dock_ctrl.validate_attachment_guide(attachment_id='SO10484285/1')
            self.assertTrue(val_bin['valid'])
            self.assertFalse(val_bin['ei_exists'])
            self.assertEqual(self.env['sale.order.ei'].search_count([]), before_count)

            # Escaneo en Despacho: bloqueado sin auto-crear
            val_disp = self.dock_ctrl.validate_attachment_guide(attachment_id='SO10484285/1', purpose='dispatch')
            self.assertFalse(val_disp['valid'])
            self.assertTrue(val_disp['dock_blocked'])
            self.assertEqual(self.env['sale.order.ei'].search_count([]), before_count)

            sess_res = self.sess_ctrl.save_dispatch_session_line(
                operator_login='op@wb.co', carrier_id=self.carrier.id,
                ei_name='SO10484285/1', so_name='SO10484285', total=2, current=1,
            )
            self.assertFalse(sess_res['ok'])
            self.assertTrue(sess_res['dock_blocked'])
            self.assertEqual(self.env['sale.order.ei'].search_count([]), before_count)

            disp_res = self.disp_ctrl.dispatch_packet(picks_ids=['SO10484285/1'], operator_login='op@wb.co')
            self.assertEqual(disp_res['status'], 'error')
            self.assertEqual(disp_res['code'], 'missing_ei')
            self.assertEqual(self.env['sale.order.ei'].search_count([]), before_count)
            self.assertEqual(out_pick.state, 'assigned')

    def test_06_fulfillment_and_mayoreo_never_blocked_by_dock(self):
        team_mayoreo = self.env['crm.team'].create({'name': 'Mayoreo B2B'})
        so_wholesale, out_w = self._make_so('SO20001', data_is_wholesale_sale=True, team_id=team_mayoreo)
        so_full_fbc, out_f1 = self._make_so('SO20002', fulfillment='fbc')
        so_full_flag, out_f2 = self._make_so('SO20003', data_is_fulfillment=True)

        tag_w = self.env['sale.order.ei'].create({'so_id': so_wholesale, 'sequence_number': 1})
        tag_f1 = self.env['sale.order.ei'].create({'so_id': so_full_fbc, 'sequence_number': 1})
        tag_f2 = self.env['sale.order.ei'].create({'so_id': so_full_flag, 'sequence_number': 1})

        with patch.object(dock_n_bin_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(session_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)), \
             patch.object(dispatch_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)):
            for tag in (tag_w, tag_f1, tag_f2):
                val = self.dock_ctrl.validate_attachment_guide(attachment_id=tag.display_name_custom, purpose='dispatch')
                self.assertTrue(val['valid'])
                self.assertFalse(val['requires_dock'])

                sess_res = self.sess_ctrl.save_dispatch_session_line(
                    operator_login='op@wb.co', carrier_id=self.carrier.id,
                    ei_name=tag.display_name_custom, so_name=tag.so_id.name, total=1, current=1,
                )
                self.assertTrue(sess_res['ok'])

            disp_res = self.disp_ctrl.dispatch_packet(
                picks_ids=[tag_w.display_name_custom, tag_f1.display_name_custom, tag_f2.display_name_custom],
                operator_login='op@wb.co',
            )
            self.assertEqual(disp_res['status'], 'success')
            self.assertTrue(all(t.dispatched for t in (tag_w, tag_f1, tag_f2)))
            self.assertEqual(out_w.state, 'done')
            self.assertEqual(out_f1.state, 'done')
            self.assertEqual(out_f2.state, 'done')

            # También verificar dispatch_wholesale_order directo
            so_w2, out_w2 = self._make_so('SO20004', data_is_wholesale_sale=True)
            w_res = self.disp_ctrl.dispatch_wholesale_order(so_id=so_w2.id, operator_login='op@wb.co')
            self.assertEqual(w_res['status'], 'success')
            self.assertEqual(out_w2.state, 'done')

    def test_07_cones_and_cancelled_extension_points_unbroken(self):
        so_cone, _ = self._make_so('SO30001')
        tag_cone = self.env['sale.order.ei'].create({
            'so_id': so_cone, 'sequence_number': 1, 'on_dock': True, 'dock_id': self.dock_rec, '_cone_block': True,
        })
        so_cancel, _ = self._make_so('SO30002', state='cancel', _allow_cancelled=True)
        tag_cancel = self.env['sale.order.ei'].create({'so_id': so_cancel, 'sequence_number': 1})

        with patch.object(dispatch_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)):
            res_cone = self.disp_ctrl.dispatch_packet(picks_ids=[tag_cone.display_name_custom], operator_login='op@wb.co')
            self.assertEqual(res_cone['status'], 'error')
            self.assertIn('cono', res_cone['message'].lower())

            res_cancel = self.disp_ctrl.dispatch_packet(picks_ids=[tag_cancel.display_name_custom], operator_login='op@wb.co')
            self.assertEqual(res_cancel['status'], 'success')
            self.assertTrue(tag_cancel.dispatched)

    def test_08_worker_failure_is_visible_and_logged(self):
        so_ok, out_ok = self._make_so('SO40001')
        so_bad, out_bad = self._make_so('SO40002')
        tag_ok = self.env['sale.order.ei'].create({
            'so_id': so_ok, 'sequence_number': 1, 'on_dock': True, 'dock_id': self.dock_rec,
        })
        tag_bad = self.env['sale.order.ei'].create({
            'so_id': so_bad, 'sequence_number': 1, 'on_bin': True, 'bin_id': self.bin_rec,
        })

        task = self.env['wmds.queued_tasks'].create({
            'task_type': 'dispatch_package',
            'params': json.dumps({
                'picks_ids': [tag_ok.display_name_custom, tag_bad.display_name_custom, 'SO99999/1'],
                'operator_login': 'op@wb.co',
            }),
            'operator_login': 'op@wb.co',
            'status': 'pending',
        })
        task._process_task()

        self.assertEqual(task.status, 'completed_with_errors')
        self.assertIn('BIN BIN-01', task.error_message)
        self.assertIn('SO99999/1', task.error_message)
        self.assertTrue(tag_ok.dispatched)
        self.assertEqual(out_ok.state, 'done')
        self.assertFalse(tag_bad.dispatched)
        self.assertEqual(tag_bad.dispatch_status, 'failed')
        self.assertEqual(out_bad.state, 'assigned')

        # Log en wmds.log y notificación bus
        logs = self.env['wmds.log'].search([('sale', '=', so_bad.id)])
        self.assertTrue(any('ERROR DESPACHO EN COLA' in (l.log or '') for l in logs))
        self.assertTrue(len(self.env['bus.bus'].sent) >= 1)

        # Endpoint de visibilidad para DispatchComponent.vue
        with patch.object(dispatch_ctrl_mod, 'request', types.SimpleNamespace(env=self.env)):
            st = self.disp_ctrl.get_queued_task_status(task_id=task.id)
            self.assertTrue(st['ok'])
            self.assertTrue(st['task']['has_errors'])
            recent = self.disp_ctrl.get_queued_task_status(operator_login='op@wb.co')
            self.assertTrue(recent['ok'])
            self.assertEqual(len(recent['failed_tasks']), 1)


if __name__ == '__main__':
    unittest.main()
