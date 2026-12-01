# The frontend build is static files, so it runs once on the build machine for every target platform.
FROM --platform=$BUILDPLATFORM node:24-alpine AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
LABEL org.opencontainers.image.source="https://github.com/ojas2005/Repeatless" \
      org.opencontainers.image.description="Repeatless demo: finds repeated routines and drafts approval-gated automations, on synthetic data unless you add credentials."
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY repeatless/ ./repeatless/
COPY --from=frontend /web/dist ./frontend/dist
RUN useradd --create-home repeatless && mkdir .local && chown repeatless .local
USER repeatless
EXPOSE 8000
CMD ["uvicorn", "repeatless.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
