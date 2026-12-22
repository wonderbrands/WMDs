# -*- coding: utf-8 -*-
from odoo import http, fields
from odoo.http import request
import traceback
import logging

logger = logging.getLogger(__name__)

class BarcodeController(http.Controller):

    def _get_record(self, res_id, res_model):
        return request.env[res_model].sudo().browse(int(res_id))

    def _check_status(self, record, operator_email):
        if not record.exists():
            return {"status": "error", "message": "La operación no existe."}
        if record.state == 'cancel':
            message = "Esta operación ha sido cancelada."
            if record._name == 'stock.picking.batch':
                message = "El BATCH completo ha sido cancelado."
            return {"status": "error", "message": message}
        
        # Check operator assignment
        assigned_operator = getattr(record, 'operator', False)
        if assigned_operator and assigned_operator.login != operator_email:
            message = "Esta operación ha sido reasignada a otro operador."
            if record._name == 'stock.picking.batch':
                message = "Este BATCH ha sido reasignado a otro operador."
            return {"status": "error", "message": message}
        
        return {"status": "ok"}

    def _get_line_demand(self, line):
        # Fallbacks: 1. reserved_uom_qty, 2. quantity (Odoo 18/19), 3. move_id.product_uom_qty
        val = getattr(line, 'reserved_uom_qty', 0.0) or 0.0
        if not val:
            val = getattr(line, 'quantity', 0.0) or 0.0
        if not val:
            val = getattr(line.move_id, 'product_uom_qty', 0.0) or 0.0
        return val

    @http.route('/wmds/v2/barcode/get_operation_data', type='json', auth='user', methods=['POST'], csrf=True)
    def get_operation_data(self, **kw):
        try:
            res_id = kw.get('res_id')
            res_model = kw.get('res_model', 'stock.picking')
            operator_email = kw.get('operator_email')

            record = self._get_record(res_id, res_model)
            status = self._check_status(record, operator_email)
            if status['status'] == 'error':
                return status

            # Identify PFUL/DFUL
            is_pful = False
            is_dful = False
            pickings = record if res_model == 'stock.picking' else record.picking_ids
            
            # Check picking type names
            type_names = pickings.mapped('picking_type_id.name')
            if any('Resurtido a Ful: Pick' in name for name in type_names if name):
                is_pful = True
            if any('Resurtido a Ful: Despacho' in name for name in type_names if name):
                is_dful = True

            lines_data = []
            # Filter lines to only include those from active pickings (not cancelled or draft)
            lines = record.move_line_ids.filtered(lambda l: l.picking_id.state not in ['cancel', 'draft'])

            for line in lines:
                # En Odoo 19, 'quantity' es el campo principal. 
                # La demanda suele estar en el move, pero en la línea usamos lo reservado o la cantidad total.
                qty_done = getattr(line, 'quantity', getattr(line, 'qty_done', 0.0))
                qty_reserved = self._get_line_demand(line)
                
                lines_data.append({
                    'id': line.id,
                    'product_id': line.product_id.id,
                    'product_name': line.product_id.display_name,
                    'sku': line.product_id.default_code,
                    'barcode': line.product_id.barcode,
                    'image_url': f'/web/image/product.product/{line.product_id.id}/image_128',
                    'qty_demand': qty_reserved or qty_done, 
                    'qty_reserved': qty_reserved,
                    'qty_done': qty_done,
                    'picked': getattr(line, 'wmds_picked_qty', 0.0),
                    'location_id': line.location_id.id,
                    'location_name': line.location_id.display_name,
                    'location_barcode': line.location_id.barcode,
                    'location_dest_id': line.location_dest_id.id,
                    'location_dest_name': line.location_dest_id.display_name,
                    'location_dest_barcode': line.location_dest_id.barcode,
                    'picking_id': line.picking_id.id,
                    'picking_name': line.picking_id.name,
                })

            # Get picking type options
            picking_type = record.picking_type_id if res_model == 'stock.picking' else pickings[0].picking_type_id if pickings else False
            
            # Use record.pick_type if available (for batches), otherwise infer
            pick_type = getattr(record, 'pick_type', False)
            if not pick_type and is_pful:
                pick_type = 'full'

            sla_level = getattr(record, 'sla_priority_level', 'normal') or 'normal'
            sla_label = getattr(record, 'sla_priority_label', '') or ''
            if res_model == 'stock.picking.batch' and not sla_label:
                first_p = record.picking_ids.filtered(lambda p: p.sla_priority_label)
                if first_p:
                    sla_level = first_p[0].sla_priority_level
                    sla_label = first_p[0].sla_priority_label

            return {
                "status": "ok",
                "id": record.id,
                "name": record.name,
                "res_model": res_model,
                "pick_type": pick_type,
                "is_pful": is_pful,
                "is_dful": is_dful,
                "sla_priority_level": sla_level,
                "sla_priority_label": sla_label,
                "lines": lines_data,
                "use_backorder": getattr(picking_type, 'barcode_allow_backorder', True),
                "restrict_scan_source_location": getattr(picking_type, 'restrict_scan_source_location', False),
                "restrict_scan_dest_location": getattr(picking_type, 'restrict_scan_dest_location', False),
            }

        except Exception as e:
            logger.error(traceback.format_exc())
            return {"status": "error", "message": str(e)}

    @http.route('/wmds/v2/barcode/process_scan', type='json', auth='user', methods=['POST'], csrf=True)
    def process_scan(self, **kw):
        try:
            res_id = kw.get('res_id')
            res_model = kw.get('res_model')
            operator_email = kw.get('operator_email')
            barcode = kw.get('barcode')
            location_barcode = kw.get('location_barcode')
            increment = kw.get('increment', 1)
            line_id = kw.get('line_id')

            record = self._get_record(res_id, res_model)
            status = self._check_status(record, operator_email)
            if status['status'] == 'error':
                return status

            # Logic to find the line and update 'picked'
            if line_id:
                line = request.env['stock.move.line'].sudo().browse(int(line_id))
            else:
                # Find lines matching barcode and location
                domain = [('product_id.barcode', '=', barcode)]
                if res_model == 'stock.picking':
                    domain.append(('picking_id', '=', record.id))
                else:
                    domain.append(('batch_id', '=', record.id))
                
                if location_barcode:
                    domain.append(('location_id.barcode', '=', location_barcode))
                
                lines = request.env['stock.move.line'].sudo().search(domain)
                
                if not lines:
                    return {"status": "error", "message": "Producto no encontrado en esta operación o ubicación incorrecta."}
                
                # Strategy: Prioritize the first incomplete line
                incomplete_line = lines.filtered(
                    lambda l: l.wmds_picked_qty < self._get_line_demand(l)
                )
                if incomplete_line:
                    line = incomplete_line[0]
                else:
                    # If all are complete, take the first one (validation below will handle the error)
                    line = lines[0]

            if not line.exists():
                return {"status": "error", "message": "Línea no encontrada."}

            # Merma restriction: Evitar que tome piezas de ubicaciones bloqueadas/
            picking = line.picking_id or (line.batch_id.picking_ids[0] if line.batch_id and line.batch_id.picking_ids else False)
            if picking and picking.picking_type_id and picking.picking_type_id.name == 'Merma':
                src_loc = line.location_id
                is_blocked = False
                if hasattr(src_loc, 'is_location_blocked') and src_loc.is_location_blocked():
                    is_blocked = True
                elif src_loc.complete_name and ('bloquead' in src_loc.complete_name.lower()):
                    is_blocked = True
                if is_blocked:
                    return {"status": "error", "message": "No se puede tomar piezas de una ubicación bloqueada."}

            extra_products = kw.get('extra_products', False)
            
            # Demand validation
            if not extra_products and increment > 0:
                line_demand = self._get_line_demand(line)
                if line.wmds_picked_qty + increment > line_demand:
                    source_loc = line.location_id.display_name
                    msg = f"Intento de escaneo excedido en {source_loc}: Producto {line.product_id.display_name}. Recogidos: {line.wmds_picked_qty}, Demanda: {line_demand}"
                    self._create_log(record, msg, res_model, operator_email)
                    return {"status": "error", "message": "has recogido la cantidad necesaria del SKU para este pedido, no se acpetara en esta operacion "}

            # Update picked
            action_desc = "escaneó" if not kw.get('increment') else ("incrementó" if increment > 0 else "decrementó")
            line.with_context(
                wmds_operator_email=operator_email,
                wmds_action_desc=action_desc,
                wmds_increment=increment
            ).write({'wmds_picked_qty': line.wmds_picked_qty + increment})
            
            return {
                "status": "ok",
                "line_id": line.id,
                "new_picked": line.wmds_picked_qty
            }

        except Exception as e:
            logger.error(traceback.format_exc())
            return {"status": "error", "message": str(e)}

    def _create_log(self, record, message, res_model, operator_email=None):
        try:
            user = False
            if operator_email:
                if not hasattr(request, '_operator_users_cache'):
                    request._operator_users_cache = {}
                email_key = operator_email.strip().lower()
                if email_key in request._operator_users_cache:
                    user = request._operator_users_cache[email_key]
                else:
                    user = request.env['res.users'].sudo().search([('login', '=ilike', email_key)], limit=1)
                    request._operator_users_cache[email_key] = user
            
            if not user:
                user = request.env.user

            log_vals = {
                'log': message,
                'user': user.id,
            }
            if res_model == 'stock.picking':
                log_vals['pick'] = record.id
            elif res_model == 'stock.picking.batch':
                log_vals['batch_pick'] = record.id

            request.env['wmds.log'].sudo().create(log_vals)
        except Exception as e:
            logger.error(f"Error creating log: {str(e)}")

    @http.route('/wmds/v2/barcode/log_task_start', type='json', auth='user', methods=['POST'], csrf=True)
    def log_task_start(self, **kw):
        try:
            res_id = kw.get('res_id')
            res_model = kw.get('res_model')
            operator_email = kw.get('operator_email')
            task_title = kw.get('task_title')

            record = None
            if res_id and res_model:
                record = self._get_record(res_id, res_model)
            
            msg = f"Operador inició tarea: {task_title}"
            if record:
                msg += f" ({record.name})"
            
            self._create_log(record, msg, res_model, operator_email)
            return {"status": "ok"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    @http.route('/wmds/v2/barcode/process_dest_location_scan', type='json', auth='user', methods=['POST'], csrf=True)
    def process_dest_location_scan(self, **kw):
        try:
            line_id = kw.get('line_id')
            barcode = kw.get('barcode')
            operator_email = kw.get('operator_email')
            check_empty = kw.get('check_empty', False)

            line = request.env['stock.move.line'].sudo().browse(int(line_id))
            if not line.exists():
                return {"status": "error", "message": "Línea no encontrada."}

            picking = line.picking_id or (line.batch_id.picking_ids[:1] if line.batch_id else False)
            if line.state == 'cancel' or (picking and picking.state == 'cancel'):
                return {
                    "status": "error",
                    "message": "No se puede cambiar la ubicación destino: la operación ya fue cancelada."
                }
            if line.state == 'done' or (picking and picking.state == 'done'):
                return {
                    "status": "error",
                    "message": "No se puede cambiar la ubicación destino: la operación ya fue validada."
                }

            # Find the scanned location
            scanned_location = request.env['stock.location'].sudo().search([
                ('barcode', '=', barcode)
            ], limit=1)

            if not scanned_location:
                return {"status": "error", "message": "Ubicación no encontrada."}

            if check_empty:
                # Si la ubicación termina en N1, se puede rackear pero el SKU debe ser el mismo que contiene
                is_n1 = scanned_location.name and scanned_location.name.upper().endswith('N1')
                if not is_n1:
                    # 1. Verificar la ubicación escaneada
                    quants = request.env['stock.quant'].sudo().search([
                        ('location_id', '=', scanned_location.id),
                        ('quantity', '>', 0)
                    ], limit=1)
                    if quants:
                        return {"status": "error", "message": f"La ubicación {scanned_location.display_name} ya contiene productos. Elija una vacía."}
                    
                    # 2. Verificar la ubicación análoga (Stock <-> Cuarentena)
                    dest_name = scanned_location.complete_name
                    analog_name = False
                    if 'Stock' in dest_name:
                        analog_name = dest_name.replace('Stock/Almacenaje', 'Cuarentena').replace('Stock', 'Cuarentena')
                    elif 'Cuarentena' in dest_name:
                        analog_name = dest_name.replace('Cuarentena', 'Stock/Almacenaje')
                    
                    if analog_name and analog_name != dest_name:
                        analog_loc = request.env['stock.location'].sudo().search([('complete_name', '=', analog_name)], limit=1)
                        if analog_loc:
                            analog_quants = request.env['stock.quant'].sudo().search([
                                ('location_id', '=', analog_loc.id),
                                ('quantity', '>', 0)
                            ], limit=1)
                            if analog_quants:
                                return {
                                    "status": "error", 
                                    "message": f"La ubicación escaneada está vacía, pero su análoga '{analog_loc.display_name}' tiene stock. Ambas deben estar vacías para rackear aquí."
                                }
                else:
                    # Es nivel 1 (termina en N1)
                    # Si no está vacía, el SKU a rackear debe ser el mismo que contiene
                    quants = request.env['stock.quant'].sudo().search([
                        ('location_id', '=', scanned_location.id),
                        ('quantity', '>', 0)
                    ])
                    if quants:
                        existing_product_ids = quants.mapped('product_id.id')
                        if line.product_id.id not in existing_product_ids:
                            return {
                                "status": "error",
                                "message": "El SKU a rackear debe ser el mismo que ya contiene la ubicación."
                            }

            original_dest = line.location_dest_id
            # Hierarchy check: Accept any valid location as requested
            is_valid = True 
            vobo_message = ""

            # Lógica de Merma y Cancelaciones
            picking = line.picking_id or (line.batch_id.picking_ids[0] if line.batch_id and line.batch_id.picking_ids else False)
            p_type_name = picking.picking_type_id.name if picking and picking.picking_type_id else ''
            logger.info(f"Operation Check: picking={picking.name if picking else 'None'}, picking_type={p_type_name}, origin={picking.origin if picking else 'None'}")
            
            if p_type_name == 'Merma':
                dest_complete = scanned_location.complete_name or ''
                if not ('WH/Merma' in dest_complete or 'Merma' in dest_complete):
                    return {"status": "error", "message": "La ubicación final de Merma siempre debe pertenecer a WH/Merma/."}

            elif 'Cancelac' in p_type_name:
                is_ful = False
                type_names = (line.picking_id.mapped('picking_type_id.name') if line.picking_id else line.batch_id.picking_ids.mapped('picking_type_id.name')) or []
                if any('Resurtido' in name for name in type_names if name):
                    is_ful = True
                if picking and hasattr(picking, 'sale_id') and picking.sale_id and getattr(picking.sale_id, 'data_is_fulfillment', False):
                    is_ful = True
                
                target_dest_name = 'WH/Stock/Guarderia_Cancelados_Ful' if is_ful else 'WH/Stock/Guarderia_Cancelados'
                target_loc = request.env['stock.location'].sudo().search([('complete_name', '=', target_dest_name)], limit=1)
                if not target_loc:
                    short_name = 'Guarderia_Cancelados_Ful' if is_ful else 'Guarderia_Cancelados'
                    target_loc = request.env['stock.location'].sudo().search([('name', '=', short_name)], limit=1)
                
                if target_loc:
                    scanned_location = target_loc
                    vobo_message = f"Traslado automático a {target_loc.display_name}."

            if picking and p_type_name in ('Rackeo', 'Rackeos'):
                # Intentar encontrar la PO. A veces el origin tiene prefijos o múltiples referencias.
                origin = picking.origin or ''
                # Buscar cualquier secuencia que parezca una PO (típicamente empieza con P o PO)
                clean_origin = origin
                
                # Intentar búsqueda exacta primero
                po = request.env['purchase.order'].sudo().search([('name', '=', clean_origin)], limit=1)
                
                
                if po:
                    dest_name = scanned_location.complete_name
                    logger.info(f"COMEX Check: dest_name='{dest_name}', check_commertial={po.check_commertial}")
                    if not po.check_commertial:
                        vobo_message = "La compra NO tiene visto bueno COMEX. "
                        if 'Stock/Almacenaje' in dest_name or 'Stock/A_Pickable' in dest_name:
                            new_dest_name = dest_name.replace('Stock/Almacenaje', 'Cuarentena') if 'Stock/Almacenaje' in dest_name else dest_name.replace('Stock/A_Pickable', 'Cuarentena')
                            quarantine_loc = request.env['stock.location'].sudo().search([('complete_name', '=', new_dest_name)], limit=1)
                            if quarantine_loc:
                                scanned_location = quarantine_loc
                                vobo_message += "Redirigiendo a CUARENTENA."
                            else:
                                vobo_message += "Ubicación destino forzada a CUARENTENA (ubicación equivalente no encontrada)."
                    else:
                        vobo_message = "La compra TIENE visto bueno COMEX. "
                        if 'Cuarentena' in dest_name:
                            if dest_name.endswith('N1'): 
                                new_dest_name = dest_name.replace('Cuarentena', 'Stock/A_Pickable')
                            else:
                                new_dest_name = dest_name.replace('Cuarentena', 'Stock/Almacenaje')
                            logger.info(f"COMEX Check: Attempting redirect to '{new_dest_name}'")
                            storage_loc = request.env['stock.location'].sudo().search([('complete_name', '=', new_dest_name)], limit=1)
                            if storage_loc:
                                scanned_location = storage_loc
                                vobo_message += "Redirigiendo a ubicación ESTÁNDAR."
                            else:
                                vobo_message += "Manteniendo ubicación de Cuarentena (equivalente de almacenaje no encontrado)."
                        else:
                            vobo_message += "Ubicación ESTÁNDAR aceptada."
                    
                    logger.info(f"COMEX Check: Final location ID={scanned_location.id}, name={scanned_location.complete_name}")
                else:
                    logger.info(f"COMEX Check: PO not found for origin '{clean_origin}'")

            if is_valid:
                old_dest_name = original_dest.display_name
                line.with_context(wmds_location_change_by_scan=True).write({'location_dest_id': scanned_location.id})
                
                # Sincronizar también el move_id
                if line.move_id:
                    line.move_id.with_context(wmds_location_change_by_scan=True).write({'location_dest_id': scanned_location.id})
                
                msg = f"Ubicación de destino cambiada para {line.product_id.display_name}: de {old_dest_name} a {scanned_location.display_name} (Cambio manual por escaneo)"
                if vobo_message:
                    msg += f" - COMEX: {vobo_message}"
                
                self._create_log(line.picking_id or line.batch_id, msg, 'stock.picking' if line.picking_id else 'stock.picking.batch', operator_email)
                
                return {
                    "status": "ok", 
                    "new_location_name": scanned_location.display_name,
                    "new_location_id": scanned_location.id,
                    "vobo_message": vobo_message
                }
            else:
                return {"status": "error", "message": f"La ubicación {scanned_location.display_name} no es válida. Debe ser {original_dest.display_name} o una de sus hijas."}

        except Exception as e:
            request.env.cr.rollback()
            logger.error(traceback.format_exc())
            return {"status": "error", "message": str(e)}

    @http.route('/wmds/v2/barcode/check_locations_have_stock', type='json', auth='user', methods=['POST'], csrf=True)
    def check_locations_have_stock(self, **kw):
        try:
            res_id = kw.get('res_id')
            res_model = kw.get('res_model')
            location_ids = kw.get('location_ids', [])
            
            if res_id and res_model:
                record = self._get_record(res_id, res_model)
                # Obtenemos las líneas que tienen picks realizados
                lines = record.move_line_ids.filtered(lambda l: l.wmds_picked_qty > 0)
                location_ids = list(set(location_ids + lines.mapped('location_dest_id').ids))
            
            if not location_ids:
                return {"status": "ok", "has_stock": False, "locations": []}
            
            quants = request.env['stock.quant'].sudo().search([
                ('location_id', 'in', [int(id) for id in location_ids]),
                ('quantity', '>', 0)
            ])
            
            locations_with_stock = list(set(quants.mapped('location_id.display_name')))
            
            return {
                "status": "ok",
                "has_stock": bool(locations_with_stock),
                "locations": locations_with_stock
            }
        except Exception as e:
            logger.error(traceback.format_exc())
            return {"status": "error", "message": str(e)}

    @http.route('/wmds/v2/barcode/validate_operation', type='json', auth='user', methods=['POST'], csrf=True)
    def validate_operation(self, **kw):
        def _mem():
            try:
                with open('/proc/self/status') as f:
                    for line in f:
                        if line.startswith('VmRSS:'):
                            return line.strip()
            except Exception:
                pass
            return "VmRSS: unknown"

        logger.info(f"WMDS_DEBUG: Starting validate_operation. {_mem()}")
        try:
            res_id = kw.get('res_id')
            res_model = kw.get('res_model')
            operator_email = kw.get('operator_email')
            logger.info(f"WMDS_DEBUG: Received params -> res_id={res_id}, res_model={res_model}, operator_email={operator_email}")

            logger.info("WMDS_DEBUG: Fetching record and checking status...")
            record = self._get_record(res_id, res_model)
            status = self._check_status(record, operator_email)
            if status['status'] == 'error':
                logger.info(f"WMDS_DEBUG: Status check failed: {status}")
                return status

            # Identify if it is DFUL or PFUL
            pickings = record if res_model == 'stock.picking' else record.picking_ids
            logger.info(f"WMDS_DEBUG: Associated pickings count: {len(pickings)}. {_mem()}")

            # Handle unstarted pickings in a batch: remove them from the batch
            excluded_names = []
            if res_model == 'stock.picking.batch':
                logger.info("WMDS_DEBUG: Processing batch unstarted pickings exclusion...")
                for picking in list(pickings):
                    # A picking is unstarted if ALL its lines have wmds_picked_qty == 0
                    if all(l.wmds_picked_qty == 0 for l in picking.move_line_ids):
                        excluded_names.append(picking.name)
                        logger.info(f"Removing unstarted picking {picking.name} from batch {record.name}")
                        # Log on the picking itself
                        self._create_log(picking, f"Transferencia removida del lote {record.name} durante la validación por falta de recolección.", 'stock.picking', operator_email)
                        picking.sudo().write({'batch_id': False})
                
                # Refresh pickings list after removals
                pickings = record.picking_ids
                logger.info(f"WMDS_DEBUG: Remaining pickings in batch count: {len(pickings)}. Excluded: {excluded_names}. {_mem()}")
                if not pickings:
                     logger.info("WMDS_DEBUG: Error - No pickings left in the batch after exclusion.")
                     return {"status": "error", "message": "No quedan pedidos en el plan de pickeo tras remover los no iniciados."}

            validated_names = pickings.mapped('name')
            type_names = pickings.mapped('picking_type_id.name')
            is_dful = any('Resurtido a Ful: Despacho' in name for name in type_names if name)
            is_pful = any('Resurtido a Ful: Pick' in name for name in type_names if name)

            logger.info(f"Validating {res_model} {record.name}. is_dful: {is_dful}, is_pful: {is_pful}. {_mem()}")

            # 1. Proactive stock check (to avoid negative stock bug)
            stock_check = {}
            logger.info("WMDS_DEBUG: Performing proactive stock check...")
            for line in record.move_line_ids:
                if line.wmds_picked_qty <= 0: continue
                key = (line.product_id.id, line.location_id.id)
                stock_check[key] = stock_check.get(key, 0.0) + line.wmds_picked_qty
            
            if stock_check:
                logger.info(f"WMDS_DEBUG: Stock check contains {len(stock_check)} items. Loading products and locations...")
                product_ids = list(set(k[0] for k in stock_check.keys()))
                location_ids = list(set(k[1] for k in stock_check.keys()))
                
                # Prefetch records and fields to cache
                products = request.env['product.product'].sudo().browse(product_ids)
                locations = request.env['stock.location'].sudo().browse(location_ids)
                products.mapped('categ_id.allow_negative_stock')
                locations.mapped('allow_negative_stock')
                
                product_map = {p.id: p for p in products}
                location_map = {l.id: l for l in locations}
                
                # Single batch query to stock.quant
                logger.info("WMDS_DEBUG: Querying stock quants...")
                quants = request.env['stock.quant'].sudo().search([
                    ('product_id', 'in', product_ids),
                    ('location_id', 'in', location_ids)
                ])
                quant_stock = {}
                for quant in quants:
                    q_key = (quant.product_id.id, quant.location_id.id)
                    quant_stock[q_key] = quant_stock.get(q_key, 0.0) + quant.quantity
                
                logger.info(f"WMDS_DEBUG: Comparing stock requirements. {_mem()}")
                for (prod_id, loc_id), qty_needed in stock_check.items():
                    product = product_map.get(prod_id)
                    location = location_map.get(loc_id)
                    if not product or not location:
                        continue
                    disallowed_by_product = not product.allow_negative_stock and not product.categ_id.allow_negative_stock
                    disallowed_by_location = not location.allow_negative_stock
                    
                    if product.is_storable and location.usage in ['internal', 'transit'] and disallowed_by_product and disallowed_by_location:
                        available = quant_stock.get((prod_id, loc_id), 0.0)
                        if qty_needed > available:
                             logger.info(f"WMDS_DEBUG: Error - Insufficient stock for product {product.display_name} in {location.display_name}. Available: {available}, Required: {qty_needed}")
                             return {
                                "status": "error", 
                                "message": f"Stock insuficiente en {location.display_name} para {product.display_name}. Disponible: {available}, Requerido: {qty_needed}. No se puede validar para evitar saldos negativos."
                            }

            # 2. Call Odoo's native validation
            res = None
            try:
                # Synchronize 'picked' to 'quantity' (qty_done) inside the try block
                processed_lines_info = []
                updates = {}
                logger.info(f"WMDS_DEBUG: Preparing update operations for {len(record.move_line_ids)} move lines. {_mem()}")
                for line in record.move_line_ids:
                    target_qty = line.wmds_picked_qty
                    target_picked = True if target_qty > 0 else line.picked
                    if target_qty > 0:
                        processed_lines_info.append({
                            'move_id': line.move_id.id,
                            'qty': target_qty
                        })
                    
                    # Only schedule update if values are changing
                    if line.quantity != target_qty or line.picked != target_picked:
                        key = (target_qty, target_picked)
                        if key not in updates:
                            updates[key] = []
                        updates[key].append(line.id)
                
                # Perform batch writes to database
                logger.info(f"WMDS_DEBUG: Writing quantities updates (groups count: {len(updates)}). {_mem()}")
                for (qty, picked), line_ids in updates.items():
                    logger.info(f"WMDS_DEBUG: Updating chunk of {len(line_ids)} lines with qty={qty}, picked={picked}...")
                    chunk_lines = request.env['stock.move.line'].sudo().browse(line_ids)
                    chunk_lines.write({
                        'quantity': qty,
                        'picked': picked
                    })

                logger.info(f"WMDS_DEBUG: Calling Odoo native validation... res_model: {res_model}. {_mem()}")
                if res_model == 'stock.picking':
                    res = record.with_context(skip_blocking_check=True).button_validate()
                else:
                    res = record.with_context(skip_blocking_check=True).action_done()
                logger.info(f"WMDS_DEBUG: Native validation completed. Result: {res}. {_mem()}")
            except Exception as odoo_e:
                request.env.cr.rollback()
                logger.error(f"WMDS_DEBUG: Odoo Validation Exception caught! Memory: {_mem()}\n{traceback.format_exc()}")
                return {"status": "error", "message": f"Error de Odoo: {str(odoo_e)}"}

            # Logistics Update for DFUL: mark origin moves as dispatched
            if is_dful:
                logger.info(f"WMDS_DEBUG: Starting DFUL logistics update... {_mem()}")
                move_ids = [info['move_id'] for info in processed_lines_info]
                moves = request.env['stock.move'].sudo().browse(move_ids)
                # Prefetch move_orig_ids relations
                all_orig_moves = moves.mapped('move_orig_ids')
                all_orig_moves.mapped('picking_id')
                all_orig_moves.mapped('batch_id')
                all_orig_moves.mapped('product_id')
                
                move_qtys = {}
                for info in processed_lines_info:
                    move_qtys[info['move_id']] = move_qtys.get(info['move_id'], 0.0) + info['qty']
                
                logger.info(f"WMDS_DEBUG: Updating {len(moves)} moves and dispatch details...")
                for move in moves:
                    qty = move_qtys.get(move.id, 0.0)
                    if qty <= 0:
                        continue
                    for orig in move.move_orig_ids:
                        if not orig.exists():
                            continue
                        new_qty_dispatched = (orig.qty_dispatched or 0.0) + qty
                        orig.write({
                            'qty_dispatched': new_qty_dispatched,
                            'dispatched': True if new_qty_dispatched >= (orig.quantity or 0.0) else False,
                            'on_bin': False if new_qty_dispatched >= (orig.quantity or 0.0) else orig.on_bin,
                            'on_dock': False if new_qty_dispatched >= (orig.quantity or 0.0) else orig.on_dock,
                        })
                        
                        target_log = orig.picking_id or orig.batch_id
                        if target_log:
                            self._create_log(target_log, 
                                             f"Producto {orig.product_id.display_name} despachado (DFUL). Cantidad: {qty}", 
                                             'stock.picking' if orig.picking_id else 'stock.picking.batch', 
                                             operator_email)
                logger.info(f"WMDS_DEBUG: DFUL logistics update finished. {_mem()}")

            # If Odoo returns a wizard (like backorder confirmation)
            if isinstance(res, dict) and res.get('res_model') == 'stock.backorder.confirmation':
                logger.info(f"WMDS_DEBUG: Handling backorder confirmation wizard... {_mem()}")
                pickings_to_backorder = record if res_model == 'stock.picking' else record.picking_ids
                wizard_ctx = dict(res.get('context', {}))
                wizard_ctx['skip_blocking_check'] = True
                wizard = request.env['stock.backorder.confirmation'].with_context(wizard_ctx).sudo().create({
                    'pick_ids': [(4, p.id) for p in pickings_to_backorder]
                })
                wizard.with_context(skip_blocking_check=True).process()
                logger.info(f"WMDS_DEBUG: Backorder wizard processed. {_mem()}")

            # Create summary log for the operation
            logger.info("WMDS_DEBUG: Logging validation summary...")
            if res_model == 'stock.picking.batch':
                summary_parts = []
                if validated_names:
                    summary_parts.append(f"Pedidos validados: {', '.join(validated_names)}")
                if excluded_names:
                    summary_parts.append(f"Excluidos (no iniciados): {', '.join(excluded_names)}")
                summary = " | ".join(summary_parts)
                self._create_log(record, summary, res_model, operator_email)
            else:
                self._create_log(record, f"Transferencia {record.name} validada con éxito.", res_model, operator_email)

            logger.info(f"WMDS_DEBUG: Finished validate_operation successfully. {_mem()}")
            return {
                "status": "ok", 
                "message": "Validación exitosa.",
                "pick_type": getattr(record, 'pick_type', False),
                "res_model": res_model,
                "is_pful": is_pful,
                "is_dful": is_dful
            }
        except Exception as e:
            request.env.cr.rollback()
            logger.error(f"WMDS_DEBUG: Exception caught in main block! Memory: {_mem()}\n{traceback.format_exc()}")
            return {"status": "error", "message": str(e)}
