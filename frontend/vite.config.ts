import { defineConfig, type Connect, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('.', import.meta.url))

// /admin/* 딥 링크는 관리자 엔트리로, 그 외 경로는 Vite 기본 SPA 폴백(index.html)으로 보낸다.
function adminFallback(): Plugin {
  const rewrite: Connect.NextHandleFunction = (req, _res, next) => {
    const path = (req.url ?? '').split('?')[0]
    const last = path.split('/').pop() ?? ''
    if ((path === '/admin' || path.startsWith('/admin/')) && !last.includes('.')) {
      req.url = '/admin/index.html'
    }
    next()
  }
  return {
    name: 'admin-spa-fallback',
    configureServer(server) {
      server.middlewares.use(rewrite)
    },
    configurePreviewServer(server) {
      server.middlewares.use(rewrite)
    },
  }
}

export default defineConfig({
  plugins: [react(), adminFallback()],
  build: {
    rollupOptions: {
      input: {
        main: `${root}index.html`,
        admin: `${root}admin/index.html`,
      },
    },
  },
})
