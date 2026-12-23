import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

const proxy = { '/api/v2': 'http://127.0.0.1:8000' };

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy,
    fs: {
      allow: [
        '.',
        '../outputs/formal/metrics.csv',
        '../outputs/formal/figures',
        '../outputs/distance/metrics.csv',
        '../outputs/distance/figures',
      ],
    },
  },
  preview: { proxy },
});
