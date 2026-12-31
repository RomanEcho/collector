"""Download Roman data products from MAST/S3."""

from __future__ import annotations

import hashlib
import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import httpx

from collector.db import Job, Observation

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from collector.config import Config

log = logging.getLogger("collector.download")

MAST_DOWNLOAD_BASE = "https://mast.stsci.edu/api/v0.1/Download/file"


def run_download_worker(session: Session, config: Config, worker_id: str) -> int:
    """Claim and process download jobs. Returns the number completed."""
    spool = Path(config.spool_dir)
    spool.mkdir(parents=True, exist_ok=True)
    completed = 0

    while True:
        job = _claim_next_job(session, worker_id)
        if job is None:
            break

        try:
            _execute_download(session, job, config, spool)
            completed += 1
        except Exception:
            log.exception("Download failed for job %d", job.id)
            _fail_job(session, job)

    log.info("Worker %s completed %d downloads", worker_id, completed)
    return completed


def _claim_next_job(session: Session, worker_id: str) -> Job | None:
    """Atomically claim the next queued download job via SELECT FOR UPDATE SKIP LOCKED."""
    result = session.execute(
        Job.__table__.select()
        .where(Job.job_type == "download")
        .where(Job.status == "queued")
        .order_by(Job.priority.desc(), Job.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    row = result.first()
    if row is None:
        return None

    job = session.get(Job, row.id)
    if job is None:
        return None

    job.status = "downloading"
    job.worker_id = worker_id
    job.started_at = datetime.now(UTC)
    job.attempts += 1
    session.commit()
    return job


def _execute_download(session: Session, job: Job, config: Config, spool: Path) -> None:
    params = job.parameters or {}
    obs_id = params.get("obs_id", "")
    uri = params.get("uri", "")

    obs = session.query(Observation).filter(Observation.obs_id == obs_id).first()
    if obs is None:
        raise ValueError(f"Observation {obs_id} not found")

    obs_dir = spool / obs_id
    obs_dir.mkdir(parents=True, exist_ok=True)

    if uri.startswith("mast:"):
        url = f"{MAST_DOWNLOAD_BASE}?uri={uri}"
    else:
        url = uri

    filename = obs_id + "_cal.asdf"
    dest = obs_dir / filename

    log.info("Downloading %s → %s", obs_id, dest)
    t0 = time.time()

    with httpx.stream("GET", url, timeout=300.0, follow_redirects=True) as resp:
        resp.raise_for_status()
        sha = hashlib.sha256()
        size = 0
        with open(dest, "wb") as f:
            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                f.write(chunk)
                sha.update(chunk)
                size += len(chunk)

    dt = time.time() - t0
    speed_mbps = (size / 1024 / 1024) / dt if dt > 0 else 0

    log.info(
        "Downloaded %s: %.1f MB in %.1fs (%.1f MB/s), sha256=%s",
        obs_id,
        size / 1024 / 1024,
        dt,
        speed_mbps,
        sha.hexdigest()[:16],
    )

    obs.status = "downloaded"
    obs.file_size_bytes = size
    obs.download_date = datetime.now(UTC)

    job.status = "completed"
    job.completed_at = datetime.now(UTC)

    process_job = Job(
        observation_id=obs.id,
        job_type="process",
        status="queued",
        priority=0,
        parameters={
            "obs_id": obs_id,
            "file_path": str(dest),
            "sha256": sha.hexdigest(),
        },
    )
    session.add(process_job)
    session.commit()


def _fail_job(session: Session, job: Job) -> None:
    import traceback

    job.error_message = traceback.format_exc()[-500:]
    if job.attempts >= job.max_attempts:
        job.status = "failed"
        log.error("Job %d permanently failed after %d attempts", job.id, job.attempts)
    else:
        job.status = "queued"
        log.warning(
            "Job %d will be retried (attempt %d/%d)",
            job.id,
            job.attempts,
            job.max_attempts,
        )
    session.commit()
