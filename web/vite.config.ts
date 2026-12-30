import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { resolve } from 'path'

export default defineConfig({
    plugins: [react()],
    resolve: {
        alias: {
            '@': resolve(import.meta.dirname, 'src'),
        },
    },
    server: {
        port: 5174,
        proxy: {
            // The Go backend serves the same /api contract, with session
            // cookies plus JWT dual-mode auth.
            '/api': {
                target: 'http://localhost:8080',
                changeOrigin: true,
            },
            '/media': {
                target: 'http://localhost:8080',
                changeOrigin: true,
            },
        },
    },
})
