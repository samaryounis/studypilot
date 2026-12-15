"use client";

import Link from "next/link";
import { useMaterials } from "@/hooks/useMaterials";
import { isMaterialBusy, materialStatusLabel } from "@/lib/format";
import type { Material } from "@/lib/api/types";
import { Badge, type Tone } from "@/components/ui/Badge";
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
        <p className="text-sm text-stone-500">No files yet. Upload your first lecture above.</p>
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

function MaterialRow({ material, courseId }: { material: Material; courseId: string }) {
  const ready = material.status === "ready";
  return (
    <li>
      <Card className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
        <div className="min-w-0 flex-1">
          <p className="truncate font-medium">{material.file_name}</p>
          <p className="text-xs text-stone-500">
            {material.page_count ? `${material.page_count} slides` : "Counting slides…"}
          </p>
        </div>
        <Badge tone={statusTone(material.status)}>
          {isMaterialBusy(material.status) && <Spinner className="size-3" />}
          {materialStatusLabel(material.status)}
        </Badge>
        {ready && (
          <div className="flex gap-3 text-sm">
            <Link href={`/materials/${material.id}?page=1`} className="text-brand-600 hover:underline">
              Open
            </Link>
            <Link
              href={`/courses/${courseId}?tab=quiz&material=${material.id}`}
              className="text-brand-600 hover:underline"
            >
              Quiz me
            </Link>
          </div>
        )}
      </Card>
    </li>
  );
}
