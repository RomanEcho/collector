"""Download Roman data products from MAST."""

from __future__ import annotations

import hashlib
import logging
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from collector.db import Job, Observation

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from collector.config import Config

log = logging.getLogger("collector.download")

MAST_DOWNLOAD_URL = (
    "https://mast.stsci.edu/api/v0.1/Download/file/"
    "?uri=mast:ROMAN/product/{filename}"
)


def run_download_worker(session: Session, config: Config, worker_id: str) -> int:
    """Claim and process download jobs. Returns the number completed."""
    spool = Path(config.spool_dir)
    spool.mkdir(parents=True, exist_ok=True)
    completed = 0
    limit = config.max_downloads_per_cycle

    while completed < limit:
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
    """Atomically claim the next queued download job."""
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


def _execute_download(
    session: Session, job: Job, config: Config, spool: Path
) -> None:
    params = job.parameters or {}
    obs_id = params.get("obs_id", "")

    obs = session.query(Observation).filter(Observation.obs_id == obs_id).first()
    if obs is None:
        raise ValueError(f"Observation {obs_id} not found")

    obs_dir = spool / obs_id
    obs_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{obs_id}_cal.asdf"
    dest = obs_dir / filename
    url = MAST_DOWNLOAD_URL.format(filename=filename)

    log.info("Downloading %s → %s", filename, dest)
    t0 = time.time()

    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=600) as resp:
        with open(dest, "wb") as fh:
            sha = hashlib.sha256()
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                fh.write(chunk)
                sha.update(chunk)

    checksum = sha.hexdigest()
    dt = time.time() - t0
    size = dest.stat().st_size

    if size < 1024:
        dest.unlink(missing_ok=True)
        raise ValueError(f"Downloaded file too small ({size} bytes), likely an error page")

    speed_mbps = (size / 1024 / 1024) / dt if dt > 0 else 0
    log.info(
        "Downloaded %s: %.1f MB in %.1fs (%.1f MB/s), sha256=%s",
        obs_id,
        size / 1024 / 1024,
        dt,
        speed_mbps,
        checksum[:16],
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
            "sha256": checksum,
        },
    )
    session.add(process_job)
    session.commit()


def _fail_job(session: Session, job: Job) -> None:
    import traceback

    err = traceback.format_exc()[-500:]
    job.error_message = err

    if job.attempts >= job.max_attempts:
        job.status = "failed"
        log.error("Job %d permanently failed after %d attempts", job.id, job.attempts)
        if job.observation_id:
            obs = session.get(Observation, job.observation_id)
            if obs and obs.status == "discovered":
                obs.status = "skipped"
    else:
        job.status = "queued"
        log.warning(
            "Job %d will be retried (attempt %d/%d)",
            job.id,
            job.attempts,
            job.max_attempts,
        )
    session.commit()
