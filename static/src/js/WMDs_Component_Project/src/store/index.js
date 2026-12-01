import { defineStore } from 'pinia'
import { reactive } from 'vue'
import RolePickerEngine from "../components/RolePicker/RolePickerEngine"
import OdooManagerMiddleware from '../components/Forms/OdooManagerMiddleware'
import MandatoryUncompleted from './MandatoryUncompleted'


export const useGeneralStore = defineStore('general_store', {
  state: () => ({
      role: reactive(RolePickerEngine()),
      mandatory_uncompleted: reactive(new MandatoryUncompleted()),
      current_role: null,
      loading: false,
      sidebar_collapsed: true,
      current_screen:"role_picker",
      modal_open: false,
      modal_context: null,
      form_context: null,
      last_scanned_element: null,
      order_channel_drawer_open: false,
      sla_critical_count: 0,
      buffer_stats: {
          pending: 0,
          processing: 0,
          synced: 0,
          error: 0,
          total_active: 0,
          has_data: false,
          last_error: null
      },
      // Complementos WMDs instalados en Odoo (/wmds/v2/features), p. ej. {cancel: true}
      features: {},
      available_main_manager_screens: {

        home:{
            title: "Inicio",
            description: "Pantalla principal",
            value: "home"
        },
        /*ingresos: {
            title: "Recepciones",
            description: "Validación de los productos ingresados a almacén.",
            value: "ingreso",
            map_columns:[
                {name: "id", label: "ID"},
                {name: "origin", label: "Pedido"},
                {name: "name", label: "Nombre"},
                {name: "operator", label: "Operador", non_blocked_field: true, source: "operadores"},
                {name: "scheduled_date", label: "Fecha"},
                {name: "state", label: "Estado"},
                {name: "wmds_status", label: "Estado WMDS"}
            ],
            form_config: {
                save_context: "assign_pick",
                on_save_actions: [
                    {
                        context: "log_record",
                        params: {
                            pick_id: "{id}",
                            operator_mail: "{user_email}",
                            message: "Recepción {name} asignada a {operator.name}"
                        }
                    }
                ]
            }
        },
        disponibilizar: {
            title: "Rackeo",
            description: "Traslado de productos desde posición de ingreso a alguna ubicación de almacén",
            value: "disponibilizar",
            map_columns:[
                {name: "id", label: "ID"},
                {name: "origin", label: "Pedido"},
                {name: "name", label: "Nombre"},
                {name: "operator", label: "Operador", non_blocked_field: true, source: "operadores"},
                {name: "scheduled_date", label: "Fecha"},
                {name: "state", label: "Estado"},
                {name: "wmds_status", label: "Estado WMDS"}
            ],
            form_config: {
                save_context: "assign_pick",
                on_save_actions: [
                    {
                        context: "log_record",
                        params: {
                            pick_id: "{id}",
                            operator_mail: "{user_email}",
                            message: "Rackeo {name} asignado a {operator.name}"
                        }
                    }
                ]
            }
        },
        traslado: {
            title: "Traslados",
            description: "Traslado de una ubicación interna de almacen a otra",
            value: "traslado",
            map_columns:[
                {name: "id", label: "ID"},
                {name: "origin", label: "Pedido"},
                {name: "name", label: "Nombre"},
                {name: "operator", label: "Operador", non_blocked_field: true, source: "operadores"},
                {name: "scheduled_date", label: "Fecha"},
                {name: "state", label: "Estado"},
                {name: "wmds_status", label: "Estado WMDS"}
            ],
            form_config: {
                save_context: "assign_pick",
                on_save_actions: [
                    {
                        context: "log_record",
                        params: {
                            pick_id: "{id}",
                            operator_mail: "{user_email}",
                            message: "Traslado {name} asignado a {operator.name}"
                        }
                    }
                ]
            }
        },*/
        pick: {
            title: "Picks",
            children: [
                {
                    title: "Picks",
                    description: "Preparación del producto para proceso de entrega",
                    screen: "pick",
                    value: "pick",
                    form_title: "Asignación de Pick:",
                    map_columns:[
                        {name: "id", label: "ID"},
                        {name: "origin", label: "Pedido"},
                        {name: "name", label: "Nombre"},
                        {name: "operator", label: "Operador", non_blocked_field: true, source: "operadores"},
                        {name: "bin_id", label: "BIN", non_blocked_field: true, source: "get_available_bins"},
                        {name: "scheduled_date", label: "Fecha"},
                        {name: "sla_date", label: "SLA"},
                        {name: "sla_priority_label", label: "Aviso Recolección"},
                        {name: "state", label: "Estado"},
                        {name: "wmds_status", label: "Estado WMDS"}
                    ],
                    form_config: {
                        save_context: "assign_pick",
                        related_data_endpoint: "pick_products",
                        on_save_actions: [
                            {
                                context: "log_record",
                                params: {
                                    pick_id: "{id}",
                                    operator_mail: "{user_email}",
                                    message: "Traslado {name} asignado a {operator.name}"
                                }
                            },
                            {
                                context: "log_record",
                                params: {
                                    pick_id: "{id}",
                                    type: "external",
                                    operator_mail: "{user_email}",
                                    message: ""
                                }
                            },
                            {
                                context: "change_status",
                                params: {
                                    pick_id: "{id}",
                                    status: "not_started"
                                }
                            }
                        ]
                    }
                },
                 {
                    title: "Planes de pickeo", 
                    description: "Agrupación de órdenes para surtido masivo",
                    screen: "batch_pick",
                    value: "batch_pick", 
                    form_title: "Detalle del Plan de Pickeo:",
                    map_columns:[
                        {name: "id", label: "ID"},
                        {name: "name", label: "Referencia"},
                        {name: "operator", label: "Operador", non_blocked_field: true, source: "operadores"},
                        {name: "bin_id", label: "BIN", non_blocked_field: true, source: "get_available_bins"},
                        {name: "create_date", label: "Fecha Creación"},
                        {name: "state", label: "Estado"}
                    ],
                    create_by_aggregate: {
                        button_string: "Crear plan de pickeo",
                        input_aggregate_instructions: "Pedidos o Picks",
                        validate_item_endpoint: "validate_pick_for_batch",
                        save_aggregate_endpoint: "save_picks_in_batch",
                        extra_fields: [
                            {
                                name: "operator_id",     
                                label: "Asignar Operador", 
                                type: "selectable",       
                                source: "operadores",     
                                optionLabel: "name",      
                                optionValue: "id",     
                                required: true
                            },
                            {
                                name: "type_of_batch",     
                                label: "Tipo de plan", 
                                type: "selectable",       
                                source: "batch_type",     
                                optionLabel: "name",      
                                optionValue: "id",     
                                required: true
                            },
                        ]                        
                    },
                    form_config: {
                        save_context: "assign_pick",
                        related_data_endpoint: "pick_products",
                        on_save_actions: [
                        ]
                    }
                }
            ]
        },
        pack: {
            title: "Mesa de empaque",
            description: "Mesa de empaque",
            value: "pack",
            form_title: "Mesa de empaque:",
            map_columns:[
                {name: "id", label: "ID"},
                {name: "origin", label: "Pedido"},
                {name: "name", label: "Nombre"},
                {name: "operator", label: "Mesa de empaque", non_blocked_field: true, source: "operadores"},
                {name: "bin_id", label: "BIN", non_blocked_field: true, source: "get_available_bins"},
                {name: "scheduled_date", label: "Fecha"},
                {name: "sla_date", label: "SLA"},
                {name: "sla_priority_label", label: "Aviso Recolección"},
                {name: "state", label: "Estado"},
                {name: "wmds_status", label: "Estado WMDS"}
            ],
            form_config: {
                save_context: "assign_pack",
                related_data_endpoint: "pick_products",
                on_save_actions: [
                    {
                        context: "log_record",
                        params: {
                            pick_id: "{id}",
                            operator_mail: "{user_email}",
                            message: "Traslado {name} asignado a {operator.name}"
                        }
                    },
                    {
                        context: "log_record",
                        params: {
                            pick_id: "{id}",
                            type: "external",
                            operator_mail: "{user_email}",
                            message: ""
                        }
                    },
                    {
                        context: "change_status",
                        params: {
                            pick_id: "{id}",
                            status: "not_started"
                        }
                    }
                ]
            }
        },
        cycle_count: {
            title: "Conteo cíclico",
            description: "Creación y asignación de rutinas de conteo cíclico de inventario",
            value: "cycle_count",
            form_context_key: "cycle_count_management",
            cycle_count: {
                button_string: "Crear conteo cíclico"
            },
            map_columns: [
                { name: "id", label: "ID" },
                { name: "name", label: "Código" },
                { name: "notes", label: "Referencia" },
                { name: "create_date", label: "Fecha Creación" },
                { name: "create_uid", label: "Creado por" },
                { name: "state", label: "Estado" }
            ],
        },
        /*devolucion: {
            title: "Devoluciones",
            description: ""
        },*/
        operators: {
            title: "Operadores",
            description: "Gestión de operadores",
            value: "operator_list",
            form_context_key: "operator_definition",
            create_new: {
                button_string: "Dar de alta operador"
            },
            map_columns: [
                { name: "id", label: "ID" },
                { name: "name", label: "Nombre", non_blocked_field: true, type: "text" },
                { name: "login", label: "Correo", non_blocked_field: true, type: "text" },
                { name: "packer_uuid", label: "Packer UUID", non_blocked_field: false, type: "text" },
                { name: "role_ids", label: "Roles", non_blocked_field: true, type: "multiselect", source: "operator_roles" },
            ],
            form_config: {
                save_context: "save_operator",
                on_save_actions: []
            }
        },
        manual_dispatch: {
            title: "Despacho Manual",
            description: "Flujo manual de BIN -> DOCK -> Despacho para Managers",
            value: "manual_dispatch"
        },
        unassigned_bins: {
            title: "Pendientes de BIN",
            description: "Lotes y traslados finalizados pendientes de asignación a BIN",
            value: "unassigned_bins"
        },
        location_blocking: {
            title: "Bloqueo de Ubicaciones",
            description: "Gestión de bloqueos y adyacencias por sobredimensionado",
            value: "location_blocking"
        },
        location_unblocking: {
            title: "Desbloqueo de Ubicaciones",
            description: "Gestión de desbloqueo de posiciones (excepto cuarentenas y cíclicos)",
            value: "location_unblocking"
        },
        rackeo_import: {
            title: "Importar Rackeo",
            description: "Carga masiva de rackeos (STOR) a partir de Excel",
            value: "rackeo_import",
            feature: "rackeo_import"
        },
        order_channel: {
            title: "Canal SLA & Pedidos",
            description: "Monitoreo proactivo de estatus de pedidos y fechas límite SLA",
            value: "order_channel"
        }
      },

      main_manager_screen: null,
      odoo_middleware: OdooManagerMiddleware()
  }),
  getters: {
    isBufferBusy: (state) => ((state.buffer_stats?.pending || 0) + (state.buffer_stats?.processing || 0)) > 0,
    hasBufferErrors: (state) => (state.buffer_stats?.error || 0) > 0,
    bufferPendingCount: (state) => (state.buffer_stats?.pending || 0) + (state.buffer_stats?.processing || 0),
    bufferErrorCount: (state) => state.buffer_stats?.error || 0,
    isConfirmationBlocked: (state) => ((state.buffer_stats?.pending || 0) + (state.buffer_stats?.processing || 0)) > 0,
    hasFeature: (state) => (name) => !!state.features[name],
  },
  actions: {
    formatDate(utcDate) {
        if (!utcDate) return '';
        // If it's already a Date object, just return local string
        if (utcDate instanceof Date) return utcDate.toLocaleString();
        
        let dateStr = String(utcDate);
        // Odoo datetime strings are typically 'YYYY-MM-DD HH:MM:SS' in UTC
        // We append 'Z' to ensure the browser treats it as UTC before converting to local
        if (!dateStr.endsWith('Z') && !dateStr.includes('+')) {
            dateStr += 'Z';
        }
        
        const date = new Date(dateStr);
        return isNaN(date.getTime()) ? utcDate : date.toLocaleString();
    },
    triggerRefresh() {
        this.refreshKey++;
    },
    async callOdoo(context, term, params, options = {}) {
        const isSilent = options && options.silent;
        if (!isSilent) this.loading = true;
        try {
            const result = await this.odoo_middleware.getFromOdoo(context, term, params);

            if (result && result.error && result.error.code === 'feature_unavailable' && !isSilent) {
                this.toast.add({
                    severity: 'warn',
                    summary: 'Función no disponible',
                    detail: result.error.message,
                    life: 5000
                });
                return result;
            }

            if (result && result.error && !isSilent) {
                const errorMessage = result.error.data?.message || result.error.message || 'Ocurrió un error inesperado.';
                const errorDetail = result.error.data?.debug ? `Detalle: ${result.error.data.debug.split('\n')[0]}` : '';
                
                this.toast.add({ 
                    severity: 'error', 
                    summary: 'Error del Sistema', 
                    detail: `${errorMessage} ${errorDetail}`, 
                    life: 5000 
                });
                return result; 
            }
            
            return result;
        } catch (e) {
            if (!isSilent) {
                this.toast.add({ 
                    severity: 'error', 
                    summary: 'Error de Conexión', 
                    detail: 'No se pudo conectar con el servidor. Verifique su conexión.', 
                    life: 5000 
                });
            }
            console.error("Error en callOdoo:", e);
            return { error: { message: e.message || 'Error de Conexión: No se pudo contactar al servidor.', is_network_error: true } };
        }
        finally {
            if (!isSilent) this.loading = false;
        }
    },
    async callOdooSilent(context, term, params) {
        return this.callOdoo(context, term, params, { silent: true });
    },
    async loadFeatures() {
        const result = await this.callOdooSilent("features", "", {});
        if (result && !result.error && result.features) {
            this.features = result.features;
            this.odoo_middleware.setFeatures(result.features);
        }
    },

    setCurrentScreen(newScreen) {
        this.loading = true
        this.current_screen = newScreen
        this.loading = false
},
    currentScreenLoaded() {
        this.loading = false
    },
    openModal(context, form_context) {
        this.modal_open = true
        this.modal_context = context
        this.form_context = form_context
},
    closeModal() {
        this.modal_open = false
        this.modal_context = null
},
    setMainManagerScreen(newScreen) {
        if(!Object.keys(this.available_main_manager_screens).includes(newScreen) ||
            this.available_main_manager_screens[newScreen].children){
           Object.keys(this.available_main_manager_screens).forEach(screen => {
               if(this.available_main_manager_screens[screen].children){
                   this.available_main_manager_screens[screen].children.forEach(child => {
                       if(child.screen == newScreen){
                           this.main_manager_screen = child
                       }
                   })
               }
           })
        }else{
            this.main_manager_screen = this.available_main_manager_screens[newScreen]
        }
},
    async executeBeforeMount() {
        const props = this.mandatory_uncompleted.component_props;
        if (props && props.before_mount) {
            await this.executeActionByContext(props.before_mount, null, props.extra_data);
        }
    },
    executeActionByContext(context, data, extra) {
        const actionsMap = {
            'open_dfull_operation': async (barcode, taskDef) => {
                const res = await this.callOdoo("validate_dfull_pick", "", { pick_name: barcode });
                if (res.valid) {
                    this.mandatory_uncompleted.component = "BarcodeOperationComponent";
                    this.mandatory_uncompleted.component_props = {
                        res_id: res.pick_id,
                        res_model: 'stock.picking',
                        config: {
                            buttons_to_add: taskDef.buttons_to_add,
                            buttons_to_subtract: taskDef.buttons_to_subtract,
                            stock_input_add: taskDef.stock_input_add,
                            extra_products: taskDef.extra_products,
                            backorder: taskDef.backorder,
                            post_validate: taskDef.post_validate,
                            scan_source: taskDef.scan_source,
                            scan_dest: taskDef.scan_dest,
                            any_source: taskDef.any_source,
                            any_dest: taskDef.any_dest
                        }
                    };
                    this.mandatory_uncompleted.user = this.role.email;
                } else {
                    this.toast.add({ 
                        severity: 'error', 
                        summary: 'Operación Inválida', 
                        detail: res.message || 'La operación escaneada no es válida o no existe.', 
                        life: 5000 
                    });
                }
            },
            'bin_scan_so': async (scannedData, component) => {
                if (component.so.some(o => o.name === scannedData)) {
                    component.restartScanner();
                    return;
                }
                const response = await this.callOdoo("validate_attachment_guide", "", {
                    attachment_id: scannedData,
                });
                if (response && response.error) {
                    this.toast.add({
                        severity: 'error',
                        summary: 'Error de Conexión',
                        detail: `Fallo al validar ${scannedData}: ${response.error.message || 'Sin conexión'}. Guardado en buffer local para reenvío.`,
                        life: 6000
                    });
                    if (component && typeof component.restartScanner === 'function') {
                        component.restartScanner();
                    }
                    return;
                }
                if (response.valid) {
                    const state = response.state;
                    if (state.dispatched) {
                        this.toast.add({ 
                            severity: 'error', 
                            summary: 'Guía Despachada', 
                            detail: `La guía ${scannedData} ya ha sido entregada a paquetería anteriormente.`, 
                            life: 4000 
                        });
                    } else if (state.on_bin) {
                        this.toast.add({ 
                            severity: 'error', 
                            summary: 'Guía en BIN', 
                            detail: `La guía ${scannedData} ya se encuentra registrada en el BIN ${state.bin_name}.`, 
                            life: 4000 
                        });
                    } else if (state.on_dock) {
                        this.toast.add({ 
                            severity: 'error', 
                            summary: 'Guía en DOCK', 
                            detail: `La guía ${scannedData} ya se encuentra ubicada en el DOCK ${state.dock_name}.`, 
                            life: 4000 
                        });
                    } else {
                        // Validar carrier si el componente tiene uno seleccionado
                        if (component.selectedCarrierId) {
                            const carrierCheck = await this.callOdoo("validate_ei_carrier", "", {
                                so_name: response.so,
                                carrier_id: component.selectedCarrierId,
                            });
                            if (!carrierCheck.valid) {
                                this.toast.add({
                                    severity: 'error',
                                    summary: 'Carrier No Coincide',
                                    detail: carrierCheck.message,
                                    life: 6000
                                });
                                component.restartScanner();
                                return;
                            }
                        }
                        component.so.push({
                            name: response.name,
                            so_name: response.so,
                            total: response.total,
                            current: response.current,
                            processed_count: response.processed_count || 0
                        });
                    }
                } else {
                    this.toast.add({ 
                        severity: 'error', 
                        summary: 'Guía Inválida', 
                        detail: 'El código escaneado no corresponde a una guía válida para esta operación.', 
                        life: 4000 
                    });
                }
                component.restartScanner();
            },
            'dock_validate_bin': async (scannedData, component) => {
                try {
                    const parsedData = JSON.parse(scannedData);
                    const binName = parsedData.name;
                    const response = await this.callOdoo("validate_bin", "", { 
                        bin: binName,
                        purpose: "out"
                    });
                    if (response.valid) {
                        component.scannedBin = binName;
                        component.packageCount = response.total_packages || 0;
                        component.packageDetails = response.package_details || [];
                        component.binCarrierName = response.carrier_name || '';
                    } else {
                        this.toast.add({ 
                            severity: 'error', 
                            summary: 'BIN Inválido', 
                            detail: 'No se puede procesar el BIN seleccionado. ' + (response.error || 'Ubicación vacía o no encontrada'), 
                            life: 4000 
                        });
                        component.scannerKey++;
                    }
                } catch (e) {
                    this.toast.add({ 
                        severity: 'error', 
                        summary: 'Error de Lectura', 
                        detail: 'El código del BIN no pudo ser interpretado. ' + (e.message || 'Formato inválido'), 
                        life: 4000 
                    });
                    component.scannerKey++;
                }
            },
            'assign_pack_for_operator': async (qr, extra) => {
                let operatorEmailOrUuid;
                try {
                    const parsed = JSON.parse(qr);
                    operatorEmailOrUuid = parsed.email || qr;
                } catch (e) {
                    operatorEmailOrUuid = qr;
                }

                const operatorPermissions = await this.callOdoo(
                    'get_user_role_permissions',
                    '',
                    { email: operatorEmailOrUuid }
                );

                if (!operatorPermissions.permissions || !operatorPermissions.permissions.includes('WMDs Operator - Packer')) {
                    this.toast.add({ 
                        severity: 'error', 
                        summary: 'Permiso Denegado', 
                        detail: 'El operador escaneado no tiene permisos de Packer. Escanee otro operador.', 
                        life: 5000 
                    });
                    // Re-trigger the scanner by resetting the component in the mandatory_uncompleted state but keeping the context
                    const currentProps = this.mandatory_uncompleted.component_props;
                    this.mandatory_uncompleted.component = null; // Force re-mount
                    await new Promise(resolve => setTimeout(resolve, 50)); // Allow Vue to process the change
                    this.mandatory_uncompleted.component = 'BarcodeScannerComponent';
                    this.mandatory_uncompleted.component_props = { ...currentProps }; // Re-assign props
                    return;
                }

                await this.callOdoo(
                    'assign_pick',
                    null,
                    {
                        id: extra.pick_id,
                        is_batch: extra.is_batch,
                        operation_type: "Pack",
                        operator_mail: operatorPermissions.login
                    }
                )
                this.mandatory_uncompleted.doneMandatory()
            },
            'assign_bin_for_ful':  async (qr, extra) => {
                try {
                    let parsedData = typeof qr === 'string' ? JSON.parse(qr) : qr;
                    const binName = parsedData.name;
                    
                    const validateParams = { bin: binName };
                    if (extra.is_batch) {
                        validateParams.batch_id = extra.pick_id;
                    } else {
                        validateParams.pick_id = extra.pick_id;
                    }

                    let response = await this.callOdoo("validate_bin", "", validateParams);
    
                    if (response.valid) {
                        // Validar que el BIN no tenga pedidos
                        if (response.has_ecommerce) {
                            this.toast.add({ 
                                severity: 'error', 
                                summary: 'BIN con pedidos', 
                                detail: 'Este BIN ya contiene pedidos y no se pueden mezclar con productos de fulfillment.', 
                                life: 5000 
                            });
                            return;
                        }
                        try {
                            const moveParams = {
                                bin: binName,
                                operator: this.role.email
                            };
                            if (extra.is_batch) {
                                moveParams.batch_id = extra.pick_id;
                            } else {
                                moveParams.pick_id = extra.pick_id;
                            }

                            let moveResponse = await this.callOdoo("move_to_bin", "", moveParams);
            
                            if (moveResponse.ok) {
                                this.mandatory_uncompleted.doneMandatory();
                                this.toast.add({ 
                                    severity: 'success', 
                                    summary: 'Movimiento a BIN Exitoso', 
                                    detail: `El lote ha sido trasladado correctamente al BIN ${binName}.`, 
                                    life: 3000 
                                });
                            } else {
                                this.toast.add({ 
                                    severity: 'error', 
                                    summary: 'Error de Traslado', 
                                    detail: 'No se pudo completar el movimiento. ' + (moveResponse.error || 'Error en proceso de guardado'), 
                                    life: 4000 
                                });
                            }
                        } catch (e) {
                            this.toast.add({ 
                                severity: 'error', 
                                summary: 'Error de Servidor', 
                                detail: 'Ocurrió un fallo al intentar registrar el movimiento. ' + (e.message || 'Fallo de conexión'), 
                                life: 4000 
                            });
                        }
                    } else {
                        this.toast.add({ 
                            severity: 'error', 
                            summary: 'BIN No Válido', 
                            detail: 'El BIN seleccionado no está disponible. ' + (response.error || 'Ubicación bloqueada o inexistente'), 
                            life: 4000 
                        });
                    }
                } catch (e) {
                    this.toast.add({ 
                        severity: 'error', 
                        summary: 'Error de Lectura BIN', 
                        detail: 'El código QR del BIN no pudo ser leído. ' + (e.message || 'Formato no reconocido'), 
                        life: 4000 
                    });
                }
            },
            'check_pack_assigned': async (data, extra) => {
                const response = await this.callOdoo("check_pack_assigned", "", {
                    pick_id: extra.pick_id,
                    is_batch: extra.is_batch
                });
                if (response.assigned) {
                    this.mandatory_uncompleted.doneMandatory();
                }
            },
            'check_bin_assigned': async (data, extra) => {
                const response = await this.callOdoo("check_bin_assigned", "", {
                    pick_id: extra.pick_id
                });
                if (response.assigned) {
                    this.mandatory_uncompleted.doneMandatory();
                }
            },
            'post_batch_validate': async (data, extra) => {
                // Emulate the behavior of barcode_behaviour.js after batch validation
                this.mandatory_uncompleted.screen = null;
                this.mandatory_uncompleted.component = "BarcodeScannerComponent";
                this.mandatory_uncompleted.component_props = {
                    context: "assign_pack_for_operator",
                    instructions: "Escanea la linea de empaque para asignar el Pack",
                    can_close: false,
                    before_mount: "check_pack_assigned",
                    extra_data: {
                        pick_id: extra.res_id,
                        is_batch: extra.res_model === 'stock.picking.batch',
                        operation_type: "Pack"
                    }
                };
                this.mandatory_uncompleted.user = this.role.email;
            }
        };

        if (actionsMap[context]) {
            actionsMap[context](data, extra);
        }
    },
    async uploadPicksFile(file, hasHeader, columnMapping) {
        this.loading = true;
        try {
            const formData = new FormData();
            formData.append('file', file);
            formData.append('has_header', hasHeader ? 'true' : 'false');
            if (columnMapping) {
                formData.append('column_mapping', JSON.stringify(columnMapping));
            }
            const response = await fetch('/wmds/v2/import_picks/validate_file', {
                method: 'POST',
                body: formData
            });
            const result = await response.json();
            return result;
        } catch (e) {
            console.error("Upload picks file error:", e);
            if (this.toast) {
                this.toast.add({ 
                    severity: 'error', 
                    summary: 'Error de Red', 
                    detail: 'No se pudo contactar al servidor para validar el archivo.', 
                    life: 5000 
                });
            }
            return { error: true, error_msg: 'Fallo de red o servidor no disponible.' };
        } finally {
            this.loading = false;
        }
    },
    async uploadRackeoFile(file, hasHeader, columnMapping) {
        this.loading = true;
        try {
            const formData = new FormData();
            formData.append('file', file);
            formData.append('has_header', hasHeader ? 'true' : 'false');
            if (columnMapping) {
                formData.append('column_mapping', JSON.stringify(columnMapping));
            }
            const response = await fetch('/wmds/v2/import_rackeo/validate_file', {
                method: 'POST',
                body: formData
            });
            const result = await response.json();
            return result;
        } catch (e) {
            console.error("Upload rackeo file error:", e);
            if (this.toast) {
                this.toast.add({ 
                    severity: 'error', 
                    summary: 'Error de Red', 
                    detail: 'No se pudo contactar al servidor para validar el archivo.', 
                    life: 5000 
                });
            }
            return { error: true, error_msg: 'Fallo de red o servidor no disponible.' };
        } finally {
            this.loading = false;
        }
    },
    updateBufferStats(stats) {
        if (!stats) return;
        const pending = stats.pending || 0;
        const processing = stats.processing || 0;
        const synced = stats.synced || 0;
        const error = stats.error || 0;
        const totalActive = pending + processing;
        this.buffer_stats = {
            pending,
            processing,
            synced,
            error,
            total_active: totalActive,
            totalActive: totalActive,
            has_data: (totalActive + synced + error) > 0,
            hasData: (totalActive + synced + error) > 0,
            last_error: stats.lastError || stats.last_error || null,
            lastError: stats.lastError || stats.last_error || null
        };
    },
    notifyBufferError(errorMsg, barcode = '') {
        console.warn(`[Buffer Alert] ${barcode}: ${errorMsg}`);
        if (this.toast) {
            this.toast.add({
                severity: 'error',
                summary: 'Fallo en Buffer de Escaneo',
                detail: barcode ? `Error al sincronizar ${barcode}: ${errorMsg}` : `Error en buffer: ${errorMsg}`,
                life: 7000
            });
        }
    },
    notifyBufferSuccess(item, result = {}) {
        if (!this.toast) return;
        const barcode = item?.barcode || '';
        const type = item?.type || '';
        let detail = `Código ${barcode} procesado con éxito.`;

        const current = result?.current || item?.payload?.current;
        const total = result?.total || item?.payload?.total;
        const so = result?.so || result?.so_name;

        if (type === 'bin_scan_so') {
            detail = so ? `Guía ${barcode} agregada a BIN (${so})` : `Guía ${barcode} validada para BIN`;
        } else if (type === 'dispatch_ei') {
            if (so && current && total) {
                detail = `${so} (${current}/${total}): Guía ${barcode} registrada`;
            } else if (so) {
                detail = `Orden ${so} (${barcode}) despachada`;
            }
        } else if (result?.message) {
            detail = result.message;
        }

        this.toast.add({
            severity: 'success',
            summary: 'Escaneo Sincronizado',
            detail,
            life: 3000
        });
    },
    async waitForBufferDrain(timeoutMs = 15000) {
        const start = Date.now();
        while (((this.buffer_stats?.pending || 0) + (this.buffer_stats?.processing || 0)) > 0) {
            if (Date.now() - start > timeoutMs) return false;
            await new Promise(r => setTimeout(r, 200));
        }
        return true;
    }
  }
})