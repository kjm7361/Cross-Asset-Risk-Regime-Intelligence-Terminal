FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.30 /uv /bin/uv
ENV UV_PYTHON_DOWNLOADS=never OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --extra research --no-dev --no-install-project
COPY app app
ENV PATH="/app/.venv/bin:${PATH}"
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
