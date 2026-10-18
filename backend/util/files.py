from pathlib import Path

STORAGE = Path(__file__).resolve().parent.parent / "storage"
STORAGE.mkdir(exist_ok=True)

MAX_BYTES = 500 * 1024 * 1024
FORMATS = {".nii.gz": "nifti", ".nii": "nifti", ".nrrd": "nrrd", ".dcm": "dicom"}


def detect_format(name: str):
    """Return (extension, format) or None if the file type is not supported."""
    lower = name.lower()
    for ext, fmt in FORMATS.items():
        if lower.endswith(ext):
            return ext, fmt
    return None