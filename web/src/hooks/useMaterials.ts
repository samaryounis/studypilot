import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  deleteMaterial,
  getMaterialPage,
  listMaterials,
  retryMaterial,
  uploadMaterial,
} from "@/lib/api/materials";
import { isMaterialBusy } from "@/lib/format";
import { keys } from "@/lib/queryKeys";

const POLL_MS = 3000;

/** The course's files. Polls every 3 s while any file is still being processed. */
export function useMaterials(courseId: string) {
  return useQuery({
    queryKey: keys.materials(courseId),
    queryFn: () => listMaterials(courseId),
    refetchInterval: (query) =>
      query.state.data?.some((m) => isMaterialBusy(m.status)) ? POLL_MS : false,
  });
}

export function useUploadMaterial(courseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => uploadMaterial(courseId, file),
    // Refetching starts the polling above, which follows ingestion to "ready".
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: keys.course(courseId) }),
  });
}

export function useRetryMaterial(courseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (materialId: string) => retryMaterial(materialId),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: keys.course(courseId) }),
  });
}

export function useDeleteMaterial(courseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (materialId: string) => deleteMaterial(materialId),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: keys.course(courseId) }),
  });
}

export function useMaterialPage(materialId: string, page: number) {
  return useQuery({
    queryKey: keys.materialPage(materialId, page),
    queryFn: () => getMaterialPage(materialId, page),
  });
}
