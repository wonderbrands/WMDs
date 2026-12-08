# -*- coding: utf-8 -*-
from odoo import models, fields, api, SUPERUSER_ID
from odoo.exceptions import UserError
import json
import logging
import re
import traceback
from collections import deque

_logger = logging.getLogger(__name__)

class WmdsQueuedTasks(models.Model):
    _name = 'wmds.queued_tasks'
    _description = 'WMDs Queued Tasks'
    _order = 'id desc'

    # Solo los despachos se encolan. move_to_bin/move_to_dock se conservan para el
    # historial y para vaciar tareas creadas antes de que esos traslados pasaran a
    # ejecutarse al momento (ver bin_dock_operations.py).
    task_type = fields.Selection([
        ('move_to_bin', 'Move to Bin (legacy)'),
        ('move_to_dock', 'Move to Dock (legacy)'),
        ('dispatch_package', 'Dispatch Package')
    ], string='Task Type', required=True)

    params = fields.Text(string='Parameters', required=True)
    operator_login = fields.Char(string='Operator Login', required=True)
    date_created = fields.Datetime(string='Date Created', default=fields.Datetime.now, required=True)
    date_processed = fields.Datetime(string='Date Processed')
    status = fields.Selection([
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('completed_with_errors', 'Completed with Errors'),
        ('failed', 'Failed')
    ], string='Status', default='pending', required=True, index=True)
    error_message = fields.Text(string='Error Message')
    info_message = fields.Text(string='Info Log')

    def action_retry(self):
        """Retries the queued task"""
        self.ensure_one()
        self.write({
            'status': 'pending',
            'error_message': False,
            'info_message': False,
            'date_processed': False
        })
        # Process asynchronously immediately
        self._trigger_async_process()
        return True

    def action_stop(self):
        """Manually stops a running or pending queued task by setting it to completed_with_errors"""
        self.ensure_one()
        if self.status in ('running', 'pending'):
            self.write({
                'status': 'completed_with_errors',
                'error_message': 'Detenido manualmente por el operador.',
                'date_processed': fields.Datetime.now()
            })
        return True

    def action_retry_all_failed(self):
        """Retries all failed or completed_with_errors tasks"""
        tasks_to_retry = self.search([('status', 'in', ['failed', 'completed_with_errors'])])
        if tasks_to_retry:
            tasks_to_retry.write({
                'status': 'pending',
                'error_message': False,
                'info_message': False,
                'date_processed': False
            })
            tasks_to_retry[0]._trigger_async_process()
        return True

    def action_stop_all_running(self):
        """Stops all running or pending tasks"""
        tasks_to_stop = self.search([('status', 'in', ['running', 'pending'])])
        if tasks_to_stop:
            tasks_to_stop.write({
                'status': 'completed_with_errors',
                'error_message': 'Detenido manualmente por el operador.',
                'date_processed': fields.Datetime.now()
            })
        return True

    @api.model
    def _normalize_barcode(self, raw):
        """Normaliza códigos de barras escaneados corrigiendo anomalías conocidas:
        - Invertidos por buffer de escáner (terminan en OS, ej: 1/68849301OS -> SO10394886/1)
        - Falta de prefijo S inicial (ej: O10390927/1 -> SO10390927/1)
        - Letra espuria al final por rebote de tecla (ej: SO10386370/1Q -> SO10386370/1)
        """
        if not raw or not isinstance(raw, str):
            return raw
        val = raw.strip()
        if val.endswith('OS'):
            val = val[::-1]
        elif val.startswith('O10') and '/' in val:
            val = 'S' + val
        m = re.match(r'^(SO\d+/\d+)[A-Za-z]$', val)
        if m:
            val = m.group(1)
        return val

    def _trigger_async_process(self):
        """Schedules the queue processor to run ASAP in the cron worker.

        Antes esto lanzaba un threading.Thread DENTRO del worker HTTP, de modo que
        el despacho pesado corría en el espacio de memoria de ese worker y su RSS
        contaba contra el límite de memoria por worker de Odoo.sh (limit_memory_hard),
        provocando que el worker fuera terminado con SIGKILL (signal 9) en lotes grandes.

        En su lugar, disparamos el cron dedicado (_trigger), que ejecuta el mismo
        procesador '_process_tasks_thread' en el worker de cron —con su propio ciclo de
        vida y presupuesto de memoria—. El cron ya corre cada minuto como respaldo; este
        disparo hace que arranque de inmediato en la siguiente pasada del cron.
        """
        self.env.ref('wmds.ir_cron_process_wmds_queued_tasks').sudo()._trigger()

    @classmethod
    def _process_tasks_thread(cls, registry, dbname):
        with registry.cursor() as cr:
            # Try to acquire advisory lock. If another thread is already processing the queue, exit immediately.
            cr.execute("SELECT pg_try_advisory_lock(847192847)")
            if not cr.fetchone()[0]:
                _logger.info("Another queue processor thread is already running. Exiting.")
                return

            try:
                env = api.Environment(cr, SUPERUSER_ID, {})

                # Acquiring the lock guarantees no other processor is alive.
                # Any task still in 'running' is an orphan from a dead thread — reset it so
                # the queue below picks it up and retries. _execute_dispatch_package skips
                # already-dispatched packages, making the retry fully idempotent.
                orphaned = env['wmds.queued_tasks'].search([('status', '=', 'running')])
                if orphaned:
                    _logger.warning(
                        "wmds.queued_tasks: %d tarea(s) huérfana(s) en estado 'running' detectadas. "
                        "Reiniciando a 'pending' para reintento automático.",
                        len(orphaned)
                    )
                    for task in orphaned:
                        task.write({
                            'status': 'pending',
                            'info_message': (task.info_message or '') +
                                '\n\n[AUTO-RECOVERY] Hilo de proceso anterior terminó de forma inesperada. '
                                'Tarea reiniciada automáticamente; los paquetes ya despachados serán omitidos.',
                        })
                    cr.commit()

                # Find any pending tasks (includes tasks just recovered above)
                pending_tasks = env['wmds.queued_tasks'].search([('status', '=', 'pending')], order='id asc')
                for task in pending_tasks:
                    task._process_task()
            finally:
                cr.execute("SELECT pg_advisory_unlock(847192847)")

    def _process_task(self):
        self.ensure_one()
        if self.status != 'pending':
            return
        
        self.write({'status': 'running'})
        self.env.cr.commit() # Commit running state so other workers see it

        try:
            params = json.loads(self.params)
            if self.task_type in ('move_to_bin', 'move_to_dock'):
                self._execute_legacy_bin_dock(params)
                self.write({
                    'status': 'completed',
                    'date_processed': fields.Datetime.now(),
                    'error_message': False,
                    'info_message': "Traslado completado con éxito."
                })
            elif self.task_type == 'dispatch_package':
                has_errors, error_summary = self._execute_dispatch_package(params)
                if has_errors:
                    self.write({
                        'status': 'completed_with_errors',
                        'date_processed': fields.Datetime.now(),
                        'error_message': error_summary
                    })
                else:
                    self.write({
                        'status': 'completed',
                        'date_processed': fields.Datetime.now(),
                        'error_message': False
                    })
        except Exception as e:
            self.env.cr.rollback()
            error_text = f"{str(e)}\n{traceback.format_exc()}"
            _logger.error(f"Error executing queued task {self.id}: {error_text}")
            self.write({
                'status': 'failed',
                'date_processed': fields.Datetime.now(),
                'error_message': error_text
            })
        finally:
            self.env.cr.commit()

    def _execute_legacy_bin_dock(self, params):
        """Vacía tareas move_to_bin/move_to_dock encoladas antes de que estos traslados
        pasaran a ejecutarse al momento. Ya no se crean tareas nuevas de estos tipos."""
        bin_storage = self.env["bin.storage"].sudo().search([('name', '=', params.get("bin"))], limit=1)
        if not bin_storage:
            raise UserError(f"Bin {params.get('bin')} no encontrado")
        if self.task_type == 'move_to_bin':
            bin_storage._wmds_move_to_bin(
                params.get("operator"),
                orders=params.get("orders"),
                batch_id=params.get("batch_id"),
                pick_id=params.get("pick_id"),
                carrier_id=params.get("carrier_id"),
            )
        else:
            dock_storage = self.env["dock.storage"].sudo().search([('name', '=', params.get("dock"))], limit=1)
            if not dock_storage:
                raise UserError("Bin o Dock no existe")
            bin_storage._wmds_move_to_dock(dock_storage, params.get("operator"), params.get("selected_packages", []))

    def _update_progress(self, progress_msg):
        self.write({
            'status': 'running',
            'info_message': progress_msg
        })
        self.env.cr.commit()

    def _execute_dispatch_package(self, params):
        """Punto de extensión: implementado por wmds_dispatch."""
        return True, "El módulo wmds_dispatch no está instalado."

    @api.model
    def cleanup_old_tasks(self):
        """Deletes queued tasks older than 15 days."""
        from datetime import datetime, timedelta
        limit_date = datetime.now() - timedelta(days=15)
        old_tasks = self.search([
            ('date_created', '<', limit_date),
            ('status', 'in', ['completed', 'completed_with_errors'])
        ])
        _logger.info(f"Removing {len(old_tasks)} queued tasks older than 15 days")
        old_tasks.unlink()
