import { apiFetch } from "./client";
import type { Material, MaterialUploaded, PageContent } from "./types";

export const listMaterials = (courseId: string) =>
  apiFetch<Material[]>(`/courses/${courseId}/materials`);

export function uploadMaterial(courseId: string, file: File) {
  const form = new FormData();
  form.append("file", file);
  form.append("kind", "slides");
  return apiFetch<MaterialUploaded>(`/courses/${courseId}/materials`, {
    method: "POST",
    body: form,
  });
}

export const getMaterialPage = (materialId: string, page: number) =>
  apiFetch<PageContent>(`/materials/${materialId}/pages/${page}`);

/** Process a file that failed again (re-uploading it is refused as a duplicate). */
export const retryMaterial = (materialId: string) =>
  apiFetch<MaterialUploaded>(`/materials/${materialId}/retry`, {
    method: "POST",
  });

export const deleteMaterial = (materialId: string) =>
  apiFetch<void>(`/materials/${materialId}`, { method: "DELETE" });
