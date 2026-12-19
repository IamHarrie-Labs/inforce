import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// base './' so the built page works from any folder (GitHub Pages, site/, a laptop)
export default defineConfig({ plugins: [react()], base: './' })
