from odoo import http, fields
from odoo.http import request
from odoo.exceptions import UserError
from odoo.service.model import PG_CONCURRENCY_EXCEPTIONS_TO_RETRY
import traceback
import logging

_logger = logging.getLogger(__name__)


class DockNBin(http.Controller):

    @http.route('/wmds/v2/engine/post/validate_attachment_guide', type='json', auth='user', methods=['POST'], csrf=True)
    def validate_attachment_guide(self, **kw):
        try:
            attachment_id = kw.get("attachment_id")
            purpose = (kw.get("purpose") or "").strip().lower()
            if not attachment_id:
                return {'error': 'Not found', 'message': 'ID is required'}

            # Buscar si ya existe (NO auto-crear EI aquí para no falsificar estado BIN/DOCK)
            ei_tag = request.env["sale.order.ei"].sudo().search([
                    ('display_name_custom', '=', attachment_id)
                ], limit=1)

            if ei_tag:
                so = ei_tag.so_id
                already_processed_count = request.env["sale.order.ei"].sudo().search_count([
                    ('so_id', '=', so.id),
                    '|', '|', ('on_bin', '=', True), ('on_dock', '=', True), ('dispatched', '=', True)
                ])
                dispatched_count = request.env["sale.order.ei"].sudo().search_count([
                    ('so_id', '=', so.id),
                    ('dispatched', '=', True)
                ])

                res = {
                    "valid": True,
                    "ei_exists": True,
                    "so": so.name,
                    "so_state": so.state,
                    "name": ei_tag.display_name_custom,
                    "total": so.ei_total,
                    "current": ei_tag.sequence_number,
                    "processed_count": already_processed_count,
                    "dispatched_count": dispatched_count,
                    "order_flow_type": ei_tag._wmds_get_order_flow_type(),
                    "requires_dock": ei_tag._wmds_requires_dock_for_dispatch(),
                    "location_label": ei_tag._wmds_get_current_location_label(),
                    "state": {
                        "on_bin": ei_tag.on_bin,
                        "bin_name": ei_tag.bin_id.name if ei_tag.bin_id else False,
                        "on_dock": ei_tag.on_dock,
                        "dock_name": ei_tag.dock_id.name if ei_tag.dock_id else False,
                        "dispatched": ei_tag.dispatched
                    }
                }
                # Punto de extensión: datos extra de los complementos.
                res.update(ei_tag._wmds_scan_extra_values())
                return res

            # No existe EI en BD: verificar si tiene formato SOXXXX/N válido
            if '/' in attachment_id:
                parts = attachment_id.split('/')
                if len(parts) == 2:
                    so_name, seq_str = parts
                    try:
                        seq = int(seq_str)
                        so = request.env['sale.order'].sudo().search([('name', '=', so_name)], limit=1)
                        if so and 0 < seq <= so.ei_total:
                            order_flow_type = so._wmds_get_order_flow_type()
                            requires_dock = so._wmds_requires_dock_for_dispatch()
                            is_cancelled_hold = (so.state == 'cancel' and so._wmds_dispatch_allows_cancelled())
                            location_label = "Mesa de empaque / Sin registro en BIN ni DOCK"

                            if purpose == 'dispatch' and requires_dock and not is_cancelled_hold:
                                return {
                                    "valid": False,
                                    "not_registered": True,
                                    "dock_blocked": True,
                                    "so": so.name,
                                    "so_state": so.state,
                                    "name": attachment_id,
                                    "order_flow_type": order_flow_type,
                                    "requires_dock": True,
                                    "location_label": location_label,
                                    "error": (
                                        f"Paquete {attachment_id} no está registrado en BIN ni en DOCK "
                                        f"(ubicación actual: {location_label}). "
                                        f"Debe pasar por BIN y DOCK antes de despachar."
                                    ),
                                }

                            already_processed_count = request.env["sale.order.ei"].sudo().search_count([
                                ('so_id', '=', so.id),
                                '|', '|', ('on_bin', '=', True), ('on_dock', '=', True), ('dispatched', '=', True)
                            ])
                            dispatched_count = request.env["sale.order.ei"].sudo().search_count([
                                ('so_id', '=', so.id),
                                ('dispatched', '=', True)
                            ])
                            return {
                                "valid": True,
                                "ei_exists": False,
                                "so": so.name,
                                "so_state": so.state,
                                "name": attachment_id,
                                "total": so.ei_total,
                                "current": seq,
                                "processed_count": already_processed_count,
                                "dispatched_count": dispatched_count,
                                "order_flow_type": order_flow_type,
                                "requires_dock": requires_dock,
                                "location_label": location_label,
                                "state": {
                                    "on_bin": False,
                                    "bin_name": False,
                                    "on_dock": False,
                                    "dock_name": False,
                                    "dispatched": False,
                                }
                            }
                    except ValueError:
                        pass

            return {"valid": False}

        except Exception as e:
            return {"error": f"{str(e)}\n{traceback.format_exc()}"}


    @http.route('/wmds/v2/engine/post/move_to_bin', type='json', auth='user', methods=['POST'], csrf=True)
    def move_to_bin(self, **kw):
        _logger.info(f"Iniciando move_to_bin con datos: {kw}")
        try:
            bin_name = kw.get("bin")
            operator_login = kw.get("operator")

            if not bin_name or not operator_login:
                _logger.error("Faltan datos en move_to_bin")
                return {'error': 'Missing data'}

            bin_storage = request.env["bin.storage"].sudo().search([('name', '=', bin_name)], limit=1)
            if not bin_storage:
                _logger.error(f"Bin {bin_name} no encontrado")
                return {'error': 'Bin not found'}

            if bin_storage.state == 'blocked':
                return {'error': f"El BIN {bin_name} está bloqueado. No se pueden ingresar más productos.", 'ok': False}

            # Se ejecuta en la propia petición (sin cola) para que el BIN quede listo de inmediato.
            return bin_storage._wmds_move_to_bin(
                operator_login,
                orders=kw.get("orders"),
                batch_id=kw.get("batch_id"),
                pick_id=kw.get("pick_id"),
                carrier_id=kw.get("carrier_id"),
            )

        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            # Odoo reintenta la petición completa ante errores de concurrencia
            raise
        except UserError as e:
            request.env.cr.rollback()
            return {"error": str(e)}
        except Exception as e:
            request.env.cr.rollback()
            _logger.error(f"Error grave en move_to_bin: {str(e)}\n{traceback.format_exc()}")
            return {"error": str(e)}

    @http.route('/wmds/v2/engine/post/validate_bin', type='json', auth='user', methods=['POST'], csrf=True)
    def validate_bin(self, **kw):
        try:
            bin_name = kw.get("bin")
            purpose = kw.get("purpose", "in") # 'in' to add items, 'out' to take items
            
            if not bin_name:
                return {'error': 'El nombre del BIN es requerido', 'valid': False}

            bin_storage = request.env["bin.storage"].sudo().search([('name', '=', bin_name)], limit=1)
            if not bin_storage:
                return {'error': f'El BIN {bin_name} no existe', 'valid': False}

            # Si no se pasa purpose explícito, por defecto asumimos 'in' a menos que sea vaciado
            if bin_storage.state == 'blocked' and purpose != 'out' and purpose != 'inspect':
                return {'error': f'El BIN {bin_name} ya está bloqueado', 'valid': False}

            incoming_origin = kw.get("origin")
            if not incoming_origin:
                pick_id = kw.get("pick_id")
                batch_id = kw.get("batch_id")
                if pick_id:
                    p = request.env['stock.picking'].sudo().browse(int(pick_id))
                    incoming_origin = p.origin if p.exists() else False
                elif batch_id:
                    b = request.env['stock.picking.batch'].sudo().browse(int(batch_id))
                    if b.exists():
                        b_origins = list(filter(None, set(b.picking_ids.mapped('origin'))))
                        incoming_origin = b_origins[0] if b_origins else False

            if purpose == "in" and incoming_origin:
                # Regla: Ningún otro BIN puede tener este mismo documento origen asignado
                other_bin = request.env['bin.storage'].sudo().search([
                    ('origin_doc', '=', incoming_origin),
                    ('id', '!=', bin_storage.id)
                ], limit=1)
                if other_bin:
                    return {
                        'error': f"El documento origen '{incoming_origin}' ya está asignado al BIN '{other_bin.name}'. No puede haber más de un BIN para el mismo origen.",
                        'valid': False
                    }

                # Regla: Este BIN solo puede admitir un documento origen
                if bin_storage.origin_doc and bin_storage.origin_doc != incoming_origin:
                    return {
                        'error': f"El BIN {bin_name} ya está asignado al origen '{bin_storage.origin_doc}'. No se pueden ingresar productos del origen '{incoming_origin}'.",
                        'valid': False
                    }

            if purpose == "out" and bin_storage.state != 'blocked':
                return {
                    'error': f"El BIN {bin_name} no está bloqueado. Debe estar bloqueado para poder ser trasladado a DOCK.",
                    'valid': False
                }
            
            ei_tags = request.env["sale.order.ei"].sudo().search([
                ('bin_id', '=', bin_storage.id),
                ('on_bin', '=', True)
            ])

            moves = request.env["stock.move"].sudo().search([
                ('bin_id', '=', bin_storage.id),
                ('on_bin', '=', True)
            ])

            if purpose == "out" and not ei_tags and not moves:
                return {'error': f'El BIN {bin_name} está vacío', 'valid': False}

            packages = [tag.display_name_custom for tag in ei_tags]
            packages += [f"{m.product_id.display_name} ({int(m.quantity)})" for m in moves]

            package_details = []
            for tag in ei_tags:
                tag_so = tag.so_id if tag.so_id else False
                package_details.append({
                    "name": tag.display_name_custom,
                    "so": tag_so.name if tag_so else "N/A",
                    "is_full": False,
                    "sla_priority_level": getattr(tag_so, 'sla_priority_level', 'normal') if tag_so else 'normal',
                    "sla_priority_label": getattr(tag_so, 'sla_priority_label', '') if tag_so else '',
                    "sla_date": getattr(tag_so, 'sla_date', False) if tag_so else False,
                })
            for m in moves:
                pick = m.picking_id
                pick_so = pick.sale_id if pick else False
                package_details.append({
                    "name": f"{m.product_id.display_name} ({int(m.quantity)})",
                    "so": (pick_so.name if pick_so else (pick.name or "N/A")) if pick else "N/A",
                    "is_full": True,
                    "move_id": m.id,
                    "qty": m.quantity,
                    "sla_priority_level": getattr(pick_so, 'sla_priority_level', 'normal') if pick_so else 'normal',
                    "sla_priority_label": getattr(pick_so, 'sla_priority_label', '') if pick_so else '',
                    "sla_date": getattr(pick_so, 'sla_date', False) if pick_so else False,
                })

            return {
                "valid": True,
                "bin": bin_storage.name,
                "state": bin_storage.state,
                "origin_doc": bin_storage.origin_doc or "",
                "packages": packages,
                "package_details": package_details,
                "total_packages": len(packages),
                "has_full": len(moves) > 0,
                "has_ecommerce": len(ei_tags) > 0,
                "carrier_name": bin_storage.carrier_id.name if bin_storage.carrier_id else "",
            }
        except Exception as e:
            return {"error": str(e), "valid": False}


    @http.route('/wmds/v2/engine/post/block_bin', type='json', auth='user', methods=['POST'], csrf=True)
    def block_bin(self, **kw):
        try:
            bin_name = (kw.get("bin") or '').strip()
            if not bin_name:
                return {'error': 'El nombre del BIN es requerido', 'ok': False}
            
            bin_storage = request.env["bin.storage"].sudo().search([('name', '=', bin_name)], limit=1)
            if not bin_storage:
                return {'error': f'El BIN "{bin_name}" no fue encontrado en el sistema.', 'ok': False}

            if bin_storage.state == 'blocked':
                return {'error': f'El BIN {bin_storage.name} ya se encuentra bloqueado.', 'ok': False, 'already_blocked': True}

            # Check for stock
            ei_tags_count = request.env["sale.order.ei"].sudo().search_count([
                ('bin_id', '=', bin_storage.id),
                ('on_bin', '=', True)
            ])
            
            moves_count = request.env["stock.move"].sudo().search_count([
                ('bin_id', '=', bin_storage.id),
                ('on_bin', '=', True)
            ])

            has_stock = (ei_tags_count + moves_count) > 0

            # Permisos: Manager, Operador de pickeo u Operador general
            user = request.env.user
            is_manager = user.has_group('wmds.group_wmds_manager')
            is_picker = user.has_group('wmds.role_wmds_picker') or user.has_group('wmds.group_wmds_operator')

            if has_stock or is_manager or is_picker:
                bin_storage.state = 'blocked'
                _logger.info(f"WMDS: BIN {bin_storage.name} bloqueado por {user.login}")
                return {
                    'ok': True,
                    'state': 'blocked',
                    'bin_name': bin_storage.name,
                    'has_stock': has_stock,
                    'packages_count': ei_tags_count + moves_count
                }
            else:
                return {
                    'error': 'No tienes permisos para bloquear este BIN.', 
                    'ok': False
                }
        except Exception as e:
            _logger.error(f"Error bloqueando BIN: {e}", exc_info=True)
            return {'error': str(e), 'ok': False}

    @http.route('/wmds/v2/engine/post/unblock_bin', type='json', auth='user', methods=['POST'], csrf=True)
    def unblock_bin(self, **kw):
        try:
            bin_name = kw.get("bin")
            if not bin_name:
                return {'error': 'BIN name is required', 'ok': False}
            
            bin_storage = request.env["bin.storage"].sudo().search([('name', '=', bin_name)], limit=1)
            if not bin_storage:
                return {'error': 'Bin not found', 'ok': False}

            is_manager = request.env.user.has_group('wmds.group_wmds_manager')
            if not is_manager:
                return {
                    'error': 'Solo un usuario con rol de Manager puede desbloquear el BIN.', 
                    'ok': False
                }

            bin_storage.state = 'available'
            return {'ok': True, 'state': 'available'}
        except Exception as e:
            return {'error': str(e), 'ok': False}

    @http.route('/wmds/v2/engine/post/validate_dock', type='json', auth='user', methods=['POST'], csrf=True)
    def validate_dock(self, **kw):
        try:
            dock_name = kw.get("dock")
            if not dock_name:
                return {'error': 'El nombre del DOCK es requerido', 'valid': False}

            dock_storage = request.env["dock.storage"].sudo().search([('name', '=', dock_name)], limit=1)
            if not dock_storage:
                return {'error': f'El DOCK {dock_name} no existe', 'valid': False}

            if dock_storage.state == 'blocked':
                return {'error': f'El DOCK {dock_name} ya está ocupado', 'valid': False}

            # Validar contenido actual del DOCK
            has_ei = request.env["sale.order.ei"].sudo().search_count([
                ('dock_id', '=', dock_storage.id),
                ('on_dock', '=', True)
            ]) > 0
            has_moves = request.env["stock.move"].sudo().search_count([
                ('dock_id', '=', dock_storage.id),
                ('on_dock', '=', True)
            ]) > 0

            return {
                "valid": True,
                "dock": dock_storage.name,
                "has_ecommerce": has_ei,
                "has_full": has_moves
            }
        except Exception as e:
            return {"error": str(e), "valid": False}


    @http.route('/wmds/v2/engine/post/move_bin_to_dock', type='json', auth='user', methods=['POST'], csrf=True)
    def move_bin_to_dock(self, **kw):
        try:
            bin_name = kw.get("bin")
            dock_name = kw.get("dock")
            operator_login = kw.get("operator")
            selected_packages = kw.get("selected_packages", []) # List of {name, is_full, move_id}

            if not bin_name or not dock_name or not operator_login:
                return {'error': 'Faltan datos: bin, dock u operator', 'ok': False}

            bin_storage = request.env["bin.storage"].sudo().search([('name', '=', bin_name)], limit=1)
            dock_storage = request.env["dock.storage"].sudo().search([('name', '=', dock_name)], limit=1)

            if not dock_storage or not bin_storage:
                return {'error': 'Bin o Dock no existe', 'ok': False}

            # Se ejecuta en la propia petición (sin cola) para liberar el BIN de inmediato.
            return bin_storage._wmds_move_to_dock(dock_storage, operator_login, selected_packages)

        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            # Odoo reintenta la petición completa ante errores de concurrencia
            raise
        except Exception as e:
            request.env.cr.rollback()
            return {"error": str(e), "ok": False}

    @http.route('/wmds/v2/engine/get/search_manual_dispatch', type='json', auth='user', methods=['POST'], csrf=True)
    def search_manual_dispatch(self, **kw):
        try:
            term = kw.get('term')
            if not term:
                return []
            
            # Identify if the tracking field exists in sale.order
            so_model = request.env['sale.order'].sudo()
            fields_list = so_model._fields
            has_tracking_field = 'yuju_carrier_tracking_ref' in fields_list
            has_carrier_rel = 'carrier_selection_relational' in fields_list

            # Search domain for sale.order
            domain = [('name', 'ilike', term)]
            if has_tracking_field:
                domain = ['|'] + domain + [('yuju_carrier_tracking_ref', 'ilike', term)]
            
            # Also search by EI name
            ei_tags = request.env["sale.order.ei"].sudo().search([('display_name_custom', 'ilike', term)])
            if ei_tags:
                domain = ['|'] + domain + [('id', 'in', ei_tags.mapped('so_id').ids)]
            
            orders = so_model.search(domain, limit=10)
            
            res = []
            for so in orders:
                # EIs (Paquetes)
                so_ei_tags = request.env["sale.order.ei"].sudo().search([('so_id', '=', so.id)])
                eis = []
                for tag in so_ei_tags:
                    status = "Pendiente"
                    location = ""
                    if tag.dispatched:
                        status = "Despachado"
                    elif tag.on_dock:
                        status = "En Dock"
                        location = tag.dock_id.name
                    elif tag.on_bin:
                        status = "En Bin"
                        location = tag.bin_id.name
                    
                    eis.append({
                        "name": tag.display_name_custom,
                        "status": status,
                        "location": location,
                        "on_dock": tag.on_dock,
                        "dock_id": tag.dock_id.id if tag.dock_id else False,
                        "dock_name": tag.dock_id.name if tag.dock_id else False
                    })
                
                # Products (from moves related to this SO)
                pickings = request.env['stock.picking'].sudo().search([('sale_id', '=', so.id)])
                moves = pickings.mapped('move_ids')
                products = []
                for move in moves:
                    products.append({
                        "name": move.product_id.display_name,
                        "qty": move.product_uom_qty,
                        "qty_done": move.quantity,
                        "state": move.state
                    })

                res.append({
                    "id": so.id,
                    "name": so.name,
                    "is_wholesale": so.data_is_wholesale_sale,
                    "carrier": so.carrier_selection_relational.name if has_carrier_rel and so.carrier_selection_relational else "N/A",
                    "tracking": so.yuju_carrier_tracking_ref if has_tracking_field else "N/A",
                    "eis": eis,
                    "products": products
                })
            return res
        except Exception as e:
            _logger.error(f"Error in search_manual_dispatch: {e}")
            return {"error": str(e)}

    @http.route('/wmds/v2/engine/get/active_bins', type='json', auth='user', methods=['POST'], csrf=True)
    def get_active_bins(self, **kw):
        try:
            # Return any bin that has items, regardless of state
            bins = request.env["bin.storage"].sudo().search([])
            res = []
            for b in bins:
                # Contar qué tiene
                move_count = request.env["stock.move"].sudo().search_count([('bin_id', '=', b.id), ('on_bin', '=', True)])
                ei_count = request.env["sale.order.ei"].sudo().search_count([('bin_id', '=', b.id), ('on_bin', '=', True)])
                
                if move_count > 0 or ei_count > 0:
                    res.append({
                        "id": b.id,
                        "name": b.name,
                        "state": b.state,
                        "origin_doc": b.origin_doc or "",
                        "has_ecommerce": ei_count > 0,
                        "has_full": move_count > 0,
                        "total_items": ei_count + move_count,
                        "carrier_name": b.carrier_id.name if b.carrier_id else "Sin carrier"
                    })
            return res
        except Exception as e:
            return {"error": str(e)}

    @http.route('/wmds/v2/engine/get/active_docks', type='json', auth='user', methods=['POST'], csrf=True)
    def get_active_docks(self, **kw):
        try:
            docks = request.env["dock.storage"].sudo().search([])
            res = []
            for d in docks:
                move_count = request.env["stock.move"].sudo().search_count([('dock_id', '=', d.id), ('on_dock', '=', True)])
                ei_count = request.env["sale.order.ei"].sudo().search_count([('dock_id', '=', d.id), ('on_dock', '=', True)])
                
                if move_count > 0 or ei_count > 0:
                    res.append({
                        "id": d.id,
                        "name": d.name,
                        "has_ecommerce": ei_count > 0,
                        "has_full": move_count > 0,
                        "total_items": ei_count + move_count
                    })
            return res
        except Exception as e:
            return {"error": str(e)}

    @http.route('/wmds/v2/engine/get/available_docks', type='json', auth='user', methods=['POST'], csrf=True)
    def get_available_docks(self, **kw):
        try:
            docks = request.env["dock.storage"].sudo().search([('state', '=', 'available')])
            return [{"id": d.id, "name": d.name} for d in docks]
        except Exception as e:
            return {"error": str(e)}

    @http.route('/wmds/v2/engine/get/available_bins', type='json', auth='user', methods=['POST'], csrf=True)
    def get_available_bins(self, **kw):
        try:
            # We can optionally filter by carrier if provided
            carrier_id = kw.get('carrier_id')
            domain = [('state', '=', 'available')]
            if carrier_id:
                domain = ['|', ('carrier_id', '=', int(carrier_id)), ('carrier_id', '=', False), ('state', '=', 'available')]
            
            bins = request.env["bin.storage"].sudo().search(domain)
            return [{"id": b.id, "name": b.name} for b in bins]
        except Exception as e:
            return {"error": str(e)}

    @http.route('/wmds/v2/engine/get/dock_contents', type='json', auth='user', methods=['POST'], csrf=True)
    def get_dock_contents(self, **kw):
        try:
            dock_name = kw.get("dock")
            dock = request.env["dock.storage"].sudo().search([('name', '=', dock_name)], limit=1)
            if not dock:
                return {"error": "Dock no encontrado"}
            
            ei_tags = request.env["sale.order.ei"].sudo().search([
                ('dock_id', '=', dock.id),
                ('on_dock', '=', True)
            ])

            moves = request.env["stock.move"].sudo().search([
                ('dock_id', '=', dock.id),
                ('on_dock', '=', True)
            ])

            package_details = []
            for tag in ei_tags:
                tag_so = tag.so_id if tag.so_id else False
                package_details.append({
                    "name": tag.display_name_custom,
                    "so": tag_so.name if tag_so else "N/A",
                    "is_full": False,
                    "sla_priority_level": getattr(tag_so, 'sla_priority_level', 'normal') if tag_so else 'normal',
                    "sla_priority_label": getattr(tag_so, 'sla_priority_label', '') if tag_so else '',
                    "sla_date": getattr(tag_so, 'sla_date', False) if tag_so else False,
                })
            for m in moves:
                pick = m.picking_id
                pick_so = pick.sale_id if pick else False
                package_details.append({
                    "name": f"{m.product_id.display_name} ({int(m.quantity)})",
                    "so": (pick_so.name if pick_so else (pick.name or "N/A")) if pick else "N/A",
                    "is_full": True,
                    "move_id": m.id,
                    "qty": m.quantity,
                    "sla_priority_level": getattr(pick_so, 'sla_priority_level', 'normal') if pick_so else 'normal',
                    "sla_priority_label": getattr(pick_so, 'sla_priority_label', '') if pick_so else '',
                    "sla_date": getattr(pick_so, 'sla_date', False) if pick_so else False,
                })

            return {
                "dock": dock.name,
                "package_details": package_details,
                "has_ecommerce": len(ei_tags) > 0,
                "has_full": len(moves) > 0
            }
        except Exception as e:
            return {"error": str(e)}

    @http.route('/wmds/v2/engine/get/unassigned_ful_records', type='json', auth='user', methods=['POST'], csrf=True)
    def get_unassigned_ful_records(self, **kw):
        """Retorna batches y pickings validados (state == done) que no tienen BIN asignado y cuyo DFUL aún no se ha despachado"""
        try:
            records = []
            
            def check_dful_done(origins, pnames, pickings):
                # 1. Por enlaces de movimientos (move_dest_ids)
                dest_picks = pickings.move_ids.move_dest_ids.mapped('picking_id')
                related_dfuls = dest_picks.filtered(lambda p: 'Despacho' in (p.picking_type_id.name or '') and 'Ful' in (p.picking_type_id.name or ''))
                
                # 2. Por origen o nombre de PFUL
                if not related_dfuls:
                    subdomain = []
                    if origins:
                        subdomain.append(('origin', 'in', origins))
                    if pnames:
                        subdomain.append(('origin', 'in', pnames))
                    if subdomain:
                        domain = [
                            ('picking_type_id.name', 'ilike', 'Despacho'),
                            ('picking_type_id.name', 'ilike', 'Ful')
                        ]
                        if len(subdomain) > 1:
                            domain = ['|'] + domain + subdomain
                        else:
                            domain += subdomain
                        related_dfuls = request.env['stock.picking'].sudo().search(domain)
                
                # Si algún DFUL asociado ya está en 'done', significa que ya se fue / ya se procesó
                return any(d.state == 'done' for d in related_dfuls)

            # 1. Batches de fulfillment / mayoreo
            batches = request.env['stock.picking.batch'].sudo().search([
                ('state', '=', 'done'),
                ('picking_ids.picking_type_id.name', 'ilike', 'Pick'),
                ('picking_ids.picking_type_id.name', 'ilike', 'Ful')
            ], order='id desc', limit=100)

            for b in batches:
                moves = b.picking_ids.mapped('move_ids').filtered(lambda m: m.state == 'done')
                # Si tiene movimientos y ninguno está en bin, dock ni despachado
                if moves and not any(m.on_bin or m.on_dock or m.dispatched for m in moves):
                    origins = list(filter(None, set(b.picking_ids.mapped('origin'))))
                    pnames = b.picking_ids.mapped('name')
                    
                    # Si el DFUL ya se fue (state == done), no requiere BIN
                    if check_dful_done(origins, pnames, b.picking_ids):
                        continue

                    records.append({
                        "id": b.id,
                        "type": "batch",
                        "name": b.name,
                        "origin": origins[0] if origins else "N/A",
                        "total_items": int(sum(moves.mapped('quantity'))),
                        "total_moves": len(moves),
                        "picking_count": len(b.picking_ids),
                        "date": b.write_date.strftime('%Y-%m-%d %H:%M:%S') if b.write_date else ""
                    })

            # 2. Pickings individuales sin batch
            picks = request.env['stock.picking'].sudo().search([
                ('state', '=', 'done'),
                ('batch_id', '=', False),
                ('picking_type_id.name', 'ilike', 'Pick'),
                ('picking_type_id.name', 'ilike', 'Ful')
            ], order='id desc', limit=100)

            for p in picks:
                moves = p.move_ids.filtered(lambda m: m.state == 'done')
                if moves and not any(m.on_bin or m.on_dock or m.dispatched for m in moves):
                    origins = [p.origin] if p.origin else []
                    pnames = [p.name]
                    if check_dful_done(origins, pnames, p):
                        continue

                    records.append({
                        "id": p.id,
                        "type": "picking",
                        "name": p.name,
                        "origin": p.origin or "N/A",
                        "total_items": int(sum(moves.mapped('quantity'))),
                        "total_moves": len(moves),
                        "picking_count": 1,
                        "date": p.date_done.strftime('%Y-%m-%d %H:%M:%S') if p.date_done else (p.write_date.strftime('%Y-%m-%d %H:%M:%S') if p.write_date else "")
                    })

            # Ordenar por fecha descendente
            records.sort(key=lambda x: x.get('date', ''), reverse=True)
            return {"ok": True, "records": records}
        except Exception as e:
            _logger.error(f"Error in get_unassigned_ful_records: {e}")
            return {"ok": False, "error": str(e)}
