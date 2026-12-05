"""
Real inference for the CBCT pipeline: lesion segmentation (3D U-Net), then classification (3D ResNet-18).
Weights: ./weights/segmentation.pth and ./weights/classification.pth
"""
import os
import threading
from pathlib import Path

import numpy as np

WEIGHTS_DIR = Path(os.environ.get("WEIGHTS_DIR", "./weights"))
SEG_WEIGHTS = WEIGHTS_DIR / "segmentation.pth"
CLS_WEIGHTS = WEIGHTS_DIR / "classification.pth"

# --- segmentation settings ---
SEG_SPACING_MM = 1.2          # the U-Net works on 1.2 mm isotropic voxels
SEG_ROI = (128, 128, 128)     # sliding-window patch
SEG_OVERLAP = 0.25
SEG_THRESHOLD = 0.5
MIN_LESION_MM3 = 50.0         # smaller predicted regions are treated as noise
MAX_LESIONS = 5

# --- classification settings ---
CLS_FOV_MM = 60.0
CLS_SIZE = 96
# Index order of the 4 outputs. Training used sorted(labels), i.e. alphabetical. Do NOT use the order of
# the LABELS list in the backend (DC, RC, KCOT, AME): it is different. A "classes" entry saved in the
# checkpoint takes priority over this default.
DEFAULT_CLASSES = ["AME", "DC", "KCOT", "RC"]

MODEL_VERSION = "unet-4.8M+resnet18-3d"


class PipelineError(Exception):
    """An error with a code that the frontend can show (it ends up in scan.error.code)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def weights_available() -> bool:
    return SEG_WEIGHTS.exists() and CLS_WEIGHTS.exists()


# ---------------------------------------------------------------- models (loaded once)
_lock = threading.Lock()
_cache: dict = {}


def _torch_load(path):
    import torch
    try:
        return torch.load(path, map_location="cpu")
    except Exception:
        return torch.load(path, map_location="cpu", weights_only=False)   # only for checkpoints you made yourself


def _state_dict(ck):
    sd = ck
    if isinstance(ck, dict):
        for key in ("state_dict", "model_state_dict", "model"):
            if key in ck:
                sd = ck[key]
                break
    return {k.replace("module.", "", 1): v for k, v in sd.items()}


def get_models():
    with _lock:
        if not _cache:
            import torch
            from monai.networks.nets import UNet, resnet18

            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

            seg = UNet(spatial_dims=3, in_channels=1, out_channels=1, channels=(16, 32, 64, 128, 256),
                       strides=(2, 2, 2, 2), num_res_units=2)
            seg.load_state_dict(_state_dict(_torch_load(SEG_WEIGHTS)))

            cls = resnet18(spatial_dims=3, n_input_channels=1, num_classes=4, shortcut_type="A", bias_downsample=False)
            ck = _torch_load(CLS_WEIGHTS)
            cls.load_state_dict(_state_dict(ck))
            classes = list(ck["classes"]) if isinstance(ck, dict) and "classes" in ck else list(DEFAULT_CLASSES)

            _cache.update(seg=seg.to(device).eval(), cls=cls.to(device).eval(), classes=classes, device=device)
        return _cache


def preprocess(ctx: dict, path, fmt: str):
    """Load the scan and prepare the input of the U-Net (clip 1-99 %, scale to [0,1], resample to 1.2 mm)."""
    if fmt != "nifti":
        raise PipelineError("UNSUPPORTED_FORMAT", "Only NIfTI files (.nii, .nii.gz) can be analysed for now.")

    import nibabel as nib
    import torch
    import torch.nn.functional as F

    img = nib.load(str(path))
    vol = np.squeeze(np.asanyarray(img.dataobj))               # drops length-1 axes
    if vol.ndim != 3:
        raise PipelineError("UNSUPPORTED_FORMAT", f"Expected a 3D volume, got an array of shape {vol.shape}.")
    spacing = np.array(img.header.get_zooms()[:3], dtype=float)

    v = vol.astype(np.float32)
    lo, hi = np.percentile(v[::2, ::2, ::2], [1, 99])           # sub-sampled: same percentiles, much less memory
    np.clip(v, lo, hi, out=v)
    v -= lo
    v /= (hi - lo + 1e-6)

    low_shape = tuple(max(1, int(round(n * s / SEG_SPACING_MM))) for n, s in zip(v.shape, spacing))
    x = F.interpolate(torch.from_numpy(v)[None, None], size=low_shape, mode="trilinear", align_corners=False)

    ctx.update(vol=vol, affine=img.affine, spacing=spacing, shape=vol.shape, x_seg=x)


# ---------------------------------------------------------------- stage 2: DETECT
def _find_lesions(prob, spacing, shape):
    """Connected regions of the thresholded probability map, largest first (no torch needed)."""
    from scipy import ndimage as ndi

    labeled, n = ndi.label(prob > SEG_THRESHOLD)
    voxel_mm3 = float(np.prod(np.asarray(spacing) * np.array(shape) / np.array(prob.shape)))   # volume of one 1.2 mm voxel
    comps = []
    if n:
        counts = np.bincount(labeled.ravel(), minlength=n + 1)
        slices = ndi.find_objects(labeled)
        for lab in np.argsort(counts[1:])[::-1] + 1:           # largest region first
            volume = counts[lab] * voxel_mm3
            if volume < MIN_LESION_MM3:
                break
            comps.append({"label": int(lab), "volume_mm3": float(volume), "slices": slices[lab - 1],
                          "centroid_low": ndi.center_of_mass(labeled == lab), "score": float(prob[labeled == lab].mean())})
    return labeled, comps[:MAX_LESIONS]


def detect(ctx: dict):
    """Run the U-Net and find the lesion(s)."""
    import torch
    from monai.inferers import sliding_window_inference

    m = get_models()
    with torch.no_grad():
        logits = sliding_window_inference(ctx.pop("x_seg").to(m["device"]), SEG_ROI, 1, m["seg"], overlap=SEG_OVERLAP)
    prob = torch.sigmoid(logits)[0, 0].cpu().numpy()

    labeled, comps = _find_lesions(prob, ctx["spacing"], ctx["shape"])
    if not comps:
        raise PipelineError("NO_LESION", "No lesion was found in this scan.")
    ctx.update(labeled=labeled, comps=comps)


# ---------------------------------------------------------------- stage 3: SEGMENT
def segment(ctx: dict, mask_path: str):
    """Bring the mask back to the grid of the original scan, save it, and convert the lesions to original voxel coordinates."""
    import nibabel as nib

    shape, low = ctx["shape"], ctx["labeled"].shape
    scale = np.array(shape) / np.array(low)

    keep = np.isin(ctx["labeled"], [c["label"] for c in ctx["comps"]]).astype(np.uint8)
    idx = [np.minimum(((np.arange(n) + 0.5) * m / n).astype(int), m - 1) for n, m in zip(shape, low)]   # nearest neighbour
    mask = keep[np.ix_(*idx)]
    nib.save(nib.Nifti1Image(mask, ctx["affine"]), mask_path)

    lesions = []
    for i, c in enumerate(ctx["comps"], 1):
        sl = c["slices"]
        bbox = ([int(np.floor(s.start * f)) for s, f in zip(sl, scale)]
                + [int(min(np.ceil(s.stop * f), n)) for s, f, n in zip(sl, scale, shape)])
        centre = (np.array(c["centroid_low"]) + 0.5) * scale - 0.5             # voxel coordinates in the original scan
        lesions.append({"id": i, "bbox": bbox, "volume_mm3": round(c["volume_mm3"], 1),
                        "score": round(c["score"], 3), "centre": centre})
    ctx["lesions"] = lesions
    for k in ("labeled", "comps"):
        ctx.pop(k, None)


# ---------------------------------------------------------------- stage 4: CLASSIFY
def _classifier_crop(vol, center, spacing, fov_mm=CLS_FOV_MM, size=CLS_SIZE):
    """Identical to preprocess() in prepare_data.py, except that the centre is given."""
    from scipy.ndimage import gaussian_filter, zoom

    half = fov_mm / spacing / 2.0
    lo = np.round(center - half).astype(int)
    hi = lo + np.round(2 * half).astype(int)
    lo_c, hi_c = np.maximum(lo, 0), np.minimum(hi, vol.shape)

    sub = vol[tuple(slice(a, b) for a, b in zip(lo_c, hi_c))].astype(np.float32)
    p1, p99 = np.percentile(sub, [1, 99])
    sub = np.clip(sub, p1, p99)
    sub = (sub - sub.mean()) / (sub.std() + 1e-6)
    sub = np.pad(sub, [(int(a), int(b)) for a, b in zip(lo_c - lo, hi - hi_c)])

    target = (size,) * 3
    scale_down = np.array(sub.shape) / np.array(target)
    sub = gaussian_filter(sub, sigma=np.where(scale_down > 1, 0.5 * scale_down, 0))
    sub = zoom(sub, np.array(target) / np.array(sub.shape), order=1)
    return sub.astype(np.float32)


def classify(ctx: dict):
    """Classify the largest lesion: probabilities of the original crop and its left-right flipped copy, averaged."""
    import torch

    m = get_models()
    crop = _classifier_crop(ctx["vol"], ctx["lesions"][0]["centre"], ctx["spacing"])
    x = torch.from_numpy(crop)[None, None].to(m["device"])
    with torch.no_grad():
        p = torch.softmax(m["cls"](x), 1)
        p = (p + torch.softmax(m["cls"](x.flip(2)), 1)) / 2        # same test-time flip as in training
    ctx["probs"] = {c: round(float(v), 4) for c, v in zip(m["classes"], p[0].cpu().numpy())}


# ---------------------------------------------------------------- result
def build_result(scan_id: str, ctx: dict, completed_at: str, mask_url: str) -> dict:
    probs = ctx["probs"]
    return {
        "scan_id": scan_id,
        "model_version": MODEL_VERSION,
        "classification": {"label": max(probs, key=probs.get), "probabilities": probs},
        "lesions": [{k: v for k, v in les.items() if k != "centre"} for les in ctx["lesions"]],
        "artifacts": {"mask_url": mask_url, "heatmap_url": None},
        "completed_at": completed_at,
    }