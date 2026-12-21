"use client";

import Link from "next/link";
import {
  useDeleteMaterial,
  useMaterials,
  useRetryMaterial,
} from "@/hooks/useMaterials";
import { isMaterialBusy, materialStatusLabel } from "@/lib/format";
import type { Material } from "@/lib/api/types";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorNote, Loading, Spinner } from "@/components/ui/Feedback";
import { UploadBox } from "./UploadBox";

function statusTone(status: string): Tone {
  if (status === "ready") return "good";
  if (status === "failed") return "bad";
  return "busy";
}

export function MaterialsPanel({ courseId }: { courseId: string }) {
  const materials = useMaterials(courseId);

  return (
    <div className="space-y-6">
      <UploadBox courseId={courseId} />
      {materials.isPending && <Loading />}
      <ErrorNote error={materials.error} />
      {materials.data?.length === 0 && (
        <p className="text-sm text-stone-500">
          No files yet. Upload your first lecture above.
        </p>
      )}
      {materials.data && materials.data.length > 0 && (
        <ul className="space-y-2">
          {materials.data.map((m) => (
            <MaterialRow key={m.id} material={m} courseId={courseId} />
          ))}
        </ul>
      )}
    </div>
  );
}

function MaterialRow({
  material,
  courseId,
}: {
  material: Material;
  courseId: string;
}) {
  const ready = material.status === "ready";
  const failed = material.status === "failed";
  const busy = isMaterialBusy(material.status);
  const retry = useRetryMaterial(courseId);
  const remove = useDeleteMaterial(courseId);
  const working = retry.isPending || remove.isPending;

  function onDelete() {
    const sure =
      failed ||
      window.confirm(
        `Delete "${material.file_name}"? You can upload it again later.`,
      );
    if (sure) remove.mutate(material.id);
  }

  return (
    <li>
      <Card className="space-y-2 rounded-2xl bg-stone-50 p-4 shadow-none">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <div className="min-w-0 flex-1">
            <p className="truncate font-medium">{material.file_name}</p>
            <p className="text-xs text-stone-500">
              {failed && material.error_message
                ? material.error_message
                : material.page_count
                  ? `${material.page_count} slides`
                  : "Counting slides…"}
            </p>
          </div>
          <Badge tone={statusTone(material.status)}>
            {busy && <Spinner className="size-3" />}
            {materialStatusLabel(material.status)}
          </Badge>
          <div className="flex items-center gap-3 text-sm">
            {ready && (
              <>
                <Link
                  href={`/materials/${material.id}?page=1`}
                  className="text-brand-700 hover:underline"
                >
                  Open
                </Link>
                <Link
                  href={`/courses/${courseId}?tab=quiz&material=${material.id}`}
                  className="text-brand-700 hover:underline"
                >
                  Quiz me
                </Link>
              </>
            )}
            {failed && (
              <Button
                size="sm"
                variant="ghost"
                disabled={working}
                onClick={() => retry.mutate(material.id)}
              >
                {retry.isPending ? "Retrying…" : "Retry"}
              </Button>
            )}
            {!busy && (
              <Button
                size="sm"
                variant="ghost"
                className="text-rose-700 hover:bg-rose-50"
                disabled={working}
                onClick={onDelete}
              >
                {remove.isPending ? "Deleting…" : "Delete"}
              </Button>
            )}
          </div>
        </div>
        <ErrorNote error={retry.error ?? remove.error} />
      </Card>
    </li>
  );
}
