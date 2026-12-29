import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';
export default defineConfig({ plugins: [tailwindcss(), sveltekit()], server: { host: '127.0.0.1', allowedHosts: ['relay404.test'], hmr: { protocol: 'wss', host: 'relay404.test', clientPort: 443 }, proxy: { '/api': 'http://127.0.0.1:8000' } } });
