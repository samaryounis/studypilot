// Lint rules for the web app (run: pnpm lint). The Next.js configs bundle the
// React, React Hooks and Next.js rules; the TypeScript one adds typescript-eslint.
import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  globalIgnores([
    // Defaults of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    // Generated or produced by tools, never edited by hand:
    "src/lib/api/schema.d.ts",
    "test-results/**",
    "playwright-report/**",
    "public/pdfjs/**", // copied from pdfjs-dist on install
  ]),
]);
