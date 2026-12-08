<template>
  <Toast />
  <BufferStatusWidget />
  <LoadingComponent v-if="store.loading" />

  <component 
    v-if="store.mandatory_uncompleted && store.mandatory_uncompleted.component"
    :is="store.mandatory_uncompleted.component"
    v-bind="store.mandatory_uncompleted.component_props"
  />

  <QRScannerComponent 
    v-else-if="!role.is_identified"
    instructions="Escanea tu QR para iniciar sesión"
    :can_close="false"
    :onScan="handleUserScan" 
  />

  <component 
    v-else
    :is="currentScreenComponent" 
  />
</template>



<script>
import { nextTick } from "vue"
import Toast from 'primevue/toast';
import LoadingComponent from "./components/LoadingComponent/LoadingComponent.vue"
import RolePicker from "./components/RolePicker/RolePicker.vue"
import ManagerComponent from "./components/ManagerComponent/ManagerComponent.vue"
import OperatorComponent from "./components/OperatorComponent/OperatorComponent.vue"
import QRScannerComponent from "./components/QRScannerComponent/QRScannerComponent.vue"
import BarcodeScannerComponent from "./components/QRScannerComponent/BarcodeScannerComponent.vue"
import LogoutComponent from "./components/RolePicker/LogoutComponent.vue"
import BinComponent  from "./components/OperatorComponent/BinComponent.vue"
import DockComponent  from "./components/OperatorComponent/DockComponent.vue"
import DispatchComponent  from "./components/OperatorComponent/DispatchComponent.vue"
import DispatchComponentFul  from "./components/OperatorComponent/DispatchComponentFul.vue"
import BarcodeOperationComponent from "./components/OperatorComponent/BarcodeOperationComponent.vue"
import CycleCountOperator from "./components/OperatorComponent/CycleCountOperator.vue"
import CompactionComponent from "./components/OperatorComponent/CompactionComponent.vue"
import BlockBinComponent from "./components/OperatorComponent/BlockBinComponent.vue"
import LocationPreviewComponent from "./components/OperatorComponent/LocationPreviewComponent.vue"
import BufferStatusWidget from "./components/Common/BufferStatusWidget.vue"

import { useGeneralStore } from "./store/index"
import { initLocalDb } from "./services/localDb"
import { scanQueueWorker } from "./services/scanQueueWorker"

export default {
  name: 'App',
  components: {
    Toast,
    BufferStatusWidget,
    LoadingComponent,
    RolePicker,
    ManagerComponent,
    OperatorComponent,
    QRScannerComponent,
    BarcodeScannerComponent,
    LogoutComponent,
    BinComponent,
    DockComponent,
    DispatchComponent,
    DispatchComponentFul,
    BarcodeOperationComponent,
    CycleCountOperator,
    CompactionComponent,
    BlockBinComponent,
    LocationPreviewComponent
  },



  data() {
    return {
      store: useGeneralStore()
    }
  },
  methods: {
    async handleUserScan(data) {
        try {
            this.store.loading = true;
            await this.store.role.getUserFromServer(data);
            if (this.store.role.is_identified && !this.store.current_screen) {
                this.store.setCurrentScreen('role_picker');
            }
        } catch (e) {
            this.$toast.add({ severity: 'error', summary: 'Error de Autenticación', detail: 'No se pudo identificar al usuario. Verifique el código QR.', life: 4000 });
        } finally {
            this.store.loading = false;
        }
    },
    restorePersistedUser(){
      const persisted = window.sessionStorage.getItem("wmds_logged_user");
      if (persisted) {
        try {
          const json_persisted = JSON.parse(persisted);
          Object.assign(this.role, json_persisted);
        } catch (e) {
          this.$toast.add({ severity: 'error', summary: 'Error de Sesión', detail: 'No se pudo recuperar la sesión anterior.', life: 3000 });
          console.error("Error al restaurar sesión:", e);
        }
      }
    },
    async skipLogIfManager(){
      let response = await this.store.callOdoo("skip_log_if_manager", "", "");
      let is_manager = response.is_manager
      let json_user = response.json_user

      if (is_manager){
        await this.handleUserScan(json_user);
      }
    }
  },

  computed: {
    role() {
      return this.store.role
    },
    currentScreenComponent() {
      const screens = {
        role_picker: 'RolePicker',
        manager_screen: 'ManagerComponent',
        operator_screen: 'OperatorComponent'
      }
      if (window.WMDSRegistry && window.WMDSRegistry.screens[this.store.current_screen]) {
        return window.WMDSRegistry.screens[this.store.current_screen];
      }
      return screens[this.store.current_screen] || this.store.current_screen;
    }
  },
  beforeMount() {
    this.restorePersistedUser();
  },
  async mounted() {
    // Sin await: no retrasa el arranque; si falla, las rutas de complementos se intentan igual.
    this.store.loadFeatures();
    await initLocalDb();
    await scanQueueWorker.init(this.store);
    if (this.store.mandatory_uncompleted && typeof this.store.mandatory_uncompleted.loadFromStorage === 'function') {
        this.store.mandatory_uncompleted.loadFromStorage(this.role);
    }

    if (this.store.mandatory_uncompleted && this.store.mandatory_uncompleted.component) {
        await this.store.executeBeforeMount();
    }

    if (this.store.mandatory_uncompleted && this.store.mandatory_uncompleted.screen) {
        this.store.setCurrentScreen(this.store.mandatory_uncompleted.screen);
        return;
    }


    if (!this.store.role.is_identified) {
        this.store.loading = true;
        try {
            await this.skipLogIfManager();
        } finally {
            this.store.loading = false;
        }
    } else if (!this.store.current_screen) {
        this.store.setCurrentScreen('role_picker');
    }
  },
  watch: {
    "store.current_screen"(newVal) {
      if (newVal === "operator_screen") {
        nextTick(() => {
          this.store.loading = false
        })
      }
    }
  }
}
</script>

<style>
* {
    scrollbar-width: thin;
    scrollbar-color: rgba(0,0,0,.3) transparent;
}

#app {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  margin: 0px;
  padding: 0px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

#wmds-app {
    height: 100%;
    position: relative;
    width: 100%;
    overflow: hidden;
}

*, *::before, *::after {
    box-sizing: border-box;
}

:root {
    --p-button-primary-color: #000 !important;
    margin: 0px;
    padding: 0px;
}

body{
    margin: 0px;
    padding: 0px;
}

/* Mobile Toast Overrides */
@media screen and (max-width: 768px) {
    .p-toast {
        width: 90vw !important;
        left: 5vw !important;
        right: 5vw !important;
    }
}
</style>