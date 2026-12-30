"""Filesystem job lifecycle; claimed inputs and failure logs remain recoverable."""
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import traceback


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def save_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
    os.replace(temporary, path)


@contextmanager
def track_job(path, root=Path("."), raise_errors=False):
    root = Path(root)
    path = Path(path)
    archive = root / "job_inputs"
    archive.mkdir(exist_ok=True)
    claimed = archive / path.name
    # Each generated input filename is unique; never overwrite archived inputs.
    if claimed.exists():
        raise FileExistsError(f"Input already archived: {claimed}")
    path.rename(claimed)
    fields = claimed.read_text(encoding="utf-8").strip().split()
    valid_id = len(fields) in (7, 8) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", fields[3])
    job_id = fields[3] if valid_id else claimed.stem
    folder = root / "results" / job_id
    folder.mkdir(parents=True, exist_ok=True)
    status_path = folder / "job.json"
    state = json.loads(status_path.read_text()) if status_path.exists() else {}
    state.pop("error", None)
    state.update(job_id=job_id, status="running", started_at=timestamp(), input_file=str(claimed))
    state.pop("finished_at", None)
    save_json(status_path, state)
    shutil.copy2(claimed, folder / "input.job")
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True,
                                           stderr=subprocess.DEVNULL).strip()
        dirty = bool(subprocess.check_output(["git", "diff", "--name-only"], cwd=root, text=True).strip())
    except (OSError, subprocess.CalledProcessError):
        revision, dirty = "unknown", None
    manifest.update(worker_revision=revision, tracked_changes_present=dirty, input_fields=fields,
                    started_at=state["started_at"],
                    worker_limit=os.environ.get("EXPITOPE_WORKERS", "8"),
                    cleavage_default_only=os.environ.get("EXPITOPE_PEPSICKLE_DEFAULT_ONLY", "1") == "1")
    try:
        release = json.loads((root / "docs/asset-manifest.json").read_text(encoding="utf-8"))
        manifest["data_release"] = release.get("version")
    except (OSError, ValueError):
        manifest["data_release"] = None
    assets = [root / "database/Expitope3_seq_database.fasta"]
    assets += list((root / "database").glob("pepsickle_*.tsv"))
    assets += list((root / "checkpoints").glob("*.ckpt"))
    assets += list((root / "expression_databases/pipeline").glob("*.tsv"))
    manifest["assets"] = [{"path": str(p), "bytes": p.stat().st_size,
                            "mtime_ns": p.stat().st_mtime_ns} for p in assets if p.exists()]
    save_json(manifest_path, manifest)
    with (folder / "worker.log").open("a", buffering=1, encoding="utf-8") as log:
        try:
            with redirect_stdout(log), redirect_stderr(log):
                # Invalid fields reach the caller's validation branch and are
                # recorded as a failed job without constructing unsafe paths.
                yield fields if valid_id else []
        except Exception as error:
            traceback.print_exc(file=log)
            state.update(status="failed", error=str(error), finished_at=timestamp())
            save_json(status_path, state)
            if raise_errors:
                raise
        else:
            state.update(status="completed", finished_at=timestamp())
            save_json(status_path, state)
            (root / "recent_finish").mkdir(exist_ok=True)
            shutil.copy2(claimed, root / "recent_finish/last_finish")
