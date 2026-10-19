"""Fake mask: a cube in the middle of the volume, same shape and orientation as the scan."""
import nibabel as nib
import numpy as np


def make_fake_mask(src_path: str, dst_path: str) -> list[int]:
    img = nib.load(src_path)
    shape = img.shape[:3]
    lo = [s // 2 - max(4, s // 10) for s in shape]
    hi = [s // 2 + max(4, s // 10) for s in shape]
    data = np.zeros(shape, dtype=np.uint8)
    data[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]] = 1
    nib.save(nib.Nifti1Image(data, img.affine), dst_path)
    return [*lo, *hi]          # bbox in voxels: x0, y0, z0, x1, y1, z1