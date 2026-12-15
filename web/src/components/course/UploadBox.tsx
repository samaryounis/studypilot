"use client";

import { useRef, useState } from "react";
import { useUploadMaterial } from "@/hooks/useMaterials";
import { cn } from "@/lib/cn";
import { fileSize } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import { ErrorNote } from "@/components/ui/Feedback";

const ACCEPT = ".pdf,.pptx";

export function UploadBox({ courseId }: { courseId: string }) {
  const upload = useUploadMaterial(courseId);
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [last, setLast] = useState<File | null>(null);

  function send(file: File | undefined) {
    if (!file) return;
    setLast(file);
    upload.mutate(file);
  }

  return (
    <div className="space-y-2">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          send(e.dataTransfer.files[0]);
        }}
        className={cn(
          "flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed px-6 py-8 text-center",
          dragging ? "border-brand-500 bg-brand-50" : "border-stone-300 bg-white",
        )}
      >
        <p className="text-sm text-stone-600">
          Drop a <strong>PDF</strong> or <strong>PPTX</strong> here, or
        </p>
        <Button
          type="button"
          variant="secondary"
          onClick={() => input.current?.click()}
          disabled={upload.isPending}
        >
          {upload.isPending ? "Uploading…" : "Choose a file"}
        </Button>
        <input
          ref={input}
          type="file"
          accept={ACCEPT}
          className="sr-only"
          aria-label="Upload a PDF or PPTX file"
          onChange={(e) => {
            send(e.target.files?.[0]);
            e.target.value = ""; // allow picking the same file again
          }}
        />
        {upload.isSuccess && last && (
          <p className="text-xs text-stone-500">
            Got {last.name} ({fileSize(last.size)}). It will be ready in a few seconds.
          </p>
        )}
      </div>
      <ErrorNote error={upload.error} />
    </div>
  );
}
