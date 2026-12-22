# A recipe for packing the whole app into one "container" that any host can run.
# Build and try it:  docker build -t gramcare app
#                    docker run -p 8000:8000 gramcare

# STEP 1: build the React website with Node.js.
FROM node:22-slim AS website
WORKDIR /build
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# STEP 2: the final image has only Python, our backend and the built website.
FROM python:3.13-slim
WORKDIR /srv/app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=website /build/dist /srv/app/web/dist

# Run as a normal user, not as the all-powerful "root" user.
RUN useradd --create-home gramcare && mkdir /data && chown gramcare /data
USER gramcare
ENV DATA_DIR=/data AI_MODE=rules PYTHONUNBUFFERED=1

# The host tells us which port to use through $PORT.
CMD ["sh", "-c", "exec uvicorn gramcare.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
