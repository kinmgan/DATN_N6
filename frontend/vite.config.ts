import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiTarget = env.VITE_API_PROXY_TARGET || 'http://localhost:8000'

  // Khớp với cấu hình định tuyến của deploy/nginx/nginx.conf
  const proxyRoutes = {
    '/api': {
      target: apiTarget,
      changeOrigin: true,
    },
    '/health': {
      target: apiTarget,
      changeOrigin: true,
    },
    '/ready': {
      target: apiTarget,
      changeOrigin: true,
    },
    '/docs': {
      target: apiTarget,
      changeOrigin: true,
    },
    '/openapi.json': {
      target: apiTarget,
      changeOrigin: true,
    },
  }

  return {
    plugins: [react()],
    server: {
      host: true,
      port: 5173,
      strictPort: true,
      proxy: proxyRoutes,
    },
    preview: {
      host: true,
      port: 4173,
      proxy: proxyRoutes,
    },
  }
})
