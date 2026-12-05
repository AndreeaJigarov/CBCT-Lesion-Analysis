"""The (fake) AI pipeline. The real model replaces the asyncio.sleep line later."""
import asyncio
import inference

from backend import inference
from domain.models import LABELS, STAGES
from repository import scan_repository as repo
from service.notification_service import publish
from util.clock import now_iso
from util.files import STORAGE
from util.mask import make_fake_mask

MASKS = STORAGE / "masks"
MASKS.mkdir(exist_ok=True)
STEPS = 5
TASKS: dict[str, asyncio.Task] = {}


def fake_result(scan: dict, bbox=None) -> dict:
    label = next((c for c in LABELS if c in scan["filename"].upper()), "AME")
    probs = {c: 0.10 for c in LABELS}
    probs[label] = 0.70
    return {
        "scan_id": scan["id"], "model_version": "stub-0.0.1",
        "classification": {"label": label, "probabilities": probs},
        "lesions": [{"id": 1, "bbox": bbox or [10, 10, 10, 60, 60, 60], "volume_mm3": 1530.2, "score": 0.88}],
        "artifacts": {
            "mask_url": f"/api/v1/scans/{scan['id']}/mask" if bbox else None,
            "heatmap_url": None,
        },
        "completed_at": now_iso(),
    }

async def _update(scan, event, data, **fields):
    scan.update(fields)
    repo.save_scan(scan)                # DB first...
    await publish(event, scan, data)    # ...then notify


async def enqueue(scan: dict):
    scan.update(status="QUEUED", stage=None, progress=0, error=None)
    repo.save_scan(scan)
    await publish("scan.queued", scan, {"status": "QUEUED"})
    TASKS[scan["id"]] = asyncio.create_task(run_pipeline(scan["id"]))


def cancel(scan_id: str):
    task = TASKS.pop(scan_id, None)
    if task:
        task.cancel()


async def run_fake_pipeline(scan_id: str):
    scan = repo.get_scan(scan_id)
    if scan is None:
        return
    try:
        total = len(STAGES) * STEPS
        for si, stage in enumerate(STAGES):
            await _update(scan, "scan.status_changed", {"status": "RUNNING", "stage": stage},
                          status="RUNNING", stage=stage)
            for step in range(STEPS):
                if stage == "SEGMENT" and "fail" in scan["filename"].lower():
                    raise RuntimeError("Fake segmentation failure")
                await asyncio.sleep(0.5)        # <- real model code replaces this later
                pct = int((si * STEPS + step + 1) / total * 100)
                await _update(scan, "scan.progress",
                              {"status": "RUNNING", "stage": stage, "progress": pct}, progress=pct)
        bbox = None
        try:
            src = repo.get_path(scan_id)
            bbox = await asyncio.to_thread(make_fake_mask, src, str(MASKS / f"{scan_id}.nii.gz"))
        except Exception:
            bbox = None                      # e.g. not a NIfTI file: no mask, result still works
        repo.set_result(scan_id, fake_result(scan, bbox))
        await _update(scan, "scan.completed",
                      {"status": "SUCCEEDED", "result_url": f"/api/v1/scans/{scan_id}/result"},
                      status="SUCCEEDED", stage=None, progress=100)
    except Exception as e:      # CancelledError is not an Exception, so cancel passes through
        err = {"code": "INTERNAL", "message": str(e)}
        await _update(scan, "scan.failed", {"status": "FAILED", "error": err},
                      status="FAILED", error=err)
    finally:
        if TASKS.get(scan_id) is asyncio.current_task():
            TASKS.pop(scan_id, None)


INFER_SLOT = asyncio.Semaphore(1)       # one scan at a time: a 512^3 volume needs 1-2 GB of RAM
STAGE_PROGRESS = {"PREPROCESS": 15, "DETECT": 55, "SEGMENT": 70, "CLASSIFY": 90, "EXPLAIN": 95}


async def run_pipeline(scan_id: str):
    scan = repo.get_scan(scan_id)
    if scan is None:
        return
    if not inference.weights_available():
        return await run_fake_pipeline(scan_id)       # no weights in ./weights yet: keep the fake behaviour

    ctx = {}                                          # the stages pass their results to each other through this dict
    path = repo.get_path(scan_id)
    mask_path = str(MASKS / f"{scan_id}.nii.gz")
    steps = [
        ("PREPROCESS", lambda: inference.preprocess(ctx, path, scan["format"])),
        ("DETECT",     lambda: inference.detect(ctx)),
        ("SEGMENT",    lambda: inference.segment(ctx, mask_path)),
        ("CLASSIFY",   lambda: inference.classify(ctx)),
        ("EXPLAIN",    lambda: None),                 # Grad-CAM heatmap: not implemented yet
    ]
    try:
        async with INFER_SLOT:
            for stage, work in steps:
                await _update(scan, "scan.status_changed", {"status": "RUNNING", "stage": stage},
                              status="RUNNING", stage=stage)
                await asyncio.to_thread(work)         # the models are blocking: keep them off the event loop
                pct = STAGE_PROGRESS[stage]
                await _update(scan, "scan.progress",
                              {"status": "RUNNING", "stage": stage, "progress": pct}, progress=pct)
        result = inference.build_result(scan_id, ctx, now_iso(), f"/api/v1/scans/{scan_id}/mask")
        repo.set_result(scan_id, result)
        await _update(scan, "scan.completed",
                      {"status": "SUCCEEDED", "result_url": f"/api/v1/scans/{scan_id}/result"},
                      status="SUCCEEDED", stage=None, progress=100)
    except Exception as e:      # CancelledError is not an Exception, so cancel passes through
        err = {"code": getattr(e, "code", "INTERNAL"), "message": str(e)}   # PipelineError carries its own code
        await _update(scan, "scan.failed", {"status": "FAILED", "error": err},
                      status="FAILED", error=err)
    finally:
        if TASKS.get(scan_id) is asyncio.current_task():
            TASKS.pop(scan_id, None)