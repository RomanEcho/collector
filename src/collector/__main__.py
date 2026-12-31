"""Entry point for the collector service."""

import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("collector")


def main() -> None:
    log.info("RomanEcho Collector starting")
    log.info("Not yet implemented")
    sys.exit(0)


if __name__ == "__main__":
    main()
