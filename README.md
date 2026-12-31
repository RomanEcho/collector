# RomanEcho Collector

Automated discovery and download of Roman Space Telescope data from MAST.

## Overview

The Collector queries the [MAST archive](https://archive.stsci.edu/) for new public observations from the Nancy Grace Roman Space Telescope, identifies available data products, and schedules downloads for the processing pipeline.

## Features

- Periodic MAST archive polling
- Data product filtering (L2 calibrated, L4 catalogs)
- Resumable downloads with integrity verification
- Job creation for downstream processing
- Rate limiting and resource-aware scheduling

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
