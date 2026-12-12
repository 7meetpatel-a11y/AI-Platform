import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'
export default defineConfig({
  plugins: [react()], server: { proxy: { '/api': 'https://ai-platform-h52c.vercel.app/' } },
  test: { environment: 'jsdom', setupFiles: ['./src/test-setup.ts'] },
})
