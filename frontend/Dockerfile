# Project Aether — frontend (Vite + React + TS)
#
# Hackathon tradeoff: single build stage that serves via `vite preview --host`
# instead of a build+nginx multi-stage setup. This is simpler and faster to
# get working under the 3-hour clock. Downside vs. nginx: `vite preview` is a
# small Node dev-grade static server (no gzip/caching tuning, slightly more
# memory than nginx) — acceptable for a judged demo, not for real production.
FROM node:20-alpine

WORKDIR /app

# Install deps first so this layer is cached across app-code changes.
COPY package*.json ./
RUN npm ci

# Copy the rest of the app and build the production bundle.
COPY . .

# NOTE: Vite inlines VITE_* variables into the JS bundle at BUILD time
# (import.meta.env.VITE_API_BASE_URL), not at container-start time. A plain
# `environment:` entry in docker-compose.yml only affects this container's
# runtime env — it will NOT reach code that already got bundled here unless
# it's also passed as a build ARG. Accept it as a build arg so both paths
# work; docker-compose.yml passes the same value via `build.args`.
ARG VITE_API_BASE_URL=http://localhost:8000
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

EXPOSE 5173

# Browser calls the backend directly at http://localhost:8000 (see root
# docker-compose.yml) — this is browser-side networking, not
# container-to-container, so no service-name DNS is involved here.
CMD ["npm", "run", "preview", "--", "--host", "0.0.0.0", "--port", "5173"]
