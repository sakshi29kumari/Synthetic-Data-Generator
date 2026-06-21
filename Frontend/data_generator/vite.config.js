import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/generate': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/preview': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/download': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/preview-db': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/learn-schema': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/datasets': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/schema': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/blueprint': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/planning': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/relationships': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/models': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/instance-planning': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/generation': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/constraints': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/quality': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/validate-formula': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      },
      '/pipeline': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  }
})
