"""Entry point for the collector service."""

from __future__ import annotations

import logging
import os
import signal
import sys
import time

from collector.config import Config
from collector.db import check_connection, make_session
from collector.discovery import discover_observations
from collector.download import run_download_worker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("collector")

_shutdown = False


def _handle_signal(signum: int, frame: object) -> None:
    global _shutdown
    log.info("Received signal %d, shutting down gracefully", signum)
    _shutdown = True


def main() -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    config = Config()
    worker_id = f"collector-{os.getpid()}"

    log.info("RomanEcho Collector starting (worker=%s)", worker_id)
    log.info("DB: %s:%d/%s", config.db_host, config.db_port, config.db_name)

    if not check_connection(config):
        log.error("Cannot connect to database, exiting")
        sys.exit(1)

    Session = make_session(config)
    log.info("Connected to database")

    while not _shutdown:
        try:
            with Session() as session:
                new = discover_observations(session, config)
                log.info("Discovery found %d new observations", new)

            with Session() as session:
                done = run_download_worker(session, config, worker_id)
                log.info("Download worker completed %d jobs", done)

        except Exception:
            log.exception("Cycle failed, will retry after interval")

        if not _shutdown:
            log.info("Sleeping %ds until next cycle", config.discovery_interval)
            for _ in range(config.discovery_interval):
                if _shutdown:
                    break
                time.sleep(1)

    log.info("Collector shut down cleanly")


if __name__ == "__main__":
    main()
