-- Migración de propiedad en ir_model_data para separación modular de WMDs
-- Script idempotente: puede ejecutarse múltiples veces sin efectos adversos.

-- ============================================================================
-- F3: wmds -> wmds_bin
-- ============================================================================
UPDATE ir_model_data
SET module = 'wmds_bin'
WHERE module = 'wmds'
  AND (
    name IN (
      'model_bin_storage',
      'model_bin_log',
      'access_bin_storage_manager',
      'access_bin_log_manager',
      'action_bin_storage',
      'action_bin_log',
      'bin_menu',
      'bin_storage_location_menu',
      'bin_log_submenu',
      'view_bin_storage_list',
      'view_bin_storage_form',
      'view_bin_log_form',
      'field_log_line__bin_log_id',
      'field_sale_order_ei__on_bin',
      'field_sale_order_ei__bin_id',
      'field_stock_move__on_bin',
      'field_stock_move__bin_id',
      'field_stock_picking__bin_id',
      'field_stock_picking_batch__bin_id',
      'selection__bin_storage__state__available',
      'selection__bin_storage__state__blocked'
    )
    OR name LIKE 'field_bin_storage__%'
    OR name LIKE 'field_bin_log__%'
  );

-- ============================================================================
-- F4: wmds -> wmds_dock
-- ============================================================================
UPDATE ir_model_data
SET module = 'wmds_dock'
WHERE module = 'wmds'
  AND (
    name IN (
      'model_dock_storage',
      'model_dock_log',
      'access_dock_storage_manager',
      'access_dock_log_manager',
      'action_dock_storage',
      'action_dock_log',
      'dock_menu',
      'dock_storage_location_menu',
      'dock_log_submenu',
      'view_dock_storage_list',
      'view_dock_storage_form',
      'field_log_line__dock_log_id',
      'field_sale_order_ei__on_dock',
      'field_sale_order_ei__dock_id',
      'field_stock_move__on_dock',
      'field_stock_move__dock_id',
      'selection__dock_storage__state__available',
      'selection__dock_storage__state__blocked'
    )
    OR name LIKE 'field_dock_storage__%'
    OR name LIKE 'field_dock_log__%'
  );

-- ============================================================================
-- F5: wmds -> wmds_dispatch
-- ============================================================================
UPDATE ir_model_data
SET module = 'wmds_dispatch'
WHERE module = 'wmds'
  AND (
    name IN (
      'model_wmds_dispatch_session',
      'model_wmds_dispatch_session_line',
      'model_wmds_dispatch_sheet',
      'access_wmds_dispatch_session_user',
      'access_wmds_dispatch_session_line_user',
      'access_wmds_dispatch_sheet',
      'action_dispatch_sheet',
      'action_report_dispatch_sheet',
      'dispatch_sheet_menu',
      'view_dispatch_sheet_list',
      'view_dispatch_sheet_form',
      'report_dispatch_sheet',
      'report_dispatch_sheet_document',
      'field_stock_move__qty_dispatched',
      'field_stock_move__qty_remaining',
      'selection__wmds_dispatch_session__state__active',
      'selection__wmds_dispatch_session__state__cancelled',
      'selection__wmds_dispatch_session__state__completed'
    )
    OR name LIKE 'field_wmds_dispatch_session__%'
    OR name LIKE 'field_wmds_dispatch_session_line__%'
    OR name LIKE 'field_wmds_dispatch_sheet__%'
  );
