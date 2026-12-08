<template>
    <PackerView v-if="store.role.permissions.includes('WMDs Operator - Packer')" />

    <div 
        class="task-container" 
        v-else 
        @touchstart="handleTouchStart"
        @touchmove="handleTouchMove"
        @touchend="handleTouchEnd"
        ref="scrollContainer"
    >
        <div v-if="pulling" class="pull-to-refresh-indicator" :style="{ height: pullDistance + 'px', opacity: pullDistance / 100 }">
            <i class="fa fa-refresh" :class="{ 'fa-spin': refreshing }"></i>
            <span>{{ refreshing ? 'Actualizando...' : 'Tire para actualizar' }}</span>
        </div>
        <div class="welcome-section">
            <h3 class="welcome-header">Bienvenido {{ store.role.user }}</h3>
            <div v-if="store.role.packer_barcode_image" class="operator-barcode">
                <img :src="'data:image/png;base64,' + store.role.packer_barcode_image" alt="My Barcode" />
                <span class="barcode-text">{{ store.role.packer_uuid }}</span>
            </div>
        </div>
        
        <div class="cards-grid">
            <Card 
                v-for="task in filteredTasks" 
                :key="task.id" 
                :class="['task-card', { 'card-expanded': expandedKeys[task.id + '-root'] }]" 
                @click="handleTaskClick(task)"
            >
                <template #title>
                    <div class="card-header-flex">
                        <span>{{ task.title }}</span>
                        <i v-if="hasChildren(task)" :class="['fa', expandedKeys[task.id + '-root'] ? 'fa-chevron-up' : 'fa-chevron-down', 'state-icon']"></i>
                    </div>
                </template> 
                <template #subtitle>{{ task.description }}</template>

                <template #content v-if="task.assigned.length > 0 && !task.view">
                    <div class="flex flex-column gap-3">
                        <span class="pending-badge">
                            {{ getFilteredCount(task) }} pendientes
                            <small v-if="task.assigned[0].children.length > 60" class="text-secondary block">
                                (Mostrando 60 de {{ task.assigned[0].children.length }})
                            </small>
                        </span>
                        <div v-if="expandedKeys[task.id + '-root']" class="search-wrapper">
                            <span class="p-input-icon-left w-full">
                                <i class="fa fa-search" />
                                <InputText 
                                    v-model="searchQueries[task.id]" 
                                    placeholder="Buscar por PO o ubicación..." 
                                    class="p-inputtext-sm w-full"
                                    @click.stop
                                    @focus="activateLocalInputMode"
                                    @input="resetLocalInputTimer"
                                    @keydown="resetLocalInputTimer"
                                />
                            </span>
                        </div>
                    </div>
                </template>
                <template #content v-else-if="task.assigned.length === 0 && !task.view">
                    <span class="pending-badge">Sin pendientes</span>
                </template>

                <template #footer>
                    <div v-if="hasChildren(task)">
                        <Tree
                            v-show="expandedKeys[task.id + '-root']"
                            :value="getFilteredAssigned(task)"
                            selectionMode="single"
                            v-model:selectionKeys="current_task[task.id]"
                            v-model:expandedKeys="expandedKeys"
                            @node-select="(node) => openTask(node.pick, task.id, node.key)"
                            @click.stop
                            class="full-width"
                        />
                        <div v-if="!expandedKeys[task.id + '-root']" class="expand-hint">
                            <i class="fa fa-hand-pointer-o"></i> Toca para ver detalle
                        </div>
                    </div>
                    <div v-else-if="task.view" class="custom-view-btn">
                        {{ task.label }}
                    </div>
                    <div v-else class="empty-tasks">
                        Sin tareas asignadas
                    </div>
                </template>
            </Card>
        </div>

        <!-- Universal Invisible Laser Scanner Input -->
        <input 
            ref="invisibleLaserInput"
            type="text" 
            v-model="laserInput" 
            @keydown.enter.prevent="handleLaserEnter"
            @paste="handleInputPaste"
            @input="handleInputChange"
            @blur="keepFocus"
            class="hidden-universal-laser"
            tabindex="-1"
            autocomplete="off"
        />

        <!-- Universal Lookup Modal -->
        <UniversalLookupModal
            v-model:visible="lookupModalVisible"
            :result="lookupResult"
            :loading="isSearchingLookup"
            @closed="onLookupModalClosed"
        />

        <div class="logout-wrapper">
            <LogoutComponent class="logout-btn-60" />
        </div>
    </div>
</template>

<script>
import Card from "primevue/card";
import Tree from "primevue/tree";
import InputText from "primevue/inputtext";
import PackerView from "./PackerView.vue";
import CycleCountOperator from "./CycleCountOperator.vue";
import LogoutComponent from "../RolePicker/LogoutComponent.vue";
import UniversalLookupModal from "./UniversalLookupModal.vue";
import { useGeneralStore } from "../../store/index";

export default {
    name: "OperatorComponent",
    components: { Card, Tree, InputText, LogoutComponent, PackerView, CycleCountOperator, UniversalLookupModal },

    data() {
        return {
            store: useGeneralStore(),
            current_task: {},
            expandedKeys: {},
            searchQueries: {},
            laserInput: '',
            barcodeBuffer: '',
            lastBarcodeKeyTime: 0,
            lookupModalVisible: false,
            lookupResult: null,
            isSearchingLookup: false,
            isLocalInputActive: false,
            localInputTimer: null,
            taskDefinitions: [
                { id: "ingresos", title: "Recepciones", description: "Validación de ingresos.", fetch: true, label: "Abiertas", permission: "WMDs Operator - Reception", buttons_to_add: false, buttons_to_subtract: true, stock_input_add: true, backorder: true, extra_products: false, res_model: 'stock.picking', scan_source: false, scan_dest: false, any_source: true, any_dest: true, check_empty_dest_location: false, require_product_scan: true },
                { id: "acomodo", title: "Rackeo", description: "Acomodo de productos.", fetch: true, label: "Abiertos", permission: "WMDs Operator - Forklift operator", buttons_to_add: true, buttons_to_subtract: true, stock_input_add: false, backorder: true, extra_products: false, res_model: 'stock.picking', scan_source: false, scan_dest: true, any_source: true, any_dest: true, check_empty_dest_location: true, require_product_scan: true },
                { id: "batch_pick", title: "Plan de pickeo", description: "Plan de pickeo", fetch: true, label: "Asignados", permission: "WMDs Operator - Picker", buttons_to_add: true, buttons_to_subtract: true, stock_input_add: false, backorder: false, extra_products: false, res_model: 'stock.picking.batch', post_validate: 'post_batch_validate', scan_source: true, scan_dest: false, any_source: false, any_dest: false, check_empty_dest_location: false },
                { id: "block_bin", title: "Bloquear BIN", description: "Escanear y bloquear un BIN", fetch: false, label: "Bloquear", view: "BlockBinComponent", permission: "WMDs Operator - Picker" },
                { id: "bin", title:"BIN", description:"Ingresar a BIN", fetch: false, label: "Registrar", view: "BinComponent", permission: "WMDs Operator - BIN" },
                { id: "dock", title:"DOCK", description:"Trasladar a DOCK", fetch: false, label: "Registrar", view: "DockComponent", permission: "WMDs Operator - DOCK" },
                { id: "dispatch", title:"Despacho", description:"Entrega paquetera", fetch: false, label: "Registrar", view: "DispatchComponent", permission: "WMDs Operator - Dispatch" },
                { id: "dispatch_ful", title:"Despacho Fulfillment y Mayoreo", description:"Entrega a paquetería de órdenes fulfillment y de mayoreo", fetch: false, label: "Escanear WH/DFUL o SO", view: "DispatchComponentFul", permission: "WMDs Operator - Dispatch", context: "open_dfull_operation", instructions: "Escanea la operación WH/DFUL/xxxx o la SO de mayoreo para comenzar", buttons_to_add: true, buttons_to_subtract: true, stock_input_add: false, backorder: true, extra_products: false, res_model: 'stock.picking', scan_source: true, scan_dest: false, any_source: true, any_dest: true, check_empty_dest_location: false },
                { id: "cycle_count_assigned", title: "Conteo cíclico", description: "Conteo de inventario por ubicación", fetch: true, label: "Asignados", permission: "WMDs Operator - Stock Counter" },
                { id: "reabastecimiento", title: "Reabastecimiento/Traslado", description: "Traslados internos entre ubicaciones de almacen", fetch: true, label: "Abiertos", permission: "WMDs Operator - Replenishment", buttons_to_add: true, buttons_to_subtract: true, stock_input_add: false, backorder: true, extra_products: false, res_model: 'stock.picking', scan_source: true, scan_dest: true, any_source: true, any_dest: true, check_empty_dest_location: false },
                { id: "devoluciones", title: "Devoluciones", description: "Manejo de retornos", fetch: true, label: "Asignados", permission: "WMDs Operator - Replenishment", buttons_to_add: true, buttons_to_subtract: true, backorder: true, extra_products: false, res_model: 'stock.picking', scan_source: false, scan_dest: true, any_source: true, any_dest: true, check_empty_dest_location: false },
                { id: "merma", title: "Merma", description: "Traslado a Merma", fetch: true, label: "Abiertos", permission: "WMDs Operator - Merma", buttons_to_add: true, buttons_to_subtract: true, stock_input_add: false, backorder: true, extra_products: false, res_model: 'stock.picking', scan_source: true, scan_dest: true, any_source: true, any_dest: true, check_empty_dest_location: false },
                { id: "cancelacion", title: "Cancelación", description: "Traslado de Cancelaciones", fetch: true, label: "Abiertos", permission: "WMDs Operator - Cancelación", buttons_to_add: true, buttons_to_subtract: true, stock_input_add: false, backorder: true, extra_products: false, res_model: 'stock.picking', scan_source: true, scan_dest: true, any_source: true, any_dest: true, check_empty_dest_location: false },
                { id: "compactacion", title: "Compactación", description: "Pasar productos de ubicación A, B, C a D", fetch: false, label: "Iniciar", view: "CompactionComponent", permission: "WMDs Operator - Compactación" }
            ],

            tasks: [],
            // Pull to refresh state
            startY: 0,
            pullDistance: 0,
            pulling: false,
            refreshing: false,
            maxPullDistance: 100
        };
    },

    computed: {
        filteredTasks() {
            const perms = this.store.role.permissions || [];
            const featureOk = (t) => !t.feature || this.store.hasFeature(t.feature);
            if (perms.includes('WMDs Manager')) return this.tasks.filter(featureOk);
            return this.tasks.filter(t => featureOk(t) && (!t.permission || perms.includes(t.permission)));
        }
    },

    async mounted() {
        window.addEventListener('keydown', this.handleGlobalKeydown);
        window.addEventListener('paste', this.handleGlobalPaste);
        window.addEventListener('focusin', this.handleGlobalFocusIn);
        this.$nextTick(() => {
            this.focusLaserInput();
        });
        await this.loadTasks();
    },

    beforeUnmount() {
        window.removeEventListener('keydown', this.handleGlobalKeydown);
        window.removeEventListener('paste', this.handleGlobalPaste);
        window.removeEventListener('focusin', this.handleGlobalFocusIn);
        if (this.localInputTimer) {
            clearTimeout(this.localInputTimer);
            this.localInputTimer = null;
        }
    },

    methods: {
        activateLocalInputMode() {
            this.isLocalInputActive = true;
            this.resetLocalInputTimer();
        },
        resetLocalInputTimer() {
            if (this.localInputTimer) {
                clearTimeout(this.localInputTimer);
            }
            // 45 segundos de focus ininterrumpido en input local
            this.localInputTimer = setTimeout(() => {
                this.deactivateLocalInputMode();
            }, 45000);
        },
        deactivateLocalInputMode() {
            if (this.localInputTimer) {
                clearTimeout(this.localInputTimer);
                this.localInputTimer = null;
            }
            this.isLocalInputActive = false;
            const active = document.activeElement;
            if (active && active !== document.body && active !== this.$refs.invisibleLaserInput) {
                const tag = active.tagName ? active.tagName.toLowerCase() : '';
                if (tag === 'input' || tag === 'textarea' || active.isContentEditable) {
                    active.blur();
                }
            }
            this.$nextTick(() => {
                this.focusLaserInput();
            });
        },
        handleGlobalFocusIn(e) {
            const target = e.target;
            if (target && target !== this.$refs.invisibleLaserInput) {
                const tag = target.tagName ? target.tagName.toLowerCase() : '';
                if (tag === 'input' || tag === 'textarea' || target.isContentEditable) {
                    this.activateLocalInputMode();
                }
            }
        },
        handleGlobalPaste(e) {
            if (this.lookupModalVisible) return;
            if (this.isLocalInputActive) {
                this.resetLocalInputTimer();
                return;
            }
            const active = document.activeElement;
            if (active && active !== this.$refs.invisibleLaserInput && active !== document.body) {
                const tag = active.tagName ? active.tagName.toLowerCase() : '';
                if (tag === 'input' || tag === 'textarea' || active.isContentEditable) {
                    this.activateLocalInputMode();
                    return;
                }
            }
            const pastedText = (e.clipboardData || window.clipboardData)?.getData('text') || '';
            const code = pastedText.trim();
            if (code) {
                e.preventDefault();
                this.barcodeBuffer = '';
                this.laserInput = '';
                this.processUniversalScan(code);
            }
        },
        handleInputPaste(e) {
            const pastedText = (e.clipboardData || window.clipboardData)?.getData('text') || '';
            const code = pastedText.trim();
            if (code) {
                e.preventDefault();
                this.barcodeBuffer = '';
                this.laserInput = '';
                this.processUniversalScan(code);
            }
        },
        handleInputChange() {
            this.$nextTick(() => {
                if (this.laserInput && this.laserInput.trim().length > 2) {
                    if (this.inputDebounceTimer) clearTimeout(this.inputDebounceTimer);
                    this.inputDebounceTimer = setTimeout(() => {
                        if (this.laserInput && !this.lookupModalVisible) {
                            const code = this.laserInput.trim();
                            this.laserInput = '';
                            this.barcodeBuffer = '';
                            this.processUniversalScan(code);
                        }
                    }, 100);
                }
            });
        },
        focusLaserInput() {
            if (this.lookupModalVisible || this.isLocalInputActive) return;
            const active = document.activeElement;
            if (active && active !== this.$refs.invisibleLaserInput && active !== document.body) {
                const tag = active.tagName ? active.tagName.toLowerCase() : '';
                if (tag === 'input' || tag === 'textarea' || active.isContentEditable) {
                    return;
                }
            }
            if (this.$refs.invisibleLaserInput) {
                this.$refs.invisibleLaserInput.focus();
            }
        },
        keepFocus() {
            if (this.isLocalInputActive || this.lookupModalVisible) return;
            setTimeout(() => {
                if (this.isLocalInputActive || this.lookupModalVisible) return;
                const active = document.activeElement;
                if (active && active !== this.$refs.invisibleLaserInput && active !== document.body) {
                    const tag = active.tagName ? active.tagName.toLowerCase() : '';
                    if (tag === 'input' || tag === 'textarea' || active.isContentEditable) {
                        return;
                    }
                }
                this.focusLaserInput();
            }, 60);
        },
        handleGlobalKeydown(e) {
            if (this.lookupModalVisible) return;

            if (this.isLocalInputActive) {
                this.resetLocalInputTimer();
                return;
            }

            const active = document.activeElement;
            if (active && active !== this.$refs.invisibleLaserInput && active !== document.body) {
                const tag = active.tagName ? active.tagName.toLowerCase() : '';
                if (tag === 'input' || tag === 'textarea' || active.isContentEditable) {
                    this.activateLocalInputMode();
                    return;
                }
            }

            const now = Date.now();

            if (e.key === 'Enter' || e.keyCode === 13) {
                const code = (this.barcodeBuffer || this.laserInput || '').trim();
                this.barcodeBuffer = '';
                this.laserInput = '';
                if (code) {
                    e.preventDefault();
                    e.stopPropagation();
                    this.processUniversalScan(code);
                }
                return;
            }

            // Rapid laser keystrokes accumulation into buffer
            if (e.key && e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) {
                if (now - this.lastBarcodeKeyTime > 300) {
                    this.barcodeBuffer = '';
                }
                this.barcodeBuffer += e.key;
                this.lastBarcodeKeyTime = now;
            }

            if (document.activeElement !== this.$refs.invisibleLaserInput) {
                this.focusLaserInput();
            }
        },
        handleLaserEnter() {
            const code = (this.laserInput || this.barcodeBuffer || '').trim();
            this.laserInput = '';
            this.barcodeBuffer = '';
            if (code) {
                this.processUniversalScan(code);
            }
        },
        async processUniversalScan(barcode) {
            if (!barcode || this.isSearchingLookup) return;
            this.isSearchingLookup = true;
            try {
                let cleanBarcode = barcode;
                // Si el QR viene en JSON como {"name": "10"}
                if (typeof barcode === 'string' && barcode.trim().startsWith('{')) {
                    try {
                        const parsed = JSON.parse(barcode.trim());
                        if (parsed && (parsed.name || parsed.bin || parsed.dock || parsed.barcode || parsed.location)) {
                            cleanBarcode = String(parsed.name || parsed.bin || parsed.dock || parsed.barcode || parsed.location);
                        }
                    } catch (e) {
                        // ignore
                    }
                }
                const clientTimeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
                const res = await this.store.callOdoo("universal_lookup", "", {
                    barcode: cleanBarcode,
                    raw_barcode: barcode,
                    tz: clientTimeZone
                });

                if (res && res.status === 'success') {
                    this.lookupResult = res;
                    this.lookupModalVisible = true;
                } else {
                    this.store.toast?.add({
                        severity: "warn",
                        summary: "Código no reconocido",
                        detail: res?.message || `No se encontró coincidencia para: ${barcode}`,
                        life: 3500
                    });
                }
            } catch (err) {
                console.error("Error en universal_lookup:", err);
                this.store.toast?.add({
                    severity: "error",
                    summary: "Error de consulta",
                    detail: err.message || "Ocurrió un error al procesar el código.",
                    life: 3000
                });
            } finally {
                this.isSearchingLookup = false;
            }
        },
        onLookupModalClosed() {
            this.lookupResult = null;
            this.barcodeBuffer = '';
            this.laserInput = '';
            this.$nextTick(() => {
                this.focusLaserInput();
            });
        },
        async loadTasks() {
            const clientTimeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;

            const extraTasks = (window.WMDSRegistry && window.WMDSRegistry.operatorTasks) || [];
            this.tasks = [...this.taskDefinitions, ...extraTasks].map(t => ({
                ...t,
                assigned: [{ key: `${t.id}-root`, label: t.label, selectable: false, children: [] }]
            }));

            const fetchPromises = this.filteredTasks
                .filter(t => t.fetch)
                .map(async (task) => {
                    let data = null;
                    if(task.id==="cycle_count_assigned"){
                        data = await this.store.callOdoo(task.id, "" , { 
                                email: this.store.role.email,
                                tz: clientTimeZone 
                            });
                    } else {
                        data = await this.store.callOdoo("pending_tasks", task.id, { 
                            email: this.store.role.email,
                            tz: clientTimeZone 
                        });
                    }

                    if (Array.isArray(data)) {
                        task.assigned[0].children = data.map((p, i) => ({
                                key: p.key || `${task.id}-${i}`,
                                label: p.label || p,
                                data: p.data || p,
                                pick: p.pick || p,
                                leaf: true
                        }));
                    } else {
                        task.assigned[0].children = [];
                    }
                    
                });
            await Promise.all(fetchPromises);
        },
        handleTouchStart(e) {
            if (this.$refs.scrollContainer.scrollTop === 0) {
                this.startY = e.touches[0].pageY;
                this.pulling = true;
            }
        },
        handleTouchMove(e) {
            if (!this.pulling || this.refreshing) return;
            const currentY = e.touches[0].pageY;
            const diff = currentY - this.startY;
            if (diff > 0) {
                this.pullDistance = Math.min(diff, this.maxPullDistance);
                if (diff > 10) e.preventDefault(); // Prevent native scroll
            }
        },
        async handleTouchEnd() {
            if (!this.pulling) return;
            if (this.pullDistance >= 60) {
                this.refreshing = true;
                await this.loadTasks();
                this.refreshing = false;
            }
            this.pulling = false;
            this.pullDistance = 0;
        },
        toggleTree(taskId) {
            const rootKey = `${taskId}-root`;
            const newExpanded = { ...this.expandedKeys };
            if (newExpanded[rootKey]) {
                delete newExpanded[rootKey];
            } else {
                newExpanded[rootKey] = true;
            }
            this.expandedKeys = newExpanded;
        },
        getFilteredCount(task) {
            if (!task.assigned || task.assigned.length === 0) return 0;
            const searchQuery = (this.searchQueries[task.id] || '').toLowerCase().trim();
            const allChildren = task.assigned[0].children;
            if (!searchQuery) return allChildren.length;
            return allChildren.filter(c => c.label.toLowerCase().includes(searchQuery)).length;
        },
        getFilteredAssigned(task) {
            if (!task.assigned || task.assigned.length === 0) return [];
            const searchQuery = (this.searchQueries[task.id] || '').toLowerCase().trim();
            const allChildren = task.assigned[0].children;
            
            let filteredChildren = allChildren;
            if (searchQuery) {
                filteredChildren = allChildren.filter(c => 
                    c.label.toLowerCase().includes(searchQuery)
                );
            }

            // Limit to 60 results
            const displayedChildren = filteredChildren.slice(0, 60);
            
            return [{
                ...task.assigned[0],
                children: displayedChildren
            }];
        },
        hasChildren(task) {
            return task.assigned?.[0]?.children?.length > 0;
        },
        async openTask(pick, task_id, record_id=null) {
            const taskDef = this.taskDefinitions.find(t => t.id === task_id);
            
            // Log task start
            this.store.callOdoo("log_task_start", "", {
                res_id: record_id,
                res_model: taskDef?.res_model,
                operator_email: this.store.role.email,
                task_title: taskDef?.title || pick
            });

            if (task_id === "cycle_count_assigned") {
                this.store.mandatory_uncompleted.component_props = { cc_id: record_id };
                this.store.mandatory_uncompleted.component = "CycleCountOperator";
                this.store.mandatory_uncompleted.user = this.store.role.email;
                this.store.mandatory_uncompleted.loadToStorage();
            } else if (taskDef && taskDef.res_model) {
                this.store.mandatory_uncompleted.component = "BarcodeOperationComponent";
                this.store.mandatory_uncompleted.component_props = {
                    res_id: record_id,
                    res_model: taskDef.res_model,
                    config: {
                        task_id: task_id,
                        buttons_to_add: taskDef.buttons_to_add,
                        buttons_to_subtract: taskDef.buttons_to_subtract,
                        stock_input_add: taskDef.stock_input_add,
                        extra_products: taskDef.extra_products,
                        backorder: taskDef.backorder,
                        post_validate: taskDef.post_validate,
                        scan_source: taskDef.scan_source,
                        scan_dest: taskDef.scan_dest,
                        any_source: taskDef.any_source,
                        any_dest: taskDef.any_dest,
                        check_empty_dest_location: taskDef.check_empty_dest_location,
                        require_product_scan: Boolean(taskDef.require_product_scan)
                    }
                };
                this.store.mandatory_uncompleted.user = this.store.role.email;
                this.store.mandatory_uncompleted.loadToStorage();
            } else {
                const url = await this.store.callOdoo("get_barcode_url", "", { pick_name: pick });
                window.location.href = url;
            }
        },
        handleTaskClick(task) {
            if (task.view) {
                this.createView(task);
            } else if (this.hasChildren(task)) {
                this.toggleTree(task.id);
            }
        },
        createView(task){
            // Log task start for view
            this.store.callOdoo("log_task_start", "", {
                operator_email: this.store.role.email,
                task_title: task.title
            });

            this.store.mandatory_uncompleted.component = task.view;
            this.store.mandatory_uncompleted.component_props = {
                context: task.context,
                instructions: task.instructions,
                extra_data: task,
                can_close: true
            };
            this.store.mandatory_uncompleted.user = this.store.role.email;
            this.store.mandatory_uncompleted.loadToStorage();
        }
    }
};
</script>

<style scoped>
.task-container {
    overflow-y: auto; 
    padding: 1em; 
    padding-bottom: 5rem;
    width: 100%; 
    height: 100%; 
    display: flex; 
    flex-direction: column;
    position: relative;
    overscroll-behavior-y: contain;
    background: #fff;
}

.pull-to-refresh-indicator {
    position: absolute;
    top: 0;
    left: 0;
    width: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    background: rgba(59, 130, 246, 0.1);
    color: #3B82F6;
    z-index: 10;
    transition: height 0.1s ease;
    font-size: 0.8rem;
    font-weight: bold;
    gap: 5px;
}

.pull-to-refresh-indicator i {
    font-size: 1.2rem;
}

.welcome-section {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0 1rem;
    margin-bottom: 1rem;
}

.welcome-header { 
    margin: 0; 
}

.operator-barcode {
    display: flex;
    flex-direction: column;
    align-items: center;
    background: white;
    padding: 10px;
    border-radius: 8px;
    border: 1px solid #e2e8f0;
}

.operator-barcode img {
    height: 60px;
    width: auto;
    object-fit: contain;
}

.barcode-text {
    font-size: 0.8rem;
    font-weight: bold;
    color: #475569;
    margin-top: 4px;
}

.cards-grid {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 20px;
    padding: 20px;
}
.card-header-flex {
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
}

.state-icon {
    font-size: 0.9rem;
    color: #94a3b8;
    transition: transform 0.2s;
}

.task-card {
    width: 25%;
    min-width: 280px;
    cursor: pointer;
    transition: all 0.3s ease;
    margin: 1em;
}

.card-expanded {
    box-shadow: 0 8px 24px rgba(0,0,0,0.2) !important;
    border-left: 4px solid #3B82F6;
}

.expand-hint {
    text-align: center;
    font-size: 0.8rem;
    color: #3B82F6;
    padding: 10px;
    background: #f8fafc;
    border-radius: 4px;
    border: 1px dashed #cbd5e1;
}

.task-card:hover {
    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
}

.pending-badge { 
    font-style: italic; 
    color: red; 
}

.empty-tasks { 
    padding: 1em; 
    color: #666; 
    font-style: italic; 
}

.full-width { 
    width: 100%; 
}

.logout-wrapper {
    display: flex;
    justify-content: center;
    width: 100%;
    margin-top: 2rem;
}

.logout-btn-60 {
    width: 60% !important;
}

.custom-view-btn {
    background: #3B82F6;
    color: white;
    text-align: center;
    padding: 10px;
    border-radius: 5px;
    cursor: pointer;
}

.search-wrapper {
    margin-top: 5px;
}

.p-input-icon-left {
    position: relative;
    display: inline-block;
}

.p-input-icon-left i {
    position: absolute;
    top: 50%;
    margin-top: -0.5rem;
    left: 0.75rem;
    color: #94a3b8;
}

.p-input-icon-left .p-inputtext {
    padding-left: 2.5rem;
}

.hidden-universal-laser {
    position: fixed;
    top: 0;
    left: 0;
    opacity: 0;
    width: 1px;
    height: 1px;
    border: none;
    outline: none;
    padding: 0;
    margin: 0;
    z-index: 100;
}
</style>