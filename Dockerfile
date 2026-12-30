FROM python:3.14.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=0 UV_LINK_MODE=copy
# dbt writes compiled SQL and logs next to the project by default; keep them out of
# the image and writable for the unprivileged runtime user.
ENV DBT_PROFILES_DIR=/app/dbt DBT_TARGET_PATH=/tmp/dbt/target DBT_LOG_PATH=/tmp/dbt/logs
RUN pip install --no-cache-dir uv==0.13.6
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY LICENSE ./
COPY src ./src
COPY dbt ./dbt
# The runtime user is not root: make the code readable whatever modes the build host had.
RUN chmod -R a+rX /app/src /app/dbt

# Test image: runtime deps plus pytest and ruff.
FROM base AS test
RUN uv sync --locked --python-preference only-system
COPY tests ./tests
# Only so that lint covers the DAG; Airflow itself is not installed in this image.
COPY airflow ./airflow
ENV PATH="/app/.venv/bin:$PATH"
CMD ["pytest"]

# Runtime image: no dev tools.
FROM base AS runtime
LABEL org.opencontainers.image.source="https://github.com/SergioDreamer/drainlog-ca" \
      org.opencontainers.image.description="drainlog-ca: code only, no PHAC data" \
      org.opencontainers.image.licenses="Apache-2.0"
RUN uv sync --locked --no-dev --python-preference only-system
ENV PATH="/app/.venv/bin:$PATH"
RUN useradd --create-home drainlog
USER drainlog
ENTRYPOINT ["drainlog"]
