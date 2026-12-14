FROM python:3.14.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=0 UV_LINK_MODE=copy
RUN pip install --no-cache-dir uv==0.13.6
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src

# Test image: runtime deps plus pytest and ruff.
FROM base AS test
RUN uv sync --locked --python-preference only-system
COPY tests ./tests
ENV PATH="/app/.venv/bin:$PATH"
CMD ["pytest"]

# Runtime image: no dev tools.
FROM base AS runtime
RUN uv sync --locked --no-dev --python-preference only-system
ENV PATH="/app/.venv/bin:$PATH"
RUN useradd --create-home drainlog
USER drainlog
ENTRYPOINT ["drainlog"]
