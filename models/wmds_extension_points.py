# -*- coding: utf-8 -*-
"""Puntos de extensión del núcleo WMDs.

Los complementos de WMDs (`wmds_<funcionalidad>`) heredan estos modelos y sobrescriben
estos métodos para engancharse al despacho y a la sesión de despacho sin tocar los
controladores del núcleo. Cada método devuelve aquí su valor neutro: sin complementos,
WMDs se comporta exactamente igual que sin ellos.

Al sobrescribir, combinar siempre con `super()` para no anular a otros complementos.
"""
from odoo import api, fields, models


class SaleOrderEIExtensionPoints(models.Model):
    _inherit = "sale.order.ei"

    def _wmds_dispatch_prefilter(self, operator=None):
        """Antes de las validaciones de `dispatch_packet` (solo despacho síncrono).

        :param operator: res.users del despachador (puede estar vacío).
        :return: (EI que siguen en el despacho, mensaje de error o False). Un error
            detiene el despacho y se devuelve tal cual al front.
        """
        return self, False

    def _wmds_dispatch_handle(self, operator=None):
        """Las EI que un complemento resuelve por su cuenta, fuera del flujo normal.

        Se llama en `dispatch_packet` y en la tarea en cola (`_execute_dispatch_package`).

        :return: dict con
            - ``consumed``: EI que el núcleo ya no debe procesar.
            - ``handled``: EI resueltas con éxito (el núcleo marca `dispatch_status`).
            - ``errors``: mensajes; en el despacho síncrono detienen el despacho,
              en la cola cuentan como errores de la tarea.
            - ``log``: líneas para el detalle de la tarea en cola.
        """
        empty = self.browse()
        return {'consumed': empty, 'handled': empty, 'errors': [], 'log': []}

    def _wmds_scan_extra_values(self):
        """Datos extra para la respuesta de `validate_attachment_guide` (una EI).

        :return: dict que se agrega a la respuesta.
        """
        return {}

    def _wmds_get_staging_info(self):
        """Devuelve estado de staging (bin/dock) de la EI. Sobrescrito por wmds_bin/wmds_dock."""
        self.ensure_one()
        return {
            'on_bin': False,
            'bin_id': False,
            'bin_name': False,
            'on_dock': False,
            'dock_id': False,
            'dock_name': False,
        }

    def _wmds_clear_staging(self, reason=False):
        """Limpia referencias de bin/dock en la EI (ej. al cancelar SO o despachar)."""
        return None


class StockMoveExtensionPoints(models.Model):
    _inherit = "stock.move"

    def _wmds_compute_logistics_state(self):
        """Calcula el estado logístico WMDS base; extendido por bin/dock/dispatch."""
        self.ensure_one()
        return 'dispatched' if getattr(self, 'dispatched', False) else 'in_stock'

    def _wmds_get_staging_info(self):
        """Devuelve estado de staging (bin/dock) del move."""
        self.ensure_one()
        return {
            'on_bin': False,
            'bin_id': False,
            'bin_name': False,
            'on_dock': False,
            'dock_id': False,
            'dock_name': False,
        }

    def _wmds_clear_staging(self):
        """Limpia referencias de bin/dock del move."""
        return None

    def _wmds_apply_dispatch_qty(self, qty):
        """Registra cantidad despachada (DFUL); extendido por wmds_dispatch/bin/dock."""
        for move in self:
            if qty >= (move.quantity or 0.0):
                move.dispatched = True
        return None


class SaleOrderExtensionPoints(models.Model):
    _inherit = "sale.order"

    def _wmds_dispatch_allows_cancelled(self):
        """True si esta SO cancelada puede pasar por `dispatch_packet` porque un
        complemento la resuelve (ver `_wmds_dispatch_handle`)."""
        self.ensure_one()
        return False

    def _wmds_release_staging_on_cancel(self):
        """Libera EIs/moves de BIN o DOCK al cancelar la SO. Sobrescrito por wmds_bin/wmds_dock."""
        return None


class WmdsFeatures(models.AbstractModel):
    _name = "wmds.features"
    _description = "Funcionalidades de complementos WMDs activas"

    def _wmds_features(self):
        """Funcionalidades que el front puede mostrar (`/wmds/v2/features`).

        Cada complemento agrega su clave: ``res = super()._wmds_features(); res['x'] = True``.
        También expone interruptores de configuración en `ir.config_parameter`.

        :return: dict {clave: True}. Una clave ausente = funcionalidad inactiva.
        """
        features = {}
        show_rackeo = self.env['ir.config_parameter'].sudo().get_param('wmds.show_rackeo_import')
        if show_rackeo and str(show_rackeo).lower() not in ('0', 'false', 'no'):
            features['rackeo_import'] = True
        return features
