const existing = window.WMDSRegistry || {};

const registry = {
    screens: existing.screens || {},
    operatorTasks: existing.operatorTasks || [],
    managerScreens: existing.managerScreens || {},
    managerComponents: existing.managerComponents || {},
    endpoints: existing.endpoints || {},
    // Componentes del núcleo que los complementos pueden heredar (extends).
    components: existing.components || {},
    _app: existing._app || null,

    registerScreen(key, component) {
        this.screens[key] = component;
        if (this._app && component) {
            this._app.component(key, component);
        }
    },

    registerOperatorTask(taskDef) {
        const idx = this.operatorTasks.findIndex(t => t.id === taskDef.id);
        if (idx >= 0) {
            this.operatorTasks[idx] = taskDef;
        } else {
            this.operatorTasks.push(taskDef);
        }
    },

    registerManagerScreen(key, screenDef, component) {
        this.managerScreens[key] = screenDef;
        if (component) {
            this.managerComponents[key] = component;
            if (this._app) {
                this._app.component(`mgr_${key}`, component);
            }
        }
    },

    registerEndpoints(endpointMap) {
        Object.assign(this.endpoints, endpointMap || {});
    },
};

window.WMDSRegistry = registry;
export default registry;
