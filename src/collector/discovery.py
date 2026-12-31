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

    for product_level in config.calib_levels:
        log.info(
            "Querying MAST: instrument=%s, productLevel=%s",
            config.instruments,
            product_level,
        )
        try:
            results = missions.query_criteria(
                instrument_name=config.instruments,
                productLevel=str(product_level),
                select_cols=[
                    "fileSetName",
                    "instrument_name",
                    "optical_element",
                    "productLevel",
                    "exposure_time",
                    "ra",
                    "dec",
                    "target_ra",
                    "target_dec",
                    "program_title",
                    "calibration_software_version",
                ],
            )
        except Exception:
            log.exception("MAST query failed for productLevel=%s", product_level)
            continue

        log.info(
            "MAST returned %d products for productLevel=%s",
            len(results),
            product_level,
        )

        for row in results:
            fileset = str(row.get("fileSetName", ""))
            if not fileset:
                continue

            obs_id = fileset

            existing = (
                session.query(Observation).filter(Observation.obs_id == obs_id).first()
            )
            if existing:
                continue

            pl = row.get("productLevel", "")
            calib = _safe_int(str(pl).strip()) if pl else product_level

            obs = Observation(
                obs_id=obs_id,
                filter=str(row.get("optical_element", "")) or None,
                target_name=str(row.get("program_title", "")) or None,
                ra_center=_safe_float(row.get("ra")),
                dec_center=_safe_float(row.get("dec")),
                calib_level=calib,
                cal_software_version=str(
                    row.get("calibration_software_version", "")
                ),
                status="discovered",
            )
            session.add(obs)
            session.flush()

            job = Job(
                observation_id=obs.id,
                job_type="download",
                status="queued",
                priority=0,
                parameters={"obs_id": obs_id},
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
