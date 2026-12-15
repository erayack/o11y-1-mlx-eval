FROM golang:1.23.6 AS engine
WORKDIR /build
COPY go.mod go.sum ./
RUN go mod download
COPY main.go ./
RUN CGO_ENABLED=0 go build -trimpath -o worker .

FROM node:24.16.0-slim AS web
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/index.html apps/web/main.tsx apps/web/Feedback.tsx apps/web/style.css ./
COPY apps/web/public/feedback.json ./public/feedback.json
RUN ./node_modules/.bin/vite build

FROM python:3.13.11-slim
WORKDIR /app
COPY requirements/server.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=engine /build/worker ./
COPY --from=web /web/dist apps/web/dist
COPY datasets/ datasets/
COPY artifacts/ artifacts/
COPY lab/__init__.py lab/api.py lab/audit.py lab/fixtures.py ./lab/
USER 1000:1000
EXPOSE 7860
CMD ["uvicorn","lab.api:app","--host","0.0.0.0","--port","7860","--limit-concurrency","20","--no-access-log"]
