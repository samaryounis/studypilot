"use client";

import { useQuery } from "@tanstack/react-query";
import type { PDFDocumentProxy } from "pdfjs-dist";
import { useEffect, useState } from "react";
import { useSlideView } from "@/hooks/useSlides";
import { getSlideFile } from "@/lib/api/slides";
import { keys } from "@/lib/queryKeys";
import { openPdf, type PageSize } from "./pdf";

export type OpenPdf = { doc: PDFDocumentProxy; sizes: PageSize[] };

/**
 * A file's real slides, opened with pdf.js, for the reader and the slide
 * window. The file is downloaded once and kept while the app is open, so
 * moving between them doesn't download it again. `textOnly`: no PDF (yet),
 * show the slides' text.
 */
export function useSlidePdf(materialId: string) {
  const view = useSlideView(materialId);
  const ready = view.data?.status === "ready";
  const file = useQuery({
    queryKey: keys.slideFile(materialId),
    queryFn: () => getSlideFile(materialId),
    enabled: ready,
    staleTime: Infinity,
    gcTime: 10 * 60_000,
  });

  const [opened, setOpened] = useState<{
    data: ArrayBuffer;
    pdf: OpenPdf;
  } | null>(null);
  const [failed, setFailed] = useState<ArrayBuffer | null>(null);
  useEffect(() => {
    const data = file.data;
    if (!data) return;
    let close: (() => void) | null = null;
    let cancelled = false;
    // A copy: pdf.js takes over the bytes it is given, the cached ones must stay.
    openPdf(data.slice(0))
      .then((result) => {
        close = result.close;
        if (cancelled) close();
        else setOpened({ data, pdf: { doc: result.pdf, sizes: result.sizes } });
      })
      .catch(() => !cancelled && setFailed(data));
    return () => {
      cancelled = true;
      close?.();
    };
  }, [file.data]);

  const pdf = opened && opened.data === file.data ? opened.pdf : null;
  const broken = file.isError || (failed !== null && failed === file.data);
  const status = view.data?.status;
  return {
    view,
    pdf,
    textOnly: status === "unavailable" || status === "preparing" || broken,
    preparing: status === "preparing",
  };
}
