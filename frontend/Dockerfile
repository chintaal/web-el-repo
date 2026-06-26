# ── Stage 1: Dependencies (shared by dev/build) ──────────────────────────────
FROM node:20-alpine AS deps

WORKDIR /app

COPY package*.json ./
RUN npm install

# ── Stage 2: Dev image (used by docker-compose frontend) ─────────────────────
FROM deps AS dev

WORKDIR /app

COPY . .

ENV FRONTEND_PORT=5173
EXPOSE ${FRONTEND_PORT}

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

# ── Stage 3: Build ───────────────────────────────────────────────────────────
FROM deps AS builder

WORKDIR /app

COPY . .

# VITE_API_URL is baked in at build time — MUST be passed via --build-arg
ARG VITE_API_URL
ENV VITE_API_URL=$VITE_API_URL
ARG VITE_SUPABASE_URL
ENV VITE_SUPABASE_URL=$VITE_SUPABASE_URL
ARG VITE_SUPABASE_ANON_KEY
ENV VITE_SUPABASE_ANON_KEY=$VITE_SUPABASE_ANON_KEY

RUN npm run build

# ── Stage 2: Runtime ─────────────────────────────────────────────────────────
FROM node:20-alpine AS runner

WORKDIR /app

COPY --from=builder /app/build ./build
COPY --from=builder /app/package*.json ./

# Install only production deps for the Node adapter server
RUN npm install --omit=dev

ENV FRONTEND_PORT=3000
EXPOSE ${FRONTEND_PORT}

# ORIGIN must match the public URL of this service (set via env at deploy time)
# No default — must be provided via docker run -e or deployment config

CMD ["node", "build"]
