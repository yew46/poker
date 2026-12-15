import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readFileSync } from 'node:fs'

const pkg = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf-8'))
const buildTime = new Date().toISOString().replace('T', ' ').slice(0, 16)
const appBuild = `v${pkg.version} | ${buildTime} UTC`

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  define: {
    __APP_BUILD__: JSON.stringify(appBuild)
  },
  server: {
    port: 3000,
    host: true,
    allowedHosts: [
      'hollywood-relatively-inbox-steven.trycloudflare.com',
      '.trycloudflare.com'
    ],
    // 开发环境使用代理，生产环境不使用
    proxy: mode === 'development' ? {
      '/api': {
        target: 'http://127.0.0.1:5001',
        changeOrigin: true
      }
    } : undefined
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          'react-vendor': ['react', 'react-dom', 'react-router-dom'],
          'socket-vendor': ['socket.io-client']
        }
      }
    }
  }
}))
