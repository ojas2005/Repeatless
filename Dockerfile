FROM node:24-alpine AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY repeatless/ ./repeatless/
COPY --from=frontend /web/dist ./frontend/dist
EXPOSE 8000
CMD ["uvicorn", "repeatless.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
