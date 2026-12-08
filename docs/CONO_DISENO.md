# Conos: staging previo al despacho (documento de diseño)

Estado: **borrador de diseño**. No hay código todavía.
Complemento propuesto: `wmds_cone` (sigue el patrón de `MODULARIDAD.md`: núcleo + complemento activado desde Ajustes).

---

## 1. Problema

El despacho actual se hace con la paquetería encima. El operador escanea caja por caja con prisa:

- Se le escapan cajas.
- Repite escaneos.
- No ve en tiempo real qué cajas faltan en el dock.
- Hoy la conciliación se hace a mano, con un Excel que lista duplicados y faltantes.

## 2. Solución

Un **cono** es un contenedor físico identificado con un QR reutilizable (palet o cono de tráfico). El trabajo se adelanta en tres fases:

1. **Armado:** el operador mete EIs al cono mientras están en bin o dock.
2. **Cierre:** se asigna paquetería y, si se conoce, hora estimada de recolección.
3. **Confirmación y despacho:** antes o durante la llegada de la paquetería, se escanea el cono. El sistema muestra solo las EIs no confirmadas. Al confirmar todas, se despacha el cono de forma asíncrona y se actualiza el reporte de despacho.

La sesión de despacho actual (`wmds.dispatch.session`) **se retira del flujo de cono**. Se mantiene en el código mientras se valida el nuevo flujo; su retiro definitivo queda para después.

---

## 3. Decisiones tomadas

| # | Tema | Decisión |
|---|---|---|
| D1 | Faltante | Punto de partida: (a) una EI en bin más de **1 hora** se sugiere pasar a cono; (b) si una SO tiene N EIs y solo se metieron algunas, se asume que deben estar las N. |
| D2 | Pertenencia | Una EI pertenece a **un solo cono abierto** a la vez. |
| D3 | Reapertura | Solo con el permiso `wmds.group_wmds_cone_reopen` ("WMDs Cone - Reabrir conos"), con registro en log. |
| D4 | Despacho incompleto | **Bloqueado.** Cada EI del cono debe confirmarse al menos una vez antes de despachar. |
| D5 | QR | **Reutilizable.** El código identifica un palet o cono físico, no un documento. |
| D6 | Concurrencia | Despacho **asíncrono** con cola. **Por cono:** no se puede iniciar otra cola de despacho del mismo cono mientras exista una en espera o en ejecución (ver §6.5). |
| D9 | Faltantes no localizadas | Las gestiona **Operaciones**, no el operador. El operador no busca EIs. |
| D7 | Sesión de despacho | Se retira del flujo de cono. Se decide después qué pasa con el resto de sus funciones. |
| D8 | Campo en EI | Checkbox `on_cone` en `sale.order.ei`. |

### Interpretaciones que conviene confirmar

- **D4, confirmado**: cada EI del cono debe confirmarse al menos una vez. Si faltan EIs por confirmar, el cono no se despacha y la pantalla de confirmación muestra solo las pendientes. Si la confirmación está completa, escanear el QR del cono lo despacha entero.
- **D6, alcance del bloqueo**: confirmado **por cono**. Conos distintos pueden despacharse en paralelo.
- **`on_cone` más `cone_id`, confirmado**: el checkbox dice si una EI está en un cono, y `cone_id` dice en cuál. Se usa para validar duplicados y para mostrar en qué cono está una EI.

---

## 4. Modelo de datos

Los nombres de tabla salen de `_name` (`wmds.cone` → `wmds_cone`). No hay migración de ownership porque son modelos nuevos.

### 4.1 `wmds.cone` (tabla `wmds_cone`)

| Campo | Tipo | Notas |
|---|---|---|
| `code` | Char, índice único parcial | Código del QR. Único entre conos **no despachados**. Se libera al despachar. |
| `state` | Selection | Ver §5. |
| `carrier_id` | Many2one | Paquetería. Obligatorio al cerrar. |
| `pickup_eta` | Datetime | Hora estimada de recolección. Opcional. |
| `operator_id` | Many2one `res.users` | Quien armó el cono. |
| `line_ids` | One2many `wmds.cone.line` | EIs del cono. |
| `closed_at`, `dispatched_at` | Datetime | Trazabilidad. |
| `queue_task_id` | Many2one `wmds.queued_tasks` | Tarea de despacho asociada. |

### 4.2 `wmds.cone.line` (tabla `wmds_cone_line`)

| Campo | Tipo | Notas |
|---|---|---|
| `cone_id` | Many2one, `ondelete=cascade` | |
| `ei_id` | Many2one `sale.order.ei` | Índice. |
| `scanned_at`, `scanned_by` | Datetime, Many2one | Al meter al cono. |
| `confirmed` | Boolean | Se marca al escanear en confirmación. |
| `confirmed_at`, `confirmed_by` | Datetime, Many2one | |
| `confirm_count` | Integer | Para detectar confirmaciones repetidas. |

Restricción: una EI no puede tener dos líneas en conos abiertos (`ei_id` único cuando el cono no está despachado). Se valida en código y, si es posible, con índice parcial.

### 4.3 Cambios en `sale.order.ei`

| Campo | Tipo | Notas |
|---|---|---|
| `on_cone` | Boolean (checkbox) | `True` mientras la EI esté en un cono no despachado. |
| `cone_id` | Many2one `wmds.cone` | Ver interpretación de D8. |
| `bin_since` | Datetime | **Nuevo, necesario para D1(a).** Hoy no hay fecha de entrada a bin en el modelo; `bin_id` solo tiene tracking. |

Ubicación física mientras está en cono: se propone **no** cambiar `bin_id` ni `dock_id` al meter la EI al cono; `on_cone` indica que está retenida para despacho. Así no se mezcla con el inventario del dock. Al despachar se limpian `on_bin`/`on_dock`, `bin_id`/`dock_id` y `on_cone`.

---

## 5. Estados del cono

```
        armar           cerrar (carrier)         confirmar (todas)        despachar (cola)
[open] ──────────► [closed] ───────────────────► [ready] ─────────────► [dispatching] ──► [dispatched]
   ▲                  │  ▲                        │  ▲                      │
   │                  │  └── reabrir (manager) ───┘  │                      │ error
   └──────────────────┘                              └──────────────────────┘ (vuelve a ready)
```

| Estado | Significado | Operaciones permitidas |
|---|---|---|
| `open` | Armando. | Agregar y quitar EIs. |
| `closed` | Cerrado con paquetería. | Confirmar. Reabrir (manager). |
| `ready` | Todas las EIs confirmadas al menos una vez. | Despachar. |
| `dispatching` | Tarea en cola. | Solo consulta. |
| `dispatched` | Despachado. Libera el `code` y las EIs. | Solo consulta. |

Nota: `ready` no se guarda como estado; se calcula a partir de `line_ids.confirmed`. Se incluye en el diagrama porque es el punto que se muestra al operador.

---

## 6. Reglas de negocio

### 6.1 Armado

- Escanear una EI que **no existe** → rechazar.
- Escanear una EI **ya en este cono** → aviso "ya escaneada" (no se duplica).
- Escanear una EI **en otro cono abierto** → rechazar, indicando el cono.
- Escanear una EI **ya despachada** → rechazar.
- Escanear una EI **en hold de `wmds_cancel`** → rechazar. Las EIs en hold no pueden entrar a un cono.
- Sugerencia: EIs con `bin_since` mayor a 1 hora aparecen en una lista de "pendientes de pasar a cono".

### 6.2 Faltantes (comparador)

Para un cono, el comparador muestra, por cada SO tocada por el cono:

| Categoría | Criterio |
|---|---|
| En cono | EI con `cone_id` = este cono. |
| Esperada, no en cono | Otra EI de la misma SO que no está en ningún cono. Se muestra su ubicación actual (bin, dock o sin ubicación). |
| En otro cono | EI de la SO que está en un cono distinto. |
| Duplicada | Escaneo repetido sobre la misma EI (se registra en log, no se duplica la línea). |

**Riesgo:** si una SO tiene 6 EIs y solo 4 están listas, el comparador siempre mostrará 2 faltantes hasta que se empaquen. Hay que distinguir "faltante" de "todavía no empacada". Propuesta: marcar como "no localizada" solo las EIs que no están en bin, dock ni cono.

**Gestión de no localizadas (D9):** la lista de EIs no localizadas es visible solo para Operaciones (`group_wmds_manager`). Operaciones busca esas EIs y las ubica. El operador de armado o confirmación no busca EIs.

### 6.3 Cierre

- Requiere `carrier_id`.
- `pickup_eta` es opcional.
- Un cono sin EIs no puede cerrarse.

### 6.4 Confirmación

- Se escanea el QR del cono.
- La pantalla muestra **solo** las EIs no confirmadas.
- Escanear una EI confirmada → aviso "ya confirmada", se incrementa `confirm_count`.
- Escanear una EI que no pertenece al cono → rechazar.
- Cuando todas tienen `confirmed = True` el cono pasa a `ready`.
- El operador no ve ni busca EIs "no localizadas". Esas van a Operaciones (ver §6.2).

### 6.5 Despacho

- Solo desde `ready`.
- Se crea una tarea en `wmds.queued_tasks` con tipo nuevo `dispatch_cone`.
- **Lock (D6, por cono):** antes de crear la tarea, verificar que no exista otra `dispatch_cone` del mismo cono en `pending` o `running`. Si existe, rechazar con mensaje y el cono queda en `ready`.
- Al completar: se actualiza el reporte de despacho (`wmds.dispatch.sheet`), se marcan las EIs como `dispatched`, se limpia `on_cone`, se libera el `code` y el cono pasa a `dispatched`.
- Al fallar: el cono vuelve a `ready` y el error queda en `error_message` de la tarea.

El lock existe en `wmds.queued_tasks` como cola. Lo que falta es la verificación antes de encolar, y hacerla dentro de una transacción con bloqueo de fila sobre el cono (`SELECT ... FOR UPDATE`) para evitar carreras entre dos peticiones simultáneas.

---

## 7. Componentes del operador (front)

| Componente | Función |
|---|---|
| `ConoArmado.vue` | Escanear QR del cono, luego EIs. Muestra conteo, duplicados y errores de otros conos. |
| `ConoCierre.vue` | Seleccionar paquetería y hora estimada. Cerrar. |
| `ConoConfirmacion.vue` | Escanear el cono. Lista solo las EIs no confirmadas. Confirmar una por una. Botón de despacho cuando el cono está `ready`. |
| `ComparadorCono.vue` | **Componente comparador.** Muestra por SO: en cono, esperada no en cono, en otro cono, duplicada. Lo usan armado y confirmación. |
| `ConoManager.vue` | Lista de conos, estados, reabrir, ver conos en cola. Para el manager. |

Se reutilizan los patrones de `DispatchComponent.vue` (escaneo, sesión local) pero no su estado de sesión. `DispatchComponent.vue` (2,391 líneas) se mantiene detrás de un interruptor mientras se valida el flujo de conos.

**Offline:** el escaneo de armado y confirmación pasa por la cola local existente (`scanQueueWorker.js`). El servidor es la autoridad: si al sincronizar una EI ya está en otro cono o ya confirmada, el operador ve el aviso al reconectar. Este punto necesita diseño propio antes de implementarse.

---

## 8. Endpoints propuestos

Rutas bajo `/wmds/v2/cone/...`, todas `type='json', auth='user', methods=['POST'], csrf=True`, siguiendo el patrón actual.

| Ruta | Acción |
|---|---|
| `/cone/post/open` | Abrir cono con su `code`. |
| `/cone/post/add_ei` | Agregar EI. Devuelve errores de validación. |
| `/cone/post/remove_ei` | Quitar EI (solo `open`). |
| `/cone/post/close` | Cerrar con `carrier_id` y `pickup_eta`. |
| `/cone/post/confirm_ei` | Confirmar EI del cono. |
| `/cone/post/dispatch` | Encolar despacho (con lock). |
| `/cone/get/state` | Estado completo para el comparador. |
| `/cone/get/pending_pickup` | EIs con `bin_since` > 1 hora, sugeridas para cono. |

---

## 9. Integración con lo existente

- **`wmds.queued_tasks`:** agregar `dispatch_cone` a `task_type`. Ya existe el mecanismo de cola y cron.
- **`wmds.dispatch.sheet`:** se actualiza al despachar el cono.
- **`wmds_cancel`:** EIs en hold no entran a cono (por confirmar). Si un cono ya tiene una EI que pasa a hold, el cono debe alertar.
- **`wmds.features` / Ajustes:** el complemento se activa con interruptor `module_wmds_cone`, igual que `wmds_cancel`.
- **Extension points:** `wmds_cone` debe usar `_wmds_dispatch_handle` (ya existe en `wmds_extension_points.py`) para no duplicar la lógica de despacho.
- **Separación de módulos (bin, dock, dispatch):** se revisa después. Este diseño no depende de ella, pero sí toca `sale.order.ei`, que hoy tiene `bin_id` y `dock_id` definidos en `wmds`.

---

## 10. Riesgos

| Riesgo | Mitigación |
|---|---|
| Faltantes falsos por SOs parcialmente empacadas (§6.2). | Distinguir "no localizada" de "esperada". |
| Carrera al encolar despacho (D6). | `SELECT ... FOR UPDATE` sobre el cono y verificación del lock dentro de la transacción. |
| Conflicto offline al sincronizar armado o confirmación. | Servidor como autoridad; aviso al operador. Diseño pendiente. |
| QR reutilizable mal liberado deja conos "fantasma". | Liberar `code` solo al pasar a `dispatched`; panel de manager para ver conos abiertos y viejos. |
| `bin_since` no existe hoy. | Agregar el campo y poblarlo en `bin_dock_operations.py` al mover EIs a bin. Las EIs existentes sin fecha no entran a la sugerencia. |
| Reabrir un cono despachado. | No permitido. Solo `closed` → `open`, y solo con `group_wmds_cone_reopen`. |

---

## 11. Preguntas abiertas

Todas las preguntas de diseño quedaron resueltas. Pendiente solo lo que se defina durante la implementación.

Decisiones cerradas:
- **D3:** reapertura con permiso `group_wmds_cone_reopen`, con registro en log.
- **D4:** cada EI debe confirmarse al menos una vez. Cono completo → escanear QR despacha el cono.
- **D6:** lock de despacho por cono.
- **D8:** `on_cone` y `cone_id` en `sale.order.ei`.
- **D9:** no localizadas las gestiona Operaciones.
- **§6.1:** EIs en hold de `wmds_cancel` no entran a un cono.
- **Nombre del módulo:** `wmds_cone`.

Pendiente en §6.2: la regla exacta de "no localizada" (EI sin bin, dock ni cono).
