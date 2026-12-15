import { defineConfig } from "@playwright/test";

// End-to-end tests drive the real app. Start both servers first
// (`make dev` and `pnpm dev`); see README "Web tests".
export default defineConfig({
  testDir: "tests/e2e",
  timeout: 90_000,
  use: { baseURL: process.env.WEB_URL ?? "http://localhost:3000", trace: "off" },
});
