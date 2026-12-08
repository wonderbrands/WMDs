<template>
  <article class="main_manager_screen">
    <ListView v-if="['ingreso', 'ingresos', 'disponibilizar', 'traslado', 'pick', 'pack', 'devolucion', 'resurtido', 'batch_pick', 'cycle_count', 'operator_list'].includes(store.main_manager_screen.value)"/>
    <ManualDispatch v-else-if="store.main_manager_screen.value === 'manual_dispatch'" />
    <UnassignedBins v-else-if="store.main_manager_screen.value === 'unassigned_bins'" />
    <LocationBlocking v-else-if="store.main_manager_screen.value === 'location_blocking'" />
    <LocationUnblocking v-else-if="store.main_manager_screen.value === 'location_unblocking'" />
    <ImportRackeoHelper v-else-if="store.main_manager_screen.value === 'rackeo_import' && store.hasFeature('rackeo_import')" />
    <OrderChannelView v-else-if="store.main_manager_screen && store.main_manager_screen.value === 'order_channel'" />
    <component v-else-if="dynamicManagerComponent" :is="dynamicManagerComponent" />
    <div v-else class="home-screen">
        <h1>Bienvenido al WMDs Manager</h1>
        <p>Selecciona una opción del menú lateral para comenzar.</p>
    </div>
  </article>
</template>

<script >
    import { useGeneralStore } from "../../store/index"
    import ListView from './ListView.vue'
    import ManualDispatch from './ManualDispatch.vue'
    import UnassignedBins from './UnassignedBins.vue'
    import LocationBlocking from './LocationBlocking.vue'
    import LocationUnblocking from './LocationUnblocking.vue'
    import ImportRackeoHelper from '../Forms/ImportRackeoHelper.vue'
    import OrderChannelView from './OrderChannelView.vue'
    export default {
      name: 'MainManagerScreen',

      data() {
          return {
              store: useGeneralStore(),
          };
      },

      computed: {
          dynamicManagerComponent() {
              const key = this.store.main_manager_screen && this.store.main_manager_screen.value;
              const comps = (window.WMDSRegistry && window.WMDSRegistry.managerComponents) || {};
              return key && comps[key] ? comps[key] : null;
          }
      },

      mounted() {
      },

      methods: {
          
      },
      components: {
          ListView,
          ManualDispatch,
          UnassignedBins,
          LocationBlocking,
          LocationUnblocking,
          ImportRackeoHelper,
          OrderChannelView
      }
    }
</script>


<style scoped>
.main_manager_screen {
    width: 100%;
    height: 100%;
    padding: 25px;
    display: flex;
    flex-direction: column;
    align-items: center;
}

.home-screen {
    text-align: center;
    margin-top: 5rem;
}
</style>