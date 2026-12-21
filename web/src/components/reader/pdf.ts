// Loads pdf.js only in the browser, and only when a slide file is opened
// (it is large, and needs the browser's canvas).

import type { PDFDocumentProxy } from "pdfjs-dist";

let library: Promise<typeof import("pdfjs-dist")> | null = null;

function pdfjs() {
  library ??= import("pdfjs-dist").then((lib) => {
    lib.GlobalWorkerOptions.workerSrc = "/pdfjs/pdf.worker.min.mjs";
    return lib;
  });
  return library;
}

export type PageSize = { width: number; height: number };

/** Opens the PDF and reads every page's size, so the whole file can be laid
 * out (and scrolled) before any slide is drawn. */
export async function openPdf(
  data: ArrayBuffer,
): Promise<{ pdf: PDFDocumentProxy; sizes: PageSize[]; close: () => void }> {
  const lib = await pdfjs();
  const task = lib.getDocument({
    data: new Uint8Array(data),
    wasmUrl: "/pdfjs/wasm/",
    standardFontDataUrl: "/pdfjs/standard_fonts/",
  });
  const close = () => void task.destroy(); // stops the worker, frees the file
  const pdf = await task.promise;
  const sizes = await Promise.all(
    Array.from({ length: pdf.numPages }, async (_, i) => {
      const { width, height } = (await pdf.getPage(i + 1)).getViewport({
        scale: 1,
      });
      return { width, height };
    }),
  );
  return { pdf, sizes, close };
}

/** Draws one page `width` CSS pixels wide, sharp on high-density screens.
 * Returns a new canvas (the old one stays on screen until this is ready)
 * and a way to stop early. */
export function drawPage(
  pdf: PDFDocumentProxy,
  pageNumber: number,
  width: number,
) {
  let task: { cancel: () => void } | null = null;
  let stopped = false;
  const done = (async () => {
    const page = await pdf.getPage(pageNumber);
    if (stopped) return null;
    const density = Math.min(window.devicePixelRatio || 1, 2);
    const viewport = page.getViewport({
      scale: (width * density) / page.getViewport({ scale: 1 }).width,
    });
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(viewport.width);
    canvas.height = Math.floor(viewport.height);
    const render = page.render({ canvas, viewport });
    task = render;
    await render.promise;
    return canvas;
  })();
  return {
    done: done.catch(() => null), // cancelled, or a page pdf.js cannot draw
    stop: () => {
      stopped = true;
      task?.cancel();
    },
  };
}
