# Two stages: the builder installs the dependencies, the runtime image gets only the result.
# The runtime image has no uv, no compiler, and no test files.

FROM python:3.13-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.7.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
# Dependencies first: this layer stays cached until the lock file changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM python:3.13-slim AS runtime
RUN useradd --uid 1000 --no-create-home pipeline
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY settings.yaml ./
COPY humanica_pipeline/ ./humanica_pipeline/
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER 1000
ENTRYPOINT ["python", "-m", "humanica_pipeline.cli"]
