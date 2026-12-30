import { configDefaults, defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: true,
    include: ['tests/**/*.{test,spec}.{js,mjs,cjs,ts,mts,cts,jsx,tsx}'],
    // tests/e2e holds Playwright specs, which cannot run under vitest.
    exclude: [...configDefaults.exclude, 'tests/e2e/**'],
  },
});
