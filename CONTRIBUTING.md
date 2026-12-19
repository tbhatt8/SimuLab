# Contributing
Use the local setup in the README. Branch from main and include a small reproducible case with any bug report. For a solver change, include a numerical reference and identify the units. For a schema change, leave database/v1.py frozen and create a subsequent Alembic revision with upgrade and rollback paths. For a diagnostic change, keep the evaluation seed independent of training.

Run the checks in [the verification guide](docs/VERIFICATION.md). Include a screenshot for visible changes and document any untested platforms. Use disposable databases for fault injection. Keep captures synthetic and omit personal paths, connection strings, downloaded models and secrets. Describe AI assistance when applicable.
