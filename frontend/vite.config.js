import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
    plugins: [react()],
    server: {
        port: 5173,
        proxy: {
            // Forward all /api/* requests to FastAPI — eliminates CORS entirely
            '/api': {
                target: 'http://localhost:8000',
                changeOrigin: true,
                // Disable buffering so SSE (Server-Sent Events) streams in real-time
                configure: (proxy) => {
                    proxy.on('proxyRes', (proxyRes) => {
                        delete proxyRes.headers['content-encoding'];
                    });
                },
            },
        },
    },
})
