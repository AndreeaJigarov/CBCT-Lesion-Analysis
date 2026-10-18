export type Label = "DC" | "RC" | "KCOT" | "AME";
export type Status = "UPLOADED" | "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED" | "CANCELLED";
export type Stage = "PREPROCESS" | "DETECT" | "SEGMENT" | "CLASSIFY" | "EXPLAIN";

export interface ApiError { code: string; message: string; details?: unknown }
export interface ApiErrorBody { error: ApiError }

export interface Scan {
  id: string;
  batch_id: string;
  filename: string;
  format: "nifti" | "nrrd" | "dicom";
  size_bytes: number;
  status: Status;
  stage: Stage | null;
  progress: number;          // 0-100
  error: ApiError | null;
  created_at: string;
  updated_at: string;
}

export interface Lesion {
  id: number;
  bbox: [number, number, number, number, number, number];
  volume_mm3: number;
  score: number;
}

export interface Result {
  scan_id: string;
  model_version: string;
  classification: { label: Label; probabilities: Record<Label, number> };
  lesions: Lesion[];
  artifacts: { mask_url: string | null; heatmap_url: string | null };
  completed_at: string;
}

export interface UploadResponse {
  batch_id: string;
  accepted: Scan[];
  rejected: { filename: string; code: string; message: string }[];
}

export interface ScanList { items: Scan[]; total: number; page: number; page_size: number }

interface EventBase { scan_id: string; batch_id: string; ts: string }

export type ScanEvent =
  | (EventBase & { event: "scan.queued"; data: { status: "QUEUED" } })
  | (EventBase & { event: "scan.status_changed"; data: { status: Status; stage: Stage | null } })
  | (EventBase & { event: "scan.progress"; data: { status: "RUNNING"; stage: Stage; progress: number } })
  | (EventBase & { event: "scan.completed"; data: { status: "SUCCEEDED"; result_url: string } })
  | (EventBase & { event: "scan.failed"; data: { status: "FAILED"; error: { code: string; message: string } } });

interface ScanData {
  status: Status; 
  stage?: Stage | null; 
  progress?: number; 
  error?: Error
}

export interface Batch {
  id: string;
  total: number;
  counts: Partial<Record<Status, number>>;
  scans: Scan[];
}