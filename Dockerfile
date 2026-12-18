FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim-bookworm AS native
RUN apt-get update && apt-get install -y --no-install-recommends g++ cmake make && rm -rf /var/lib/apt/lists/*
WORKDIR /lab
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY simulation-engine simulation-engine
RUN cmake -S simulation-engine -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF && cmake --build build -j2 && cmake --install build --prefix .

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* && useradd -m worker
WORKDIR /lab
COPY --from=native /usr/local /usr/local
COPY --from=native /lab/thermal*.so ./
COPY --from=web /web/dist frontend/dist
COPY backend backend
COPY database database
COPY ml ml
COPY alembic.ini .
USER worker
EXPOSE 8000
CMD ["sh","-c","python -m alembic upgrade head && exec python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000"]
