// pdf.js draws slides in a background worker and needs a few of its own
// files (the worker, image decoders, the 14 standard PDF fonts). They are
// served from public/pdfjs, copied from the installed package so the
// versions always match. Runs after every `pnpm install`.
import { cpSync, mkdirSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

const root = dirname(createRequire(import.meta.url).resolve("pdfjs-dist/package.json"));
const target = "public/pdfjs";
rmSync(target, { recursive: true, force: true });
mkdirSync(target, { recursive: true });
cpSync(join(root, "build/pdf.worker.min.mjs"), join(target, "pdf.worker.min.mjs"));
cpSync(join(root, "wasm"), join(target, "wasm"), { recursive: true });
cpSync(join(root, "standard_fonts"), join(target, "standard_fonts"), { recursive: true });
