import * as Vue from 'vue'
import { createApp } from 'vue'
import PrimeVue from 'primevue/config'
import { createPinia } from 'pinia'
import { definePreset } from '@primeuix/themes'
import Aura from '@primeuix/themes/aura'
import App from './App.vue'
import QrScanner from 'qr-scanner'
import Quagga from 'quagga';
import ToastService from 'primevue/toastservice';
import registry from './registry';
import BarcodeScannerComponent from './components/QRScannerComponent/BarcodeScannerComponent.vue';
import QRScannerComponent from './components/QRScannerComponent/QRScannerComponent.vue';
import { useGeneralStore } from './store/index';

window.WMDSVue = Vue;
window.WMDSStore = { useGeneralStore };

// Se publican al cargar el bundle: los complementos los heredan al evaluarse.
Object.assign(registry.components, { BarcodeScannerComponent, QRScannerComponent });

QrScanner.WORKER_PATH = null
window.QrScanner = QrScanner
window.Quagga = Quagga

const WMDSAuraLight = definePreset(Aura, {
    semantic: {
        primary: {
            50:  '#fefce8',
            100: '#fef9c3',
            200: '#fef08a',
            300: '#fde047',
            400: '#facc15',
            500: '#eab308',
            600: '#ca8a04',
            700: '#a16207',
            800: '#854d0e',
            900: '#713f12'
        }
    },
    components: {
        button: {
            primary: {
                color: '#000000'
            }
        }
    }
})

window.mountWMDSApp = function (selector = '#wmds-app') {
    const app = createApp(App)
    const pinia = createPinia()

    app.use(ToastService)
    
    pinia.use(({ store }) => {
        store.toast = app.config.globalProperties.$toast
    })
    
    app.use(pinia)

    app.use(PrimeVue, {
        theme: {
            preset: WMDSAuraLight,
            options: {
                darkModeSelector: false 
            }
        }
    })

    registry._app = app;
    for (const [key, comp] of Object.entries(registry.screens)) {
        app.component(key, comp);
    }
    for (const [key, comp] of Object.entries(registry.managerComponents)) {
        app.component(`mgr_${key}`, comp);
    }

    app.mount(selector)

    window.WMDS_App = app
    
    console.log('App mounted and available at window.WMDS_App')
    
    return app
}