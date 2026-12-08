class OdooManagerMiddlewareDefinition{
    constructor() {
        this.role = null
    }

    setRole(role){
        this.role = role
    }

    setFeatures(features){
    }

    async getFromOdoo(context, term, params={}){
        return null
    }
}

class OdooManagerMiddlewareDev extends OdooManagerMiddlewareDefinition{
    constructor() {
        super()
    }

    setRole(role){
        super.setRole(role)
    }

    async getFromOdoo(context, term, params={}){
        var regex = null;
        term = String(term).toLowerCase();
        switch (String(context)){
            case "ingreso":
                const ingresos = [
                    { name: 'AG/IN/0001', code: '0001' },
                    { name: 'AG/IN/0002', code: '0002' },
                    { name: 'AG/IN/0003', code: '0003' },
                    { name: 'AG/IN/0004', code: '0004' },
                    { name: 'AG/IN/0005', code: '0005' },
                    { name: 'AG/IN/0006', code: '0006' },
                    { name: 'AG/IN/0007', code: '0007' },
                    { name: 'AG/IN/0008', code: '0008' },
                    { name: 'AG/IN/0009', code: '0009' },
                    { name: 'AG/IN/0010', code: '0010' },
                    { name: 'AG/IN/0011', code: '0011' },
                    { name: 'AG/IN/0012', code: '0012' },
                    { name: 'AG/IN/0013', code: '0013' },
                    { name: 'AG/IN/0014', code: '0014' },
                    { name: 'AG/IN/0015', code: '0015' },
                    { name: 'AG/IN/0016', code: '0016' },
                    { name: 'AG/IN/0017', code: '0017' },
                    { name: 'AG/IN/0018', code: '0018' },
                    { name: 'AG/IN/0019', code: '0019' },
                    { name: 'AG/IN/0020', code: '0020' },
                    { name: 'AG/IN/0021', code: '0021' },
                    { name: 'AG/IN/0022', code: '0022' },
                    { name: 'AG/IN/0023', code: '0023' },
                    { name: 'AG/IN/0024', code: '0024' },
                    { name: 'AG/IN/0025', code: '0025' },
                    { name: 'AG/IN/0026', code: '0026' },
                    { name: 'AG/IN/0027', code: '0027' },
                    { name: 'AG/IN/0028', code: '0028' },
                    { name: 'AG/IN/0029', code: '0029' },
                    { name: 'AG/IN/0030', code: '0030' },
                    { name: 'AG/IN/0031', code: '0031' },
                    { name: 'AG/IN/0032', code: '0032' },
                    { name: 'AG/IN/0033', code: '0033' },
                    { name: 'AG/IN/0034', code: '0034' },
                    { name: 'AG/IN/0035', code: '0035' },
                    { name: 'AG/IN/0036', code: '0036' },
                    { name: 'AG/IN/0037', code: '0037' },
                    { name: 'AG/IN/0038', code: '0038' },
                    { name: 'AG/IN/0039', code: '0039' },
                    { name: 'AG/IN/0040', code: '0040' },
                    { name: 'AG/IN/0041', code: '0041' }
                ]
                regex = new RegExp(".*" + term + ".*", "i")
                const filteredIngresos = ingresos.filter(ingreso => regex.test(ingreso.name)).slice(0, 5)
                return filteredIngresos;

            case "features":
                return { features: { cancel: true, rackeo_import: true } };

            case "location_preview":
                return {
                    status: "ok",
                    location: {
                        id: 101,
                        name: "A-01-01",
                        complete_name: "WH/Stock/A-01-01",
                        barcode: params.barcode || "LOC-A0101"
                    },
                    stock_summary: {
                        products_count: 2,
                        total_units: 15,
                        total_reserved: 3,
                        total_available: 12,
                        items: [
                            {
                                quant_id: 1,
                                product_id: 10,
                                product_name: "Caja Organizadora 50L",
                                default_code: "ORG-50L",
                                barcode: "7501234567890",
                                image_url: "https://via.placeholder.com/128",
                                lot_name: "LOTE-2026-A",
                                quantity: 10,
                                reserved_quantity: 3,
                                available_quantity: 7,
                                uom: "Unidades"
                            },
                            {
                                quant_id: 2,
                                product_id: 11,
                                product_name: "Contenedor Hermético 2L",
                                default_code: "CONT-2L",
                                barcode: "7501234567891",
                                image_url: "https://via.placeholder.com/128",
                                lot_name: "Sin lote",
                                quantity: 5,
                                reserved_quantity: 0,
                                available_quantity: 5,
                                uom: "Unidades"
                            }
                        ]
                    },
                    blocking: {
                        is_blocked: false,
                        block_reason_type: false,
                        block_reason: "",
                        block_user: false,
                        block_ticket: "",
                        block_date: false,
                        block_date_relative: false,
                        block_expiration_date: false,
                        is_block_expired: false
                    },
                    cycle_count: {
                        in_cycle_count: false,
                        cycle_counts: []
                    },
                    reservations: {
                        has_pending_reservations: true,
                        reservations_count: 1,
                        reservations: [
                            {
                                line_id: 501,
                                picking_id: 99,
                                picking_name: "WH/OUT/00123",
                                origin: "SO-45892",
                                picking_type: "Delivery Orders",
                                product_name: "Caja Organizadora 50L",
                                quantity: 3,
                                uom: "Unidades",
                                scheduled_date: "2026-11-14 10:00:00"
                            }
                        ]
                    },
                    empty_status: {
                        is_empty: false,
                        empty_since: false,
                        empty_duration: false,
                        empty_reason: false,
                        last_product: false
                    }
                };

            case "universal_lookup":
                return {
                    status: "success",
                    type: "product",
                    data: {
                        product: {
                            id: 10,
                            name: "Caja Organizadora 50L Transparente",
                            default_code: "ORG-50L",
                            barcode: params.barcode || "7501234567890",
                            image_url: "/web/image/product.product/10/image_256",
                            uom: "Unidades",
                            dimensions: {
                                length: 50.0,
                                width: 35.0,
                                height: 30.0,
                                weight: 1.85,
                                volume: 0.0525
                            }
                        },
                        stock_summary: {
                            total_quantity: 45,
                            total_reserved: 5,
                            total_available: 40,
                            locations_count: 3,
                            locations: [
                                { location_id: 1, location_name: "WH/Stock/A-01-01", barcode: "LOC-A0101", quantity: 20, reserved_quantity: 0, available_quantity: 20 },
                                { location_id: 2, location_name: "WH/Stock/A-01-02", barcode: "LOC-A0102", quantity: 15, reserved_quantity: 5, available_quantity: 10 },
                                { location_id: 3, location_name: "WH/Stock/B-02-01", barcode: "LOC-B0201", quantity: 10, reserved_quantity: 0, available_quantity: 10 }
                            ]
                        }
                    }
                };

            case "operadores":
                const operadores = [
                    { name: 'Juan Perez', code: 'JP' },
                    { name: 'Pedro Gomez', code: 'PG' },
                    { name: 'Maria Rodriguez', code: 'MR' },
                    { name: 'Luis Hernandez', code: 'LH' },
                    { name: 'Ana Martinez', code: 'AM' },
                    { name: 'Carlos Sanchez', code: 'CS' },
                    { name: 'Sofia Lopez', code: 'SL' },
                    { name: 'Miguel Garcia', code: 'MG' },
                    { name: 'Lucia Torres', code: 'LT' },
                    { name: 'Pedro Fernandez', code: 'PF' },
                    { name: 'Maria Sanchez', code: 'MS' },
                    { name: 'Luis Gomez', code: 'LG' },
                ]
                regex = new RegExp(".*" + term + ".*", "i")
                const filteredOperadores = operadores.filter(operador => regex.test(operador.name)).slice(0, 5)
                return filteredOperadores;
            case "operator_list":
                return {
                    map_cols: [
                        { field: "id", name: "ID" },
                        { field: "name", name: "Nombre" },
                        { field: "login", name: "Correo" },
                    ],
                    total_count: 12,
                    data: [
                        { id: 1, name: "Juan Perez", login: "juan@test.com", role_ids: [101] },
                        { id: 2, name: "Pedro Gomez", login: "pedro@test.com", role_ids: [102, 103] },
                    ]
                }

            case "operator_roles":
                return [
                    { id: 101, name: "Reception" },
                    { id: 102, name: "Forklift operator" },
                    { id: 103, name: "Picker" },
                    { id: 104, name: "Packer" },
                    { id: 105, name: "BIN" },
                    { id: 106, name: "DOCK" },
                    { id: 107, name: "Dispatch" },
                    { id: 108, name: "Stock Counter" },
                    { id: 109, name: "Replenishment" },
                    { id: 110, name: "Merma" },
                    { id: 111, name: "Cancelación" },
                    { id: 112, name: "Compactación" },
                ]

            case "save_operator":
                return { saved: true }

            case "pick":
                console.log("in pick")
                const picks = {
                    map_cols: [
                        { field: "id", name: "ID" },
                        { field: "sale_order", name: "SO" },
                        { field: "name", name: "Nombre" },
                        { field: "responsible", name: "Responsable", non_blocked_field: true },
                        { field: "date", name: "Fecha" },
                        { field: "status", name: "Status", type: "selectable", options: [
                            { name: "Borrador", value: "draft" }, 
                            { name: "En espera de otra operación", value: "waiting" },
                            { name: "En espera", value: "confirmed" },
                            { name: "Disponible", value: "assigned", default: true },
                            { name: "Hecho", value: "done" },
                            { name: "Cancelado", value: "cancel" },
                        ] },
                        { field: "wmds_stock_status", name: "Status WMDs", type: "selectable", options: [
                            { name: "No asignado", value: "not_assigned", default: true }, 
                            { name: "No iniciado", value: "not_started" },
                            { name: "En progreso", value: "in_progress" },
                            { name: "Completado", value: "completed" },
                        ] },
                    ],
                    total_count: 1012,
                    data: [
                        {id: 78, sale_order: "SO00265", name: "WH/Pick/0078", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 79, sale_order: "SO00265", name: "WH/Pick/0079", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 80, sale_order: "SO00265", name: "WH/Pick/0080", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 81, sale_order: "SO00265", name: "WH/Pick/0081", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 82, sale_order: "SO00265", name: "WH/Pick/0082", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 83, sale_order: "SO00265", name: "WH/Pick/0083", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 84, sale_order: "SO00265", name: "WH/Pick/0084", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 85, sale_order: "SO00265", name: "WH/Pick/0085", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 86, sale_order: "SO00265", name: "WH/Pick/0086", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 87, sale_order: "SO00265", name: "WH/Pick/0087", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 88, sale_order: "SO00265", name: "WH/Pick/0088", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 89, sale_order: "SO00265", name: "WH/Pick/0089", responsible: null, date: "06/01/2026", status: "Pendiente"},
                        {id: 90, sale_order: "SO00265", name: "WH/Pick/0090", responsible: null, date: "06/01/2026", status: "Pendiente"},    
                    ]
                }
                return picks
            case "pick_products":
                return {
                    title: "Productos del traslado",
                    map_cols: [
                        { field: "id", name: "ID" },
                        { field: "product", name: "Producto" },
                        { field: "barcode", name: "Codigo de barras" },
                        { field: "sku", name: "SKU" },
                        { field: "location", name: "Ubicacion desde" },
                        { field: "location_dest", name: "Ubicacion hacia" },
                        { field: "quantity", name: "Cantidad" },
                    ],
                    total_count: 890,
                    data: [
                        {id: 78, product: "Producto 1", barcode: "12345678", sku: "12345678", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 79, product: "Producto 2", barcode: "12345679", sku: "12345679", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 80, product: "Producto 3", barcode: "12345680", sku: "12345680", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 81, product: "Producto 4", barcode: "12345681", sku: "12345681", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 82, product: "Producto 5", barcode: "12345682", sku: "12345682", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 83, product: "Producto 6", barcode: "12345683", sku: "12345683", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 84, product: "Producto 7", barcode: "12345684", sku: "12345684", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 85, product: "Producto 8", barcode: "12345685", sku: "12345685", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 86, product: "Producto 9", barcode: "12345686", sku: "12345686", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                        {id: 87, product: "Producto 10", barcode: "12345687", sku: "12345687", location: "Almacen 1", location_dest: "Almacen 2", quantity: 10},
                    ]
                }
            case "assign_pick":
                return {
                    saved: true
                }
            case "pending_tasks":
                return [
                    {
                        key: 'picks-0',
                        label: 'WH/Pick/0047',
                        data: 'WH/Pick/0047',
                    },
                    {
                        key: 'picks-1',
                        label: 'WH/Pick/0048',
                        data: 'WH/Pick/0048',
                    },
                    {
                        key: 'picks-2',
                        label: 'WH/Pick/0049',
                        data: 'WH/Pick/0049',
                    },
                    {
                        key: 'picks-3',
                        label: 'WH/Pick/0050',
                        data: 'WH/Pick/0050',
                    }
                ]
            case "get_barcode_url":
                return {
                    url: "https://www.google.com"
                }
            
            case "log_record":
                return {
                    saved: true
                }
            
            case "change_status":
                return {
                    saved: true
                }
            
            case "validate_pick_for_batch":
                return {
                    valid: true
                }

            case "save_picks_in_batch":
                return {
                    saved: true
                }
            case "validate_attachment_guide":
                return {
                    ok: true
                }
            case "move_to_bin":
                return {
                    ok: true
                }
            case "validate_bin":
                return {
                    valid: true,
                    bin: params.bin,
                    packages: ["GUIA-TEST-01", "GUIA-TEST-02"],
                    total_packages: 2
                }

            case "move_bin_to_dock":
                return {
                    ok: true,
                    moved_packages: 2
                }
            case "block_bin":
                return {
                    ok: true
                }
            case "skip_log_if_manager":
                return {
                    "is_manager": true,
                    "json_user": "{}"
                }
            case "get_locations_by_range":
                return {
                    "locations":["WH/Stock"]
                }
            
            case "cycle_count_assigned":
                return [
                    { key: 1, label: "CC000001-WAVE0001 (10:00)", data: "CC000001-WAVE0001", pick: "CC000001-WAVE0001" },
                    { key: 2, label: "CC000001-WAVE0002 (10:30)", data: "CC000001-WAVE0002", pick: "CC000001-WAVE0002" }
                ]

            case "get_cycle_count_comparison":
                return {
                    ok: true,
                    waves: [
                        { id: 1, name: "W001", operator: "Juan" },
                        { id: 2, name: "W002", operator: "Pedro" }
                    ],
                    data: [
                        { 
                            product_id: 10, product_sku: "123", product_name: "Prod A", 
                            location_id: 5, location_name: "Loc 1",
                            wave_counts: { "1": 1, "2": 1 }, theoretical_qty: 4, has_discrepancy: true 
                        },
                        { 
                            product_id: 11, product_sku: "456", product_name: "Prod B", 
                            location_id: 5, location_name: "Loc 1",
                            wave_counts: { "1": 2, "2": 2 }, theoretical_qty: 2, has_discrepancy: false 
                        }
                    ]
                }
            
            case "adjust_cycle_count_stock":
                return { ok: true }

            case "validate_cycle_count_location":
                return { ok: true, location_id: 5, location_name: params.location_name }
            
            case "validate_cycle_count_product":
                return { ok: true, product_id: 10, product_name: "Prod Mock", product_sku: "SKU-MOCK" }

            case "log_cycle_count_line":
                return { ok: true }

            case "get_cycle_count_details_minimal":
                return { ok: true, name: "CC0001-WAVE001" }

            case "get_cycle_count_logs":
                return {
                    ok: true,
                    data: [
                        { id: 1, date: "2026-03-25 10:00:00", user: "Juan Perez", log: "Operador Juan Perez contó 10 productos en WH/Stock/A-01" },
                        { id: 2, date: "2026-03-25 10:05:00", user: "Pedro Gomez", log: "Operador Pedro Gomez contó 5 productos en WH/Stock/A-02" }
                    ]
                }
            
            case "reopen_cycle_count_wave":
                return { ok: true }

            case "batch_type":
                return [
                    { id: 'sale', name: 'Pedido' },
                    { id: 'full', name: 'Fulfillment' }
                ]
            
            case "check_pack_assigned":
                return { assigned: true }
            
            case "check_bin_assigned":
                return { assigned: true }

            case "get_operation_data":
                return {
                    status: "ok",
                    id: 1,
                    name: "WH/OUT/0001",
                    res_model: "stock.picking",
                    use_backorder: true,
                    lines: [
                        {
                            id: 101,
                            product_id: 1,
                            product_name: "Producto de prueba 1",
                            sku: "PROD001",
                            barcode: "123456",
                            image_url: "https://via.placeholder.com/128",
                            qty_demand: 10,
                            qty_reserved: 10,
                            qty_done: 0,
                            picked: 2,
                            location_id: 1,
                            location_name: "WH/Stock/A-01",
                            location_dest_id: 2,
                            location_dest_name: "WH/Output",
                            picking_id: 1,
                            picking_name: "WH/OUT/0001"
                        },
                        {
                            id: 102,
                            product_id: 2,
                            product_name: "Producto de prueba 2",
                            sku: "PROD002",
                            barcode: "789012",
                            image_url: "https://via.placeholder.com/128",
                            qty_demand: 5,
                            qty_reserved: 5,
                            qty_done: 0,
                            picked: 0,
                            location_id: 1,
                            location_name: "WH/Stock/A-01",
                            location_dest_id: 2,
                            location_dest_name: "WH/Output",
                            picking_id: 1,
                            picking_name: "WH/OUT/0001"
                        }
                    ]
                }
            
            case "process_scan":
                return { status: "ok", line_id: params.line_id, new_picked: 5 }
            
            case "validate_operation":
                return { status: "ok", message: "Validado" }

            case "log_task_start":
                return { status: "ok" }
            
            case "process_dest_location_scan":
                return { status: "ok", new_location_name: "Ubicación Hija" }

            case "location_blocking_search":
                return [
                    { id: 1, name: "A-P02-F1-N2", complete_name: "WH/Stock/A-P02-F1-N2", is_blocked: false, block_reason_type: "", block_reason: "" },
                    { id: 2, name: "A-P01-F1-N2", complete_name: "WH/Stock/A-P01-F1-N2", is_blocked: true, block_reason_type: "ciclico", block_reason: "Bloqueado/Cíclico" }
                ];
            case "location_blocking_get_adjacent":
                return [
                    { id: 10, name: "A-P01-F1-N2", complete_name: "WH/Stock/A-P01-F1-N2", pos_offset: -1, frente_offset: 0, nivel_offset: 0 },
                    { id: 11, name: "A-P03-F1-N2", complete_name: "WH/Stock/A-P03-F1-N2", pos_offset: 1, frente_offset: 0, nivel_offset: 0 },
                    { id: 12, name: "A-P02-F2-N2", complete_name: "WH/Stock/A-P02-F2-N2", pos_offset: 0, frente_offset: 1, nivel_offset: 0 }
                ];
            case "location_blocking_block":
                return { status: "ok" };
            case "location_blocking_unblock":
                return { status: "ok" };

            default:
                break;
        }
    }
}

const FEATURE_UNAVAILABLE_MESSAGE = 'Esta función no está disponible: su complemento de WMDs no está instalado en Odoo.'

class OdooManagerMiddlewareProd extends OdooManagerMiddlewareDefinition {
    constructor() {
        super()
        // Complementos activos ({cancel: true, ...}); null = aún no se consultó /wmds/v2/features.
        this.features = null
        // `feature`: la ruta la define un complemento; solo se llama si está instalado.
        this.endpointMap = {
            features: {url: '/wmds/v2/features', method: 'POST'},
            operator_list: {url: '/wmds/v2/engine/get/operators', method: 'POST'},
            operator_roles: {url: '/wmds/v2/engine/get/operator_roles', method: 'POST'},
            save_operator: {url: '/wmds/v2/engine/post/save_operator', method: 'POST'},
            skip_log_if_manager: {url: '/wmds/v2/engine/post/skip_log_if_manager', method: 'POST'},
            ingreso: {url: '/wmds/engine/picks', method: 'POST'},
            operadores: {url: '/wmds/engine/available_operators', method: 'POST'},
            assign_pick: {url: '/wmds/v2/engine/post/pick_assign_operator', method: 'POST'},
            pick_products: {url: '/wmds/v2/engine/get/pick_products', method: 'POST'},
            pick: {url: '/wmds/v2/engine/get/picks', method: 'POST'},
            pending_tasks: {url: '/wmds/v2/engine/get/pending_tasks', method: 'POST'},
            get_barcode_url: {url: '/wmds/v2/engine/get/barcode_url', method: 'POST'},
            log_record: {url: '/wmds/v2/engine/post/log_stock_record', method: 'POST'},
            change_status: {url: '/wmds/v2/engine/post/change_wmds_status', method: 'POST'},
            validate_pick_for_batch: {url: '/wmds/v2/engine/post/validate_pick_for_batch', method: 'POST'},
            save_picks_in_batch: {url: '/wmds/v2/engine/post/save_batch', method: 'POST'},
            validate_attachment_guide: {url: '/wmds/v2/engine/post/validate_attachment_guide', method: 'POST'},
            move_to_bin: {url: '/wmds/v2/engine/post/move_to_bin', method: 'POST'},
            validate_bin: {url: '/wmds/v2/engine/post/validate_bin', method: 'POST'},
            validate_dock: {url: '/wmds/v2/engine/post/validate_dock', method: 'POST'},
            move_bin_to_dock: {url: '/wmds/v2/engine/post/move_bin_to_dock', method: 'POST'},
            block_bin: {url: '/wmds/v2/engine/post/block_bin', method: 'POST'},
            get_available_bins: {url: '/wmds/v2/engine/get/available_bins', method: 'POST'},
            pack: {url: '/wmds/v2/engine/get/pack', method: 'POST'},            assign_pack: {url: '/wmds/v2/engine/post/pick_assign_operator', method: 'POST'},
            dispatch_orders: {url: '/wmds/v2/engine/post/dispatch_packet', method: 'POST'},
            batch_pick: {url: '/wmds/v2/engine/get/batch_pick', method: 'POST'},
            batch_details: {url: '/wmds/v2/engine/get/batch_details', method: 'POST'},
            cancel_batch: {url: '/wmds/v2/engine/post/cancel_batch', method: 'POST'},
            remove_picking_from_batch: {url: '/wmds/v2/engine/post/remove_picking_from_batch', method: 'POST'},
            get_locations_by_range: {url: '/wmds/v2/engine/get/locations_by_range', method: 'POST'},
            pending_full_dispatch: {url: '/wmds/v2/engine/get/pending_full_dispatch', method: 'POST'},
            dispatch_full_items: {url: '/wmds/v2/engine/post/dispatch_full_items', method: 'POST'},
            cycle_count: {url: '/wmds/v2/engine/get/cycle_counts', method: 'POST'},
            get_cycle_count_details: {url: '/wmds/v2/engine/get/cycle_count_details', method: 'POST'},
            get_cycle_count_logs: {url: '/wmds/v2/engine/get/cycle_count_logs', method: 'POST'},
            reopen_cycle_count_wave: {url: '/wmds/v2/engine/reopen_cycle_count_wave', method: 'POST'},
            finish_cycle_count_wave: {url: '/wmds/v2/engine/finish_cycle_count_wave', method: 'POST'},
            close_cycle_count: {url: '/wmds/v2/engine/close_cycle_count', method: 'POST'},
            cancel_cycle_count: {url: '/wmds/v2/engine/cancel_cycle_count', method: 'POST'},
            create_full_cycle_count: {url: '/wmds/v2/engine/create_full_cycle_count', method: 'POST'},
            reassign_cycle_count_wave_operator: {url: '/wmds/v2/engine/reassign_cycle_count_wave_operator', method: 'POST'},
            cancel_cycle_count_wave: {url: '/wmds/v2/engine/cancel_cycle_count_wave', method: 'POST'},
            get_cycle_wave_lines: {url: '/wmds/v2/engine/get/cycle_wave_lines', method: 'POST'},
            create_waves_for_cycle: {url: '/wmds/v2/engine/create_waves_for_cycle', method: 'POST'},
            cycle_count_assigned: {url: '/wmds/v2/engine/cycle_count_assigned', method: 'POST'},
            validate_cycle_count_location: {url: '/wmds/v2/engine/validate_cycle_count_location', method: 'POST'},
            validate_cycle_count_product: {url: '/wmds/v2/engine/validate_cycle_count_product', method: 'POST'},
            log_cycle_count_line: {url: '/wmds/v2/engine/log_cycle_count_line', method: 'POST'},
            get_cycle_count_comparison: {url: '/wmds/v2/engine/get/cycle_count_comparison', method: 'POST'},
            adjust_cycle_count_stock: {url: '/wmds/v2/engine/adjust_cycle_count_stock', method: 'POST'},
            toggle_location_block: {url: '/wmds/v2/engine/toggle_location_block', method: 'POST'},
            mark_location_empty: {url: '/wmds/v2/engine/mark_location_empty', method: 'POST'},
            get_cycle_count_details_minimal: {url: '/wmds/v2/engine/get/cycle_count_details_minimal', method: 'POST'},
            download_cycle_count_excel: {url: '/wmds/v2/engine/download_cycle_count_excel', method: 'POST'},
            download_bulk_cycle_counts_excel: {url: '/wmds/v2/engine/download_bulk_cycle_counts_excel', method: 'POST'},
            get_user_role_permissions: {url: '/wmds/v2/engine/get/user_role_permissions', method: 'POST'},
            batch_type: {url: '/wmds/v2/engine/get/batch_types', method: 'POST'},
            validate_dfull_pick: {url: '/wmds/v2/engine/get/validate_dfull_pick', method: 'POST'},
            check_pack_assigned: {url: '/wmds/v2/engine/post/check_pack_assigned', method: 'POST'},
            check_bin_assigned: {url: '/wmds/v2/engine/post/check_bin_assigned', method: 'POST'},

            // BARCODE V2
            get_operation_data: {url: '/wmds/v2/barcode/get_operation_data', method: 'POST'},
            process_scan: {url: '/wmds/v2/barcode/process_scan', method: 'POST'},
            process_dest_location_scan: {url: '/wmds/v2/barcode/process_dest_location_scan', method: 'POST'},
            check_locations_have_stock: {url: '/wmds/v2/barcode/check_locations_have_stock', method: 'POST'},
            validate_operation: {url: '/wmds/v2/barcode/validate_operation', method: 'POST'},
            log_task_start: {url: '/wmds/v2/barcode/log_task_start', method: 'POST'},

            // SERGIO DISPATCH
            get_dispatch_session: {url: '/wmds/v2/engine/post/get_dispatch_session', method: 'POST'},
            save_dispatch_session_line: {url: '/wmds/v2/engine/post/save_dispatch_session_line', method: 'POST'},
            remove_dispatch_session_line: {url: '/wmds/v2/engine/post/remove_dispatch_session_line', method: 'POST'},
            mark_cancelled_shipped: {url: '/wmds/v2/engine/post/mark_cancelled_shipped', method: 'POST', feature: 'cancel'},
            clear_dispatch_session: {url: '/wmds/v2/engine/post/clear_dispatch_session', method: 'POST'},
            complete_dispatch_session: {url: '/wmds/v2/engine/post/complete_dispatch_session', method: 'POST'},
            cancel_dispatch_session: {url: '/wmds/v2/engine/post/cancel_dispatch_session', method: 'POST'},
            get_active_dispatch_sessions: {url: '/wmds/v2/engine/post/get_active_dispatch_sessions', method: 'POST'},
            print_dispatch_sheet: {url: '/wmds/v2/engine/post/print_dispatch_sheet', method: 'POST'},
            get_carrier_list: {url: '/wmds/v2/engine/post/get_carrier_list', method: 'POST'},
            validate_ei_carrier: {url: '/wmds/v2/engine/post/validate_ei_carrier', method: 'POST'},
            get_active_bins: {url: '/wmds/v2/engine/get/active_bins', method: 'POST'},
            get_active_docks: {url: '/wmds/v2/engine/get/active_docks', method: 'POST'},
            get_available_docks: {url: '/wmds/v2/engine/get/available_docks', method: 'POST'},
            get_dock_contents: {url: '/wmds/v2/engine/get/dock_contents', method: 'POST'},
            search_manual_dispatch: {url: '/wmds/v2/engine/get/search_manual_dispatch', method: 'POST'},
            get_unassigned_ful_records: {url: '/wmds/v2/engine/get/unassigned_ful_records', method: 'POST'},
            dispatch_wholesale_order: {url: '/wmds/v2/engine/post/dispatch_wholesale_order', method: 'POST'},
            print_wholesale_dispatch_sheet: {url: '/wmds/v2/engine/post/print_wholesale_dispatch_sheet', method: 'POST'},
            location_blocking_search: {url: '/wmds/v2/engine/location_blocking/search', method: 'POST'},
            location_blocking_get_adjacent: {url: '/wmds/v2/engine/location_blocking/get_adjacent', method: 'POST'},
            location_blocking_block: {url: '/wmds/v2/engine/location_blocking/block', method: 'POST'},
            location_blocking_unblock: {url: '/wmds/v2/engine/location_blocking/unblock', method: 'POST'},
            import_picks_process: {url: '/wmds/v2/import_picks/process', method: 'POST'},
            import_picks_validate_rows: {url: '/wmds/v2/import_picks/validate_rows', method: 'POST'},
            unreserve_and_reserve: {url: '/wmds/v2/picking/unreserve_and_reserve', method: 'POST'},
            import_rackeo_process: {url: '/wmds/v2/import_rackeo/process', method: 'POST'},
            import_rackeo_validate_rows: {url: '/wmds/v2/import_rackeo/validate_rows', method: 'POST'},
            import_rackeo_preview_report: {url: '/wmds/v2/import_rackeo/preview_report', method: 'POST'},
            compactacion_create: {url: '/wmds/v2/engine/compactacion/create_picking', method: 'POST'},
            compactacion_validate_origin: {url: '/wmds/v2/engine/compactacion/validate_origin_location', method: 'POST'},
            compactacion_add_lines: {url: '/wmds/v2/engine/compactacion/add_location_lines', method: 'POST'},
            compactacion_validate_dest: {url: '/wmds/v2/engine/compactacion/validate_destination_location', method: 'POST'},
            compactacion_validate_picking: {url: '/wmds/v2/engine/compactacion/validate_picking', method: 'POST'},
            order_channel_query: {url: '/wmds/v2/engine/get/order_channel_query', method: 'POST'},
            order_sla_metrics: {url: '/wmds/v2/engine/get/order_sla_metrics', method: 'POST'},
            executed_operations_metrics: {url: '/wmds/v2/engine/get/executed_operations_metrics', method: 'POST'},
            executed_operations_query: {url: '/wmds/v2/engine/get/executed_operations_query', method: 'POST'},
            sla_expiring_alerts: {url: '/wmds/v2/engine/get/sla_expiring_alerts', method: 'POST'},
            get_available_channels: {url: '/wmds/v2/engine/get/available_channels', method: 'POST'},
            get_marketplace_schedules: {url: '/wmds/v2/engine/get/marketplace_schedules', method: 'POST'},
            save_marketplace_schedule: {url: '/wmds/v2/engine/save/marketplace_schedule', method: 'POST'},
            delete_marketplace_schedule: {url: '/wmds/v2/engine/delete/marketplace_schedule', method: 'POST'},
            get_mysql_configs: {url: '/wmds/v2/engine/get/mysql_configs', method: 'POST'},
            save_mysql_config: {url: '/wmds/v2/engine/save/mysql_config', method: 'POST'},
            test_mysql_connection: {url: '/wmds/v2/engine/test/mysql_connection', method: 'POST'},
            sync_mysql_sla: {url: '/wmds/v2/engine/sync/mysql_sla', method: 'POST'},
            export_order_channel_excel: {url: '/wmds/v2/engine/export_order_channel_excel', method: 'POST'},
            reassign_sla: {url: '/wmds/v2/engine/reassign_sla', method: 'POST'},
            location_preview: {url: '/wmds/v2/engine/get/location_preview', method: 'POST'},
            universal_lookup: {url: '/wmds/v2/engine/scan/universal_lookup', method: 'POST'},
        };



    }

    setRole(role){
        super.setRole(role)
    }

    setFeatures(features){
        this.features = features
    }

    _featureUnavailable(context) {
        return { error: { code: 'feature_unavailable', message: FEATURE_UNAVAILABLE_MESSAGE, data: { debug: `Ruta: ${context}` } } };
    }

    async _fetch(endpoint, params, method) {
        console.log("Call backend")
        console.log(params)
        console.log(method)
        console.log(endpoint)
        try {
            const response = await fetch(endpoint, {
                method: method,
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    jsonrpc: "2.0",
                    params: params
                  })
            });
            if (response.status === 404) {
                // Ruta inexistente: normalmente un complemento no instalado.
                return this._featureUnavailable(endpoint);
            }
            const result = await response.json();
            console.log(result);
            return result;
        } catch (error) {
            console.error("Fetch/JSON Parse Error:", error);
            return {
                error: {
                    message: error.message || 'Error de red o al procesar la respuesta del servidor.',
                    data: { debug: error.toString() },
                    is_network_error: true
                }
            };
        }
    }

    async getFromOdoo(context, term, params={}) {
        const dynamicMap = (window.WMDSRegistry && window.WMDSRegistry.endpoints) || {};
        const endpointConfig = this.endpointMap[context] || dynamicMap[context];
        if (!endpointConfig) {
            return { error: { message: `Endpoint no configurado para: ${context}` } };
        }
        if (endpointConfig.feature && this.features && !this.features[endpointConfig.feature]) {
            return this._featureUnavailable(context);
        }

        let fetchParams;
        term = String(term).toLowerCase();

        switch (String(context)){
            case "ingreso":
                fetchParams = { type: "ingreso", name: term };
                break;
            case "operadores":
                fetchParams = { name: term };
                break;
            case "pending_tasks":
                fetchParams = {task: term, ...params};
                break;
            case "validate_pick_for_batch":
                fetchParams = { pick: term, ...params };
                break;
            case "batch_type":
                return [
                    { id: 'sale', name: 'Pedido' },
                    { id: 'full', name: 'Fulfillment' }
                ];
            default:
                fetchParams = params;
                break;
        }
        
        const result = await this._fetch(endpointConfig.url, fetchParams, endpointConfig.method);

        if (result.error) {
             return result;
        }

        if (Object.prototype.hasOwnProperty.call(result, 'result')) {
            switch(context){
                case 'get_barcode_url':
                    return result.result?.url;
                case 'operadores':
                case 'operator_roles':
                    return result.result?.results;
                default:
                    return result.result;
            }
        }
        
        return { error: { message: "Respuesta inválida del servidor (sin result ni error)." } };
    }
}

export default function OdooManagerMiddleware() {
    if(import.meta.env.VITE_ENVIRONMENT === 'DEV') {
        return new OdooManagerMiddlewareDev()
    }
    return new OdooManagerMiddlewareProd()
}