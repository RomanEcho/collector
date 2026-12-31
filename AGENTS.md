# Collector Development Guidelines

## Language and Tools

- Python 3.12+
- astroquery for MAST queries
- boto3 for S3 access to Roman data
- SQLAlchemy for database access
- pytest for testing

## Architecture

- The collector runs as a Docker container
- Communicates with PostgreSQL for job management
- Downloads go to a local spool directory, not S3
- After verification, creates jobs for the processor

## Code Style

- Format with black (line length 88)
- Sort imports with isort
- Type hints on all public functions
- Lint with ruff

## Testing

- Use small synthetic test data, not live MAST queries
- Mock external APIs in unit tests
- Integration tests may use real MAST in CI with rate limiting

## Commits

- English commit messages
- No Co-Authored-By trailers
- Work on feature branches, PR to main
