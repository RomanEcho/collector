"""Discover new Roman observations from MAST."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from astroquery.mast import MastMissions

from collector.db import Job, Observation

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from collector.config import Config

log = logging.getLogger("collector.discovery")


def discover_observations(
    session: Session, config: Config, *, batch_size: int = 100
) -> int:
    """Query MAST for new Roman WFI observations, store metadata, create download jobs.

    Returns the number of newly discovered observations.
    """
    missions = MastMissions(mission="roman")
    new_count = 0

    for calib_level in config.calib_levels:
        log.info(
            "Querying MAST: instrument=%s, calib_level=%d",
            config.instruments,
            calib_level,
        )
        try:
            results = missions.query_criteria(
                instrument_name=config.instruments,
                calib_level=calib_level,
                select_cols=[
                    "filename",
                    "instrument_name",
                    "filter",
                    "calib_level",
                    "file_size",
                    "s_ra",
                    "s_dec",
                    "target_name",
                    "uri",
                ],
            )
        except Exception:
            log.exception("MAST query failed for calib_level=%d", calib_level)
            continue

        log.info(
            "MAST returned %d products for calib_level=%d", len(results), calib_level
        )

        for row in results:
            filename = str(row.get("filename", ""))
            if not filename:
                continue

            obs_id = filename.rsplit(".", 1)[0]

            existing = (
                session.query(Observation).filter(Observation.obs_id == obs_id).first()
            )
            if existing:
                continue

            obs = Observation(
                obs_id=obs_id,
                filter=str(row.get("filter", "")),
                target_name=str(row.get("target_name", "")),
                ra_center=_safe_float(row.get("s_ra")),
                dec_center=_safe_float(row.get("s_dec")),
                calib_level=calib_level,
                file_size_bytes=_safe_int(row.get("file_size")),
                mast_uri=str(row.get("uri", "")),
                status="discovered",
            )
            session.add(obs)
            session.flush()

            job = Job(
                observation_id=obs.id,
                job_type="download",
                status="queued",
                priority=0,
                parameters={"obs_id": obs_id, "uri": obs.mast_uri or ""},
            )
            session.add(job)
            new_count += 1

            if new_count % batch_size == 0:
                session.commit()
                log.info("Committed %d new observations so far", new_count)

    session.commit()
    log.info("Discovery complete: %d new observations", new_count)
    return new_count


def _safe_float(val: object) -> float | None:
    try:
        return float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _safe_int(val: object) -> int | None:
    try:
        return int(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
