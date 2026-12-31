import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { VitePWA } from 'vite-plugin-pwa';
import istanbul from 'vite-plugin-istanbul';
import { copyFileSync, cpSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  // Runtime coverage under the real e2e suite (Lot 6, PLAN_SOLIDITE_TECHNIQUE.md):
  // opt-in only, via E2E_COVERAGE=true, never on by default — Istanbul's Babel
  // instrumentation adds real transform overhead we don't want on every `npm
  // start`/`npm run build`. `scripts/e2e_coverage.sh` sets this env var itself.
  const coverageEnabled = process.env.E2E_COVERAGE === 'true';
  // Where the site is served from: GitHub Pages serves the static build under /Vote-App/
  // (PLAN_BEYOND_CI W6, step 5). The router, the engine worker and the Polity export
  // read it back as import.meta.env.BASE_URL.
  const base = env.VITE_BASE || '/';

  return {
    base,
    resolve: {
      alias: {
        // shadcn/ui convention: `@/` → src (Tailwind migration, Phase 6).
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    plugins: [
      // The static build carries Polity's run export (src/api/staticPolity.ts), under a
      // path no page uses: a static host would answer /polity with the folder. And a
      // 404.html that is the page itself: GitHub Pages answers an unknown path (any page
      // but the home, opened directly) with it, and the router takes over.
      env.VITE_ENGINE === 'browser' && {
        name: 'static-site',
        apply: 'build',
        writeBundle: ({ dir }: { dir?: string }) => {
          cpSync('polity-export', `${dir}/polity-data`, { recursive: true });
          copyFileSync(`${dir}/index.html`, `${dir}/404.html`);
        },
      },
      react(),
      tailwindcss(),
      VitePWA({
        registerType: 'autoUpdate',
        workbox: {
          globPatterns: ['**/*.{js,css,html,ico,png,svg,woff2}'],
          // The static build's copy of the page, for GitHub Pages (static-site below).
          globIgnores: ['404.html'],
          // The Pages site also carries the CI dashboard under ci/ (release.yml,
          // ci-dashboard.yml): the worker must not answer it with the app.
          navigateFallbackDenylist: [new RegExp(`^${base}ci/`), /^\/admin(\/|$)/],
        },
        manifest: {
          name: 'Vote Lab — Théorie du vote',
          short_name: 'Vote Lab',
          description: 'Explorez et comparez 29 méthodes de vote',
          theme_color: '#0e7068',
          background_color: '#f6f7f4',
          display: 'standalone',
          icons: [
            {
              src: 'icons/pwa-192x192.png',
              sizes: '192x192',
              type: 'image/png',
            },
            {
              src: 'icons/pwa-512x512.png',
              sizes: '512x512',
              type: 'image/png',
              purpose: 'any maskable',
            },
          ],
        },
      }),
      // Instruments src/** with Istanbul counters (window.__coverage__) so a
      // real Playwright e2e pass can report what it actually executed —
      // conditional because it's diagnostic tooling (Lot 6), not something
      // that should touch the code path everyone builds/dev-serves normally.
      coverageEnabled &&
        istanbul({
          include: 'src/*',
          exclude: ['node_modules', 'src/**/*.test.*', 'src/lib/__fixtures__/**'],
          extension: ['.js', '.jsx', '.ts', '.tsx'],
          requireEnv: false,
          forceBuildInstrument: true,
        }),
    ],
    server: {
      port: 3000,
      open: true,
      proxy: {
        // The backend is FastAPI-only (Flask retired in Phase 4.5.b). Everything
        // under /api/* (the /api/v1/* public API + /api/v2/* app surface) and the
        // Socket.IO stream is served by uvicorn on :4434 by default.
        // Anchored on the segment, not the prefix: a plain '/api' key also
        // swallows sibling paths like the legacy '/api-docs' route, which must
        // reach the SPA (FastAPI serves it from index.html in production).
        // Same VITE_API_URL override as src/api/client.ts's API_BASE below —
        // needed by scripts/e2e_coverage.sh (Lot 6) to point at a coverage-
        // instrumented backend on a non-default port when :4434 is already
        // taken by something else in the dev environment.
        // ws: the Monte-Carlo stream's Socket.IO lives at /api/v2/socket.io and
        // connects same-origin from a production build (vite preview, which the
        // e2e suite serves), trying the websocket transport first. (A root
        // '/socket.io' entry went with it: nothing has used that path since
        // the stream moved under /api/v2.)
        '^/api/': {
          target: env.VITE_API_URL || 'http://localhost:4434',
          changeOrigin: true,
          ws: true,
          // Say it is a proxy (X-Forwarded-*), so the backend's local-only admin page
          // refuses whatever comes through: without it a request from another machine
          // arrives as a local one (ADR-054). Never add a proxy entry without it.
          xfwd: true,
        },
      },
    },
    preview: {
      port: 3000,
    },
    build: {
      outDir: 'build',
      // d3's heavy modules get their own long-cacheable chunk. recharts does not:
      // under Rolldown a `recharts` manual chunk also swallowed React and its
      // shared deps, so every page — the static home included — preloaded all of
      // recharts (591 KB). Left to the default split, it loads with the lazy
      // pages that chart something.
      rollupOptions: {
        output: {
          manualChunks(id: string): string | undefined {
            if (id.includes('node_modules') && /[\\/]d3-(delaunay|force)[\\/]/.test(id))
              return 'd3';
            return undefined;
          },
        },
      },
    },
    define: {
      // Single-origin prod: default to '' (same-origin, relative /api, Socket.IO included)
      // so the FastAPI container that serves this build also answers the API.
      // Dev keeps the explicit localhost:4434 backend. An explicit env var wins.
      'process.env.VITE_API_URL': JSON.stringify(
        env.VITE_API_URL ?? (mode === 'production' ? '' : 'http://localhost:4434')
      ),
      'process.env.VITE_SOCKET_URL': JSON.stringify(
        env.VITE_SOCKET_URL ?? (mode === 'production' ? '' : 'http://localhost:4434')
      ),
      // 'browser' in the static build (npm run build:static): the engine runs in the page,
      // in Pyodide (src/api/browserEngine.ts), and there is no server.
      'process.env.VITE_ENGINE': JSON.stringify(env.VITE_ENGINE ?? ''),
    },
  };
});
