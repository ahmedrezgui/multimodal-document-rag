import { defineConfig } from '@playwright/test'
import { resolve } from 'node:path'

const baseURL = 'http://127.0.0.1:4173'

export default defineConfig({
  testDir: './e2e',
  use: { baseURL, viewport: { width: 1360, height: 820 } },
  webServer: [
    {
      command: 'uv run --locked uvicorn document_intelligence.api:create_app --factory --no-access-log',
      cwd: '..',
      url: 'http://127.0.0.1:8000/api/health',
      env: {
        DI_ENVIRONMENT: 'development',
        DI_STORAGE_DIR: resolve('test-results', 'registry'),
      },
    },
    {
      command: 'npm run preview -- --host 127.0.0.1 --strictPort',
      url: baseURL,
    },
  ],
})
