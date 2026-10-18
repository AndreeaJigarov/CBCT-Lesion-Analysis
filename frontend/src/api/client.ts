import type { Batch, Result, Scan, ScanList, UploadResponse } from "../domain/type";
import { api, API_BASE_URL } from "./api";


export async function uploadFiles(
  files: File[],
  onProgress?: (percent: number) => void
): Promise<UploadResponse> {
  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));

  const res = await api.post('/upload', formData, {
    timeout: 0,
    onUploadProgress: (e) => {
      if (e.total) onProgress?.(Math.round((e.loaded / e.total) * 100))
    }
  });
  return res.data;
}

export async function listScans() {
  const res = await api.get<ScanList>('/scans', {params: {page_size: 100}});
  return res.data;
}

export async function getScan(id: string) { 
  const res = await api.get<Scan>(`/scans/${id}`);
  return res.data;
}
export async function getResult(id: string) { 
  const res = await api.get<Result>(`/scans/${id}/result`);
  return res.data;
}
export async function getBatch(id: string) { 
  const res = await api.get<Batch>(`/batches/${id}`);
  return res.data;
}
export async function retryScan(id: string) { 
  const res = await api.post<Scan>(`/scans/${id}/retry`);
  return res.data;
}
export async function cancelScan(id: string) { 
  const res = await api.post<Scan>(`/scans/${id}/cancel`);
  return res.data;
}
export async function deleteScan(id: string) { 
  const res = await api.delete(`/scans/${id}`);
  return res.data;
}

export const fileUrl = (id: string) => `${API_BASE_URL}/scans/${id}/file`;
export const resolveUrl = (url: string) => new URL(url, API_BASE_URL).toString();