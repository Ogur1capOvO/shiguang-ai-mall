import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    port: 5273,
    open: false,
    proxy: {
      // 默认代理到 FastAPI（server-python），可通过 API_TARGET 覆盖
      '/api': {
        target: process.env.API_TARGET || 'http://127.0.0.1:8080',
        changeOrigin: true
      },
      // 后端上传的文件（商品图片）
      '/files': {
        target: process.env.API_TARGET || 'http://127.0.0.1:8080',
        changeOrigin: true
      }
    },
    watch: {
      // 非法源码目录 / 编辑器原子写临时目录不参与监听
      ignored: [
        '**/.shots/**',
        '**/.npm-cache/**',
        '**/scripts/**',
        '**/dist/**',
        '**/server-java/**',
        '**/*.tmpdir/**'
      ],
      // 某些环境（网络盘、被占用的临时文件）下 fs 事件不可靠，可用 SG_POLLING=1 切轮询
      usePolling: process.env.SG_POLLING === '1'
    }
  }
})
