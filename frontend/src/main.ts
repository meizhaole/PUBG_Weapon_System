import { createApp } from 'vue';
import App from './App.vue';
import { startDebugBus } from './debug';
import './style.css';

startDebugBus();
createApp(App).mount('#app');
