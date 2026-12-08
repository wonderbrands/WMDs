# Separación de WMDs en módulos: estado del trabajo

Última actualización: 2026-12-08
Documento vivo. Complementa a `CONO_DISENO.md` (diseño de conos) y `MODULARIDAD.md` (patrón núcleo + complementos).

---

## 1. Resumen

| Frente | Estado |
|---|---|
| Diseño de conos (`wmds_cone`) | **Completado en local.** Modelo, transiciones, despacho, 10 endpoints `/wmds/v2/cone/...`, feature `'cone'`, 5 componentes Vue locales (`static/src/dist/wmds_cone_ui.js`) y pruebas automatizadas (`test_cone.py`) pasando. |
| Permiso de reapertura de conos | Hecho en `wmds` (`task-cone-reopen-group`, incluido en `task-split-modules`). |
| Separación de bin, dock y despacho | **Completado en local (F0–F5).** Repos locales `wmds_bin`, `wmds_dock`, `wmds_dispatch` creados (`git init -b 18.0`, sin remoto), instalados y verificados sin pérdida de datos. |
| Migración de propiedad (`ir_model_data`) | Script idempotente `wmds/scripts/migrate_split_ownership.sql` + `pre-migrate.py` en cada módulo nuevo. Probado en BD local `admin` (43 + 1 + 39 + 64 registros migrados, conteos de filas idénticos al baseline). |
| Registro dinámico Vue (`WMDSRegistry`) | Implementado en `wmds` (`registry.js`, `main.js`, `App.vue`, `OperatorComponent.vue`, `SidebarManagerComponent.vue`, `MainManagerScreen.vue`, `OdooManagerMiddleware.js`). |

---

## 2. Módulos y dependencias

```
wmds (núcleo + extension points + log.line base + queued_tasks + Vue host/registry)
 ├── wmds_bin (bin.storage, bin.log, on_bin, bin_id, bin_since)
 │    └── wmds_dock (dock.storage, dock.log, on_dock, dock_id)
 │         └── wmds_dispatch (wmds.dispatch.session*, wmds.dispatch.sheet, dispatch_package, reportes)
 │              ├── wmds_cancel (depends: wmds, wmds_dock, wmds_dispatch, sale_stock)
 │              └── wmds_cone (depends: wmds, wmds_bin, wmds_dispatch)
```

---

## 3. Fases ejecutadas

| Fase | Contenido | Estado |
|---|---|---|
| **F0. Preparación** | Rama `task-split-modules` en `wmds`, repos `wmds_bin`, `wmds_dock`, `wmds_dispatch` (`git init -b 18.0`), backup SQL en `backups/pre_split_*.sql`. | Hecho |
| **F1. Migración de propiedad** | `wmds/scripts/migrate_split_ownership.sql` + `migrations/18.0.1.0.0/pre-migrate.py` por módulo. | Hecho |
| **F2. Puntos de extensión en núcleo** | Extension points neutros en `wmds_extension_points.py`, desacoplamiento de núcleo y toggle `module_wmds_cone` en Ajustes. | Hecho |
| **F3. Mover bin (`wmds_bin`)** | Modelos, operaciones (`bin_since`), rutas `/wmds/v2/engine/...` de bin, vistas y ACLs. | Hecho |
| **F4. Mover dock (`wmds_dock`)** | Modelos, `_wmds_move_to_dock`, rutas de dock, vistas, ACLs y `test_bin_dock_operations.py` (12 tests pasando). | Hecho |
| **F5. Mover despacho (`wmds_dispatch`)** | Sesiones, `wmds.dispatch.sheet`, reporte (`wmds_dispatch.action_report_dispatch_sheet`), `_execute_dispatch_package`, controladores, vistas y adaptación de `wmds_cancel`. | Hecho |
| **F6. Integrar conos (`wmds_cone`)** | `depends` actualizado, `cone` feature, `_normalize_barcode`, comparador (D9), `pending_pickup`, 10 endpoints `/wmds/v2/cone/...` y `test_cone.py` (5 tests pasando). | Hecho |
| **F7. Vue dinámico y UI conos** | `window.WMDSRegistry` + `window.WMDSVue` en `wmds`; 5 SFCs locales en `wmds_cone/static/src/vue/` compilados a `static/src/dist/wmds_cone_ui.js`. | Hecho |

---

## 4. Pendientes para producción / siguiente paso

1. Asociar remotos de GitHub a `wmds_cone`, `wmds_bin`, `wmds_dock` y `wmds_dispatch` y hacer push de ramas.
2. En clon de producción: instalar/actualizar en orden `wmds_bin` → `wmds_dock` → `wmds_dispatch` → `wmds` → `wmds_cancel` → `wmds_cone` (los `pre-migrate.py` reasignan `ir_model_data` automáticamente).
3. Validar flujo visual completo de conos en navegador (armado, cierre, confirmación, despacho y panel manager).
