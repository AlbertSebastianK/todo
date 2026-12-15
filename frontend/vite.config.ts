import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  // '' loads every variable for this file only. Nothing is exposed to the browser.
  const env = loadEnv(mode, import.meta.dirname, '')
  const required = (name: string): string => {
    const value = env[name]
    if (!value) throw new Error(`${name} is not set. Copy .env.example to .env.`)
    return value
  }

  return {
    plugins: [react()],
    // Only needed to run the dev server, not to build.
    server:
      mode === 'development'
        ? {
            host: required('FRONTEND_HOST'),
            port: Number(required('FRONTEND_PORT')),
            strictPort: true,
            proxy: { '/api': { target: required('BACKEND_URL') } },
          }
        : undefined,
  }
})
