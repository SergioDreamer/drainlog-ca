# drainlog-ca

Snapshots PHAC National Wastewater Monitoring of Pathogens CSVs, profiles them and loads them into PostgreSQL to detect observed changes to published records and stale or missing data. See [docs/](docs/).

## Develop

Requires Docker. Tests and lint run inside the image (Python 3.14.11).

```sh
make lint test   # lint and tests in the container
make up          # local PostgreSQL 18
make down
make lock        # refresh uv.lock after editing pyproject.toml (needs uv)
```

PHAC data and snapshots are not part of this repository and are not covered by the code licence.
