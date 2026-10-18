import axiom, { AxiosError } from 'axios'
import type { ScanList, ApiError, ApiErrorBody, Batch, Result, Scan, UploadResponse } from '../domain/type';

export const API_BASE_URL = "http://localhost:8000/api";
export const fileUrl = (id: string) => `${API_BASE_URL}/scans/${id}/file`;
export const resolveUrl = (url: string) => new URL(url, API_BASE_URL).toString();

const api = axiom.create({
  baseURL: API_BASE_URL,
  timeout: 100000,
});

export { api }

api.interceptors.response.use(
  (res) => res,
  (err: AxiosError<ApiErrorBody>) => {
    const apiError: ApiError = err.response?.data.error ?? {
      code: err.code === "ECONNABORTED" ? "TIMEOUT" : "NETWORK_ERROR",
      message: err.message
    }
    return Promise.reject(apiError)
  },
)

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