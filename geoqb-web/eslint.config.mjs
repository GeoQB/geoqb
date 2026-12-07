import { defineConfig, globalIgnores } from 'eslint/config'
import nextVitals from 'eslint-config-next/core-web-vitals'

export default defineConfig([
  ...nextVitals,
  // Build output and generated files
  globalIgnores(['.next/**', 'out/**', 'build/**', 'next-env.d.ts']),
])
