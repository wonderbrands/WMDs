from odoo import http, fields
from odoo.http import request
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

class Dispatch(http.Controller):

    @http.route('/wmds/v2/engine/get/pending_full_dispatch', type='json', auth='user', methods=['POST'], csrf=True)
    def get_pending_full_dispatch(self, **kw):
        try:
            moves = request.env["stock.move"].sudo().search([
                ('on_dock', '=', True),
                ('dispatched', '=', False)
            ])
            
            res = []
            for move in moves:
                res.append({
                    "id": move.id,
                    "product": move.product_id.display_name,
                    "qty": move.qty_remaining,
                    "total_qty": move.quantity,
                    "origin": move.picking_id.origin or move.picking_id.name,
                    "dock": move.dock_id.name,
                    "sla_priority_level": move.picking_id.sla_priority_level if move.picking_id else 'normal',
                    "sla_priority_label": move.picking_id.sla_priority_label if move.picking_id else '',
                    "sla_date": move.picking_id.sla_date if move.picking_id else False,
                })
            return res
        except Exception as e:
            return {"error": str(e)}

    @http.route('/wmds/v2/engine/post/dispatch_full_items', type='json', auth='user', methods=['POST'], csrf=True)
    def dispatch_full_items(self, **kw):
        try:
            items = kw.get("items", []) # List of {move_id, qty}
            operator_login = kw.get("operator_login")
            
            operator = request.env["res.users"].sudo().search([('login', '=', operator_login)], limit=1)
            user_id = operator.id if operator else request.env.user.id

            for item in items:
                move = request.env["stock.move"].sudo().browse(item['move_id'])
                if not move.exists():
                    continue
                
                qty_to_dispatch = item['qty']
                if qty_to_dispatch <= 0:
                    continue
                
                # Check if we are over-dispatching
                if qty_to_dispatch > move.qty_remaining:
                    qty_to_dispatch = move.qty_remaining
                
                new_qty_dispatched = move.qty_dispatched + qty_to_dispatch
                
                move_vals = {
                    'qty_dispatched': new_qty_dispatched,
                }
                
                if new_qty_dispatched >= move.quantity:
                    move_vals.update({
                        'dispatched': True,
                        'on_dock': False,
                        'dock_id': False
                    })
                
                move.write(move_vals)
                
                log_msg = f"Despacho parcial: {qty_to_dispatch} de {move.product_id.display_name} (Origen: {move.picking_id.name}) entregado a paquetería por {operator_login}."
                if move.dispatched:
                    log_msg = f"Despacho total: {move.product_id.display_name} (Origen: {move.picking_id.name}) entregado a paquetería por {operator_login}."
                
                # Log en picking
                request.env['wmds.log'].sudo().create({
                    'pick': move.picking_id.id,
                    'log': log_msg,
                    'user': user_id,
                    'date': fields.Datetime.now(),
                })
                
                # Note: wmds.log.create override will automatically propagate this to the batch if pick has one.

            return {"status": "success"}
        except Exception as e:
            _logger.error(f"Error en dispatch_full_items: {e}")
            return {"status": "error", "message": str(e)}

    def _precheck_dispatch_batch(self, packs_ids, operator):
        """Pre-validación síncrona compartida para lotes <=10 y >10 antes de encolar/cerrar/imprimir.

        No auto-crea etiquetas EI ni hereda DOCK de hermanas. Bloquea estrictamente
        pedidos drop sin DOCK y deja pasar pedidos fulfillment/mayoreo o canceladas
        habilitadas por complemento.
        """
        queued_model = request.env['wmds.queued_tasks']
        normalized_packs = [queued_model._normalize_barcode(p) for p in packs_ids]
        lookup_keys = list(set(packs_ids + normalized_packs))

        ei_tags = request.env["sale.order.ei"].sudo().search([
            ('display_name_custom', 'in', lookup_keys)
        ])
        tag_by_name = {t.display_name_custom: t for t in ei_tags}

        missing_names = []
        for raw_id, norm_id in zip(packs_ids, normalized_packs):
            if norm_id not in tag_by_name and raw_id not in tag_by_name:
                missing_names.append(raw_id)
        if missing_names:
            return None, {
                "status": "error",
                "code": "missing_ei",
                "message": (
                    "Despacho bloqueado: Las siguientes etiquetas no existen registradas en el sistema "
                    f"(sin BIN/DOCK): {', '.join(missing_names)}."
                ),
                "blocked_items": missing_names,
            }

        already_dispatched = ei_tags.filtered(lambda t: t.dispatched)
        if already_dispatched:
            return None, {
                "status": "error",
                "code": "already_dispatched",
                "message": f"Operación duplicada: Los paquetes {', '.join(already_dispatched.mapped('display_name_custom'))} ya han sido despachados previamente.",
            }

        # Validación estricta de DOCK solo para drop (sin herencia entre hermanas)
        blocked_items = []
        for tag in ei_tags:
            so = tag.so_id
            if so and so.state == 'cancel' and so._wmds_dispatch_allows_cancelled():
                continue
            if not tag._wmds_requires_dock_for_dispatch():
                continue
            if not tag._wmds_is_ready_in_dock():
                blocked_items.append({
                    "name": tag.display_name_custom,
                    "location": tag._wmds_get_current_location_label(),
                    "message": tag._wmds_dock_block_message(),
                })
        if blocked_items:
            details = "; ".join(f"{b['name']} ({b['location']})" for b in blocked_items)
            return None, {
                "status": "error",
                "code": "dock_required",
                "message": f"Despacho bloqueado: Los siguientes paquetes drop no están en DOCK: {details}.",
                "blocked_items": blocked_items,
            }

        # Punto de extensión: los complementos pueden descartar EI o detener el despacho.
        ei_tags, prefilter_error = ei_tags._wmds_dispatch_prefilter(operator=operator)
        if prefilter_error:
            return None, {"status": "error", "message": prefilter_error}

        cancelled_sos = ei_tags.mapped('so_id').filtered(
            lambda s: s.state == 'cancel' and not s._wmds_dispatch_allows_cancelled())
        if cancelled_sos:
            so_names = ", ".join(cancelled_sos.mapped('name'))
            return None, {
                "status": "error",
                "message": f"No se puede despachar: Los pedidos {so_names} están cancelados."
            }

        # Validar si la entrega OUT ya fue cerrada previamente (para SO no canceladas)
        non_cancelled_sos = ei_tags.mapped('so_id').filtered(lambda s: s.state != 'cancel')
        if non_cancelled_sos:
            out_pickings = request.env['stock.picking'].sudo().search([
                ('sale_id', 'in', non_cancelled_sos.ids),
                '|',
                ('picking_type_id.code', '=', 'outgoing'),
                ('picking_type_id.name', 'in', ['Órdenes de entrega', 'Delivery Orders']),
            ])
            picks_by_so = {}
            for p in out_pickings:
                picks_by_so.setdefault(p.sale_id.id, []).append(p)
            already_closed_sos = [
                so.name for so in non_cancelled_sos
                if picks_by_so.get(so.id) and all(p.state in ('done', 'cancel') for p in picks_by_so[so.id])
            ]
            if already_closed_sos:
                return None, {
                    "status": "error",
                    "message": f"Operación duplicada: La entrega de las siguientes órdenes ya fue cerrada previamente en Odoo: {', '.join(already_closed_sos)}."
                }

        return ei_tags, None

    @http.route('/wmds/v2/engine/post/dispatch_packet', type='json', auth='user', methods=['POST'], csrf=True)
    def dispatch_packet(self, **kw):
        try:
            packs_ids = kw.get("picks_ids", []) 
            operator_login = kw.get("operator_login")

            _logger.info("Inicio de dispatch_packet")

            if not packs_ids:
                _logger.info("Validacion fallida: sin guias")
                return {"status": "error", "message": "No hay guías para procesar"}

            operator = request.env["res.users"].sudo().search([('login', '=', operator_login)], limit=1)
            user_id = operator.id if operator else request.env.user.id
            _logger.info(f"Usuario asignado: {user_id}")

            # Pre-check síncrono obligatorio ANTES de encolar (>10) o despachar (<=10)
            ei_tags, precheck_error = self._precheck_dispatch_batch(packs_ids, operator)
            if precheck_error:
                return precheck_error

            if len(packs_ids) > 10:
                import json
                task = request.env['wmds.queued_tasks'].sudo().create({
                    'task_type': 'dispatch_package',
                    'params': json.dumps(kw),
                    'operator_login': operator_login or '',
                    'status': 'pending',
                })
                task._trigger_async_process()
                return {
                    "status": "queued",
                    "queued_task_id": task.id,
                    "message": f"Debido al número de paquetes ({len(packs_ids)}), la tarea se ha encolado en segundo plano."
                }

            # 1. Bloqueo de concurrencia e Idempotencia (Caso 2)
            request.env.cr.execute("SELECT id FROM sale_order_ei WHERE id IN %s FOR UPDATE", [tuple(ei_tags.ids)])

            already_dispatched = ei_tags.filtered(lambda t: t.dispatched)
            if already_dispatched:
                return {
                    "status": "error",
                    "message": f"Operación duplicada: Los paquetes {', '.join(already_dispatched.mapped('display_name_custom'))} ya han sido despachados previamente."
                }

            # 2. Re-validación de DOCK tras FOR UPDATE (evita condición de carrera)
            no_dock_tags = ei_tags.filtered(
                lambda t: t._wmds_requires_dock_for_dispatch()
                and not (t.so_id and t.so_id.state == 'cancel' and t.so_id._wmds_dispatch_allows_cancelled())
                and not t._wmds_is_ready_in_dock()
            )
            if no_dock_tags:
                details = "; ".join(
                    f"{t.display_name_custom} ({t._wmds_get_current_location_label()})"
                    for t in no_dock_tags
                )
                return {
                    "status": "error",
                    "code": "dock_required",
                    "message": f"Despacho bloqueado: Los siguientes paquetes drop no están en DOCK: {details}."
                }
            
            # Punto de extensión: EI que un complemento resuelve fuera del flujo normal.
            special = ei_tags._wmds_dispatch_handle(operator=operator)
            if special['handled'] and 'dispatch_status' in request.env['sale.order.ei']._fields:
                special['handled'].write({'dispatch_status': 'success'})
            if special['errors']:
                return {"status": "error", "message": " ".join(special['errors'])}
            ei_tags -= special['consumed']

            sale_orders = ei_tags.mapped('so_id')

            # 4. Transaccionalidad Atómica y Validación de OUT (Caso 1)
            missing_packs_global = []
            with request.env.cr.savepoint():
                vals = {
                    'dispatched': True,
                    'on_dock': False,
                    'dock_id': False,
                }
                if 'dispatch_status' in request.env['sale.order.ei']._fields:
                    vals['dispatch_status'] = 'success'
                ei_tags.write(vals)
                _logger.info("EI tags actualizados a dispatched y removidos de DOCK")
                
                for tag in ei_tags:
                    log_msg = f"Paquete {tag.display_name_custom} entregado a paquetería por {operator_login}."
                    
                    # Log en Picking
                    picking = request.env['stock.picking'].sudo().search([
                        ('sale_id', '=', tag.so_id.id),
                        ('state', 'in', ['assigned', 'done']),
                        ('picking_type_id.name', 'ilike', 'Pick')
                    ], order='date_done desc', limit=1)
                    
                    if picking:
                        request.env["wmds.log"].sudo().create({
                            "pick": picking.id,
                            "log": log_msg,
                            "user": user_id,
                        })
                    else:
                        request.env['wmds.log'].sudo().create({
                            'sale': tag.so_id.id,
                            'log': log_msg,
                            'user': user_id,
                            'date': fields.Datetime.now(),
                        })
                    
                    _logger.info(f"Log creado para paquete {tag.display_name_custom}")

                for so in sale_orders:
                    # Verificar si faltan etiquetas por despachar según ei_total
                    total_ei = so.ei_total
                    dispatched_ei_count = request.env['sale.order.ei'].sudo().search_count([
                        ('so_id', '=', so.id),
                        ('dispatched', '=', True)
                    ])
                    
                    if dispatched_ei_count < total_ei:
                        existing_seqs = request.env['sale.order.ei'].sudo().search([
                            ('so_id', '=', so.id),
                            ('dispatched', '=', True)
                        ]).mapped('sequence_number')
                        
                        missing_seqs = [str(i) for i in range(1, total_ei + 1) if i not in existing_seqs]
                        missing_packs_global.append(f"{so.name} (Faltan: {', '.join(missing_seqs)})")
                        _logger.info(f"Faltan paquetes para SO {so.id}")
                    else:
                        # Si ya están todos los paquetes despachados, procesar y validar pickings OUT
                        pickings = request.env['stock.picking'].sudo().search([
                            ('sale_id', '=', so.id),
                            '|',
                            ('picking_type_id.code', '=', 'outgoing'),
                            ('picking_type_id.name', 'in', ['Órdenes de entrega', 'Delivery Orders']),
                            ('state', 'not in', ['done', 'cancel'])
                        ])
                        for picking in pickings:
                            picking.with_context(wmds_dispatch_in_progress=True).action_assign()
                            
                            # Pre-llenar cantidades realizadas para evitar wizard de cantidades vacías
                            for move in picking.move_ids:
                                if move.state not in ('done', 'cancel'):
                                    move.with_context(wmds_dispatch_in_progress=True).write({
                                        'quantity': move.product_uom_qty,
                                        'picked': True
                                    })
                            
                            res = picking.with_context(wmds_dispatch_in_progress=True).button_validate()
                            if isinstance(res, dict) and res.get('res_model') == 'stock.backorder.confirmation':
                                wizard = request.env['stock.backorder.confirmation'].with_context(res['context']).sudo().create({
                                    'pick_ids': [(4, picking.id)]
                                })
                                wizard.process()
                            
                            # Verificación estricta de estado: evitar dejar pickings en assigned
                            if picking.state != 'done':
                                raise UserError(f"No se pudo completar la entrega del albarán {picking.name} en Odoo (estado final: {picking.state}).")
                            _logger.info(f"Picking {picking.name} validado exitosamente")

            res = {"status": "success"}
            if missing_packs_global:
                res["warning"] = f"Atención: Faltan paquetes por entregar de estas órdenes: {', '.join(missing_packs_global)}"
            
            _logger.info("Fin de dispatch_packet")
            return res

        except Exception as e:
            _logger.error(f"Excepcion: {e}")
            return {"status": "error", "message": str(e)}

    @http.route('/wmds/v2/engine/post/get_queued_task_status', type='json', auth='user', methods=['POST'], csrf=True)
    def get_queued_task_status(self, **kw):
        """Consulta el estado de una tarea encolada o los fallos recientes del operador."""
        try:
            task_id = kw.get("task_id")
            operator_login = kw.get("operator_login")
            Tasks = request.env['wmds.queued_tasks'].sudo()

            if task_id:
                task = Tasks.browse(int(task_id))
                if not task.exists():
                    return {"ok": False, "error": "Tarea no encontrada"}
                return {
                    "ok": True,
                    "task": {
                        "id": task.id,
                        "status": task.status,
                        "error_message": task.error_message or "",
                        "info_message": task.info_message or "",
                        "has_errors": task.status in ('failed', 'completed_with_errors'),
                    },
                }

            if operator_login:
                from datetime import datetime, timedelta
                since = datetime.now() - timedelta(hours=24)
                failed_tasks = Tasks.search([
                    ('task_type', '=', 'dispatch_package'),
                    ('operator_login', '=', operator_login),
                    ('status', 'in', ['failed', 'completed_with_errors']),
                    ('date_created', '>=', fields.Datetime.to_string(since)),
                ], order='id desc', limit=5)
                return {
                    "ok": True,
                    "failed_tasks": [
                        {
                            "id": t.id,
                            "status": t.status,
                            "error_message": t.error_message or "",
                            "date_created": fields.Datetime.to_string(t.date_created) if t.date_created else "",
                        }
                        for t in failed_tasks
                    ],
                }

            return {"ok": True, "failed_tasks": []}
        except Exception as e:
            _logger.error(f"Error en get_queued_task_status: {e}")
            return {"ok": False, "error": str(e)}

    @http.route('/wmds/v2/engine/post/dispatch_wholesale_order', type='json', auth='user', methods=['POST'], csrf=True)
    def dispatch_wholesale_order(self, **kw):
        try:
            so_id = kw.get("so_id")
            operator_login = kw.get("operator_login")
            
            if not so_id:
                return {"status": "error", "message": "so_id requerido"}
            
            so = request.env["sale.order"].sudo().browse(int(so_id))
            if not so.exists():
                return {"status": "error", "message": "Pedido no encontrado"}
                
            if not so.data_is_wholesale_sale:
                return {"status": "error", "message": "El pedido no es de tipo Mayoreo."}
                
            if so.state == 'cancel':
                return {"status": "error", "message": "El pedido está cancelado."}
                
            out_pickings = request.env['stock.picking'].sudo().search([
                ('sale_id', '=', so.id),
                '|',
                ('picking_type_id.code', '=', 'outgoing'),
                ('picking_type_id.name', 'in', ['Órdenes de entrega', 'Delivery Orders']),
            ])
            if not out_pickings:
                return {"status": "error", "message": "No se encontraron transferencias de salida (OUT) para este pedido."}
                
            pending_out = out_pickings.filtered(lambda p: p.state not in ['done', 'cancel'])
            if not pending_out:
                return {"status": "error", "message": "El pedido ya fue despachado anteriormente."}
                
            operator = request.env["res.users"].sudo().search([('login', '=', operator_login)], limit=1)
            user_id = operator.id if operator else request.env.user.id
            
            # Validate OUT pickings
            for picking_out in pending_out:
                picking_out.action_assign()
                for move in picking_out.move_ids:
                    if move.state not in ('done', 'cancel'):
                        move.write({
                            'quantity': move.product_uom_qty,
                            'picked': True
                        })
                res = picking_out.button_validate()
                if isinstance(res, dict) and res.get('res_model') == 'stock.backorder.confirmation':
                    wizard = request.env['stock.backorder.confirmation'].with_context(res['context']).sudo().create({
                        'pick_ids': [(4, picking_out.id)]
                    })
                    wizard.process()
            
            # Remove all moves/picks of this SO from the DOCK
            all_pickings = request.env['stock.picking'].sudo().search([('sale_id', '=', so.id)])
            all_moves = all_pickings.mapped('move_ids')
            dock_moves = all_moves.filtered(lambda m: m.on_dock or m.dock_id)
            if dock_moves:
                dock_moves.write({
                    'on_dock': False,
                    'dock_id': False,
                    'dispatched': True
                })

            log_msg = f"Despacho Mayoreo: Pedido {so.name} despachado por {operator_login}."
            request.env["wmds.log"].sudo().create({
                "sale": so.id,
                "log": log_msg,
                "user": user_id,
            })
            
            return {"status": "success", "message": f"Pedido de Mayoreo {so.name} despachado correctamente y picks removidos del dock."}
        except Exception as e:
            _logger.error(f"Error en dispatch_wholesale_order: {e}")
            return {"status": "error", "message": str(e)}

    @http.route('/wmds/v2/engine/post/print_wholesale_dispatch_sheet', type='json', auth='user', methods=['POST'], csrf=True)
    def print_wholesale_dispatch_sheet(self, **kw):
        try:
            so_id = kw.get("so_id")
            operator_login = kw.get("operator_login")
            
            if not so_id:
                return {"ok": False, "error": "so_id requerido"}
                
            so = request.env["sale.order"].sudo().browse(int(so_id))
            if not so.exists():
                return {"ok": False, "error": "Pedido no encontrado"}
                
            operator = request.env["res.users"].sudo().search([('login', '=', operator_login)], limit=1)
            user = operator if operator else request.env.user
            
            # Search if a completed dispatch session already exists for this SO
            session = request.env["wmds.dispatch.session"].sudo().search([
                ('operator_id', '=', user.id),
                ('state', '=', 'completed'),
                ('line_ids.so_name', '=', so.name)
            ], limit=1)
            
            if not session:
                # Create a new completed session dynamically for this wholesale order
                session = request.env["wmds.dispatch.session"].sudo().create({
                    'operator_id': user.id,
                    'state': 'completed',
                    'date_start': fields.Datetime.now(),
                    'date_end': fields.Datetime.now(),
                    'carrier_id': so.data_carrier_selection_relational.id if so.data_carrier_selection_relational else False,
                })
                
                # Create session line
                prod_names = ", ".join(so.order_line.filtered(lambda l: l.product_id).mapped('product_id.name'))
                if len(prod_names) > 60:
                    prod_names = prod_names[:57] + "..."
                    
                request.env["wmds.dispatch.session.line"].sudo().create({
                    'session_id': session.id,
                    'ei_name': so.name,
                    'so_name': so.name,
                    'product_name': prod_names or "Mayoreo",
                    'carrier_name': so.data_carrier_selection_relational.name if so.data_carrier_selection_relational else "N/A",
                    'total_ei': 1,
                    'scan_datetime': fields.Datetime.now(),
                    'sequence_number': 1,
                    'dispatched_count': 1,
                })
                
                # Create the dispatch sheet record
                request.env["wmds.dispatch.sheet"].sudo().create_from_session(session)
            
            # Print Action
            report = request.env.ref('wmds.action_report_dispatch_sheet')
            action = report.sudo().report_action(session.id)
            
            return {
                "ok": True,
                "action": action,
                "session_id": session.id
            }
        except Exception as e:
            _logger.error(f"Error en print_wholesale_dispatch_sheet: {e}")
            return {"ok": False, "error": str(e)}