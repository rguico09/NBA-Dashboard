import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icon.svg', 'apple-touch-icon.png'],
      manifest: {
        name: 'NBA Dashboard',
        short_name: 'NBA',
        description: 'Scores, standings, players and history for the NBA and college basketball.',
        start_url: '/',
        display: 'standalone',
        background_color: '#14171b',
        theme_color: '#14171b',
        icons: [
          { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html}', '**/*-latin-{4,5,6,7}*.woff2'],
        navigateFallbackDenylist: [/^\/api\//],
        // Page data is saved by the app itself (lib/query.ts); only pictures are kept here.
        runtimeCaching: [
          {
            urlPattern: ({ url }) => url.hostname === 'a.espncdn.com',
            handler: 'CacheFirst',
            options: {
              cacheName: 'pictures',
              expiration: { maxEntries: 1200, // 365 colleges' logos as well as the NBA's, and players' photos
                maxAgeSeconds: 30 * 24 * 60 * 60 },
              cacheableResponse: { statuses: [200] },
            },
          },
        ],
      },
    }),
  ],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  preview: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
