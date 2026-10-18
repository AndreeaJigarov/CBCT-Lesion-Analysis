export type Label = "DC" | "RC" | "KCOT" | "AME";

export interface ApiError {
  code: string;
  message: string;
}

export interface Lesion {
  id: number;
  bbox: [number, number, number, number, number, number];
  volume_mm3: number;
  score: number;
}

export interface Result {
  classification: {
    label: Label;
    probabilities: Record<Label, number>;
  };
  lesions: Lesion[];
  artifacts: {
    mask_url: string | null;
    heatmap_url: string | null;
  };
}

export interface Scan {
  id: string;
  filename: string;
  format: "nifti" | "nrrd" | "dicom";
  size_bytes: number;
  created_at: string;
  result: Result;
}

export interface UploadResponse {
  accepted: Scan[];
  rejected: { filename: string; code: string; message: string }[];
}