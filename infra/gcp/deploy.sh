#!/usr/bin/env bash
# =============================================================================
# Textbook Tools — GCP Deploy
# =============================================================================
# Builds, deploys, and verifies all services on Cloud Run.
# Set FRONTEND_DOMAIN and API_DOMAIN in envs/production.env before deploying.
#
# Usage (run from anywhere; or `make deploy*`):
#   ./infra/gcp/deploy.sh                   # deploy Document Intelligence + backend + frontend + migrate
#   ./infra/gcp/deploy.sh --backend-only    # backend only (still wires DOCUMENT_INTELLIGENCE_URL if DI exists)
#   ./infra/gcp/deploy.sh --frontend-only   # frontend only
#   ./infra/gcp/deploy.sh --di-only         # Document Intelligence Cloud Run only
#   ./infra/gcp/deploy.sh --skip-di         # skip DI build/deploy (backend keeps existing DI URL)
#   ./infra/gcp/deploy.sh --skip-parsers    # skip parser sidecars (requires explicit DI_*_URL)
#   ./infra/gcp/deploy.sh --skip-migrate    # skip Alembic migrations
#   ./infra/gcp/deploy.sh --dry-run         # show what would happen
#
# Environment:
#   GCP_PROJECT_ID  — required (or will prompt)
#   GCP_REGION      — defaults to asia-south1
#   FRONTEND_DOMAIN — from envs/production.env
#   API_DOMAIN      — from envs/production.env
#   DI_SERVICE_NAME — defaults to textbook-document-intelligence
#   DI_DOCLING_SERVE_URL / DI_MINERU_API_URL — optional explicit parser endpoints
#   DOCLING_SERVICE_NAME / MINERU_SERVICE_NAME — fallback Cloud Run service names
# =============================================================================
set -euo pipefail

# ── Ensure gcloud is on PATH (Homebrew install on macOS) ────────────────────
for p in /opt/homebrew/share/google-cloud-sdk/bin /usr/local/share/google-cloud-sdk/bin; do
  [[ -d "$p" ]] && export PATH="$p:$PATH" && break
done
command -v gcloud >/dev/null 2>&1 || { echo "ERROR: gcloud not found. Install Google Cloud SDK first." >&2; exit 1; }

# ── Config ──────────────────────────────────────────────────────────────────
# SCRIPT_DIR = this script's dir (infra/gcp). Cloudbuild configs live in
# SCRIPT_DIR/cloudbuild/. REPO_ROOT = repository root (two levels up) and is
# the Docker build context + location of the root .env.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
# Source root .env if available (for BACKEND_SERVICE_NAME, etc.)
[[ -f "$REPO_ROOT/.env" ]] && set -a && source "$REPO_ROOT/.env" && set +a

PROJECT_ID="${GCP_PROJECT_ID:-}"
REGION="${GCP_REGION:-asia-south1}"
BACKEND_SERVICE="${BACKEND_SERVICE_NAME:-textbook-backend}"
FRONTEND_SERVICE="${FRONTEND_SERVICE_NAME:-textbook-frontend}"
MIGRATE_JOB="${MIGRATE_JOB_NAME:-textbook-migrate}"
DATABASE_URL_SECRET="${DATABASE_URL_SECRET_NAME:-textbook-database-url}"
DI_SERVICE="${DI_SERVICE_NAME:-textbook-document-intelligence}"
DOCLING_SERVICE="${DOCLING_SERVICE_NAME:-textbook-docling-serve}"
MINERU_SERVICE="${MINERU_SERVICE_NAME:-textbook-mineru-api}"
DI_DOCLING_SERVE_URL_ENV="${DI_DOCLING_SERVE_URL:-}"
DI_MINERU_API_URL_ENV="${DI_MINERU_API_URL:-}"
DI_MINERU_BACKEND_ENV="${DI_MINERU_BACKEND:-pipeline}"
DI_MINERU_PARSE_METHOD_ENV="${DI_MINERU_PARSE_METHOD:-auto}"
MINERU_MODEL_SOURCE_ENV="${MINERU_MODEL_SOURCE:-huggingface}"
DOCLING_IMAGE="${DOCLING_IMAGE:-quay.io/docling-project/docling-serve-cpu:latest}"
PROJECT_NUMBER=""

# ── Custom domain config ────────────────────────────────────────────────────
FRONTEND_DOMAIN="${FRONTEND_DOMAIN:-}"
API_DOMAIN="${API_DOMAIN:-}"

# ── Cloud Run resource sizing (from env or production defaults) ─────────────
BACKEND_MEMORY="${BACKEND_MEMORY:-1Gi}"
BACKEND_CPU="${BACKEND_CPU:-2}"
BACKEND_MIN_INSTANCES="${BACKEND_MIN_INSTANCES:-1}"
BACKEND_MAX_INSTANCES="${BACKEND_MAX_INSTANCES:-5}"
BACKEND_CONCURRENCY="${BACKEND_CONCURRENCY:-20}"
BACKEND_TIMEOUT="${BACKEND_TIMEOUT:-900}"

FRONTEND_MEMORY="${FRONTEND_MEMORY:-512Mi}"
FRONTEND_CPU="${FRONTEND_CPU:-1}"
FRONTEND_MIN_INSTANCES="${FRONTEND_MIN_INSTANCES:-1}"
FRONTEND_MAX_INSTANCES="${FRONTEND_MAX_INSTANCES:-5}"
FRONTEND_CONCURRENCY="${FRONTEND_CONCURRENCY:-80}"

DI_MEMORY="${DI_MEMORY:-4Gi}"
DI_CPU="${DI_CPU:-2}"
DI_MIN_INSTANCES="${DI_MIN_INSTANCES:-0}"
DI_MAX_INSTANCES="${DI_MAX_INSTANCES:-2}"
DI_CONCURRENCY="${DI_CONCURRENCY:-2}"

PARSER_MEMORY="${PARSER_MEMORY:-8Gi}"
PARSER_CPU="${PARSER_CPU:-4}"
PARSER_MIN_INSTANCES="${PARSER_MIN_INSTANCES:-0}"
PARSER_MAX_INSTANCES="${PARSER_MAX_INSTANCES:-1}"

# ── Flags ───────────────────────────────────────────────────────────────────
DEPLOY_BACKEND=true
DEPLOY_FRONTEND=true
DEPLOY_DI=true
DEPLOY_PARSERS=true
RUN_MIGRATE=true
DRY_RUN=false

for arg in "$@"; do
  case "$arg" in
    --backend-only)  DEPLOY_FRONTEND=false; DEPLOY_DI=false ;;
    --frontend-only) DEPLOY_BACKEND=false; DEPLOY_DI=false ;;
    --di-only)       DEPLOY_BACKEND=false; DEPLOY_FRONTEND=false; RUN_MIGRATE=false; DEPLOY_DI=true; DEPLOY_PARSERS=true ;;
    --skip-di)       DEPLOY_DI=false ;;
    --skip-parsers)  DEPLOY_PARSERS=false ;;
    --skip-migrate)  RUN_MIGRATE=false     ;;
    --dry-run)       DRY_RUN=true          ;;
    -h|--help)
      sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'
      exit 0 ;;
    *) echo "Unknown flag: $arg" >&2; exit 1 ;;
  esac
done

# ── Helpers ─────────────────────────────────────────────────────────────────
BOLD='\033[1m'  DIM='\033[2m'  RESET='\033[0m'
BLUE='\033[1;34m'  GREEN='\033[1;32m'  RED='\033[1;31m'  YELLOW='\033[1;33m'

info()    { echo -e "${BLUE}▸${RESET} $*"; }
success() { echo -e "${GREEN}✓${RESET} $*"; }
warn()    { echo -e "${YELLOW}⚠${RESET} $*"; }
die()     { echo -e "${RED}✗${RESET} $*" >&2; exit 1; }

timer_start() { _timer_start=$(date +%s); }
timer_show()  { echo -e "  ${DIM}($(( $(date +%s) - _timer_start ))s)${RESET}"; }

# Wrapper that prints the command in dry-run mode, or executes it
run() {
  if $DRY_RUN; then
    echo -e "  ${DIM}[dry-run] $*${RESET}"
  else
    "$@"
  fi
}

regional_run_url() {
  local service_name="$1"
  [[ -n "$PROJECT_NUMBER" ]] || die "PROJECT_NUMBER not loaded"
  echo "https://${service_name}-${PROJECT_NUMBER}.${REGION}.run.app"
}

join_unique_origins() {
  local first="$1"
  local second="$2"
  if [[ -z "$second" || "$first" == "$second" ]]; then
    echo "$first"
  else
    echo "$first $second"
  fi
}

# Looks up the current frontend URLs and patches ALLOWED_ORIGINS on the backend.
# Safe to call after either a backend-only or a full deploy.
# Always includes the custom domain origins so CORS works after domain mapping.
update_cors() {
  local fe_url
  fe_url=$(gcloud run services describe "$FRONTEND_SERVICE" \
    --region="$REGION" --format="value(status.url)" 2>/dev/null || echo "")
  [[ -z "$fe_url" ]] && { warn "Frontend service not found — skipping CORS update"; return; }
  local fe_regional_url
  fe_regional_url="$(regional_run_url "$FRONTEND_SERVICE")"

  # Always include the custom domain origins from FRONTEND_DOMAIN / API_DOMAIN
  # are allowed by the backend's CORS policy.
  local allowed_origins
  allowed_origins="https://${FRONTEND_DOMAIN} https://www.${FRONTEND_DOMAIN}"
  [[ "$fe_url" != "https://${FRONTEND_DOMAIN}" ]] && allowed_origins="${allowed_origins} ${fe_url}"
  [[ -n "$fe_regional_url" && "$fe_regional_url" != "$fe_url" ]] && allowed_origins="${allowed_origins} ${fe_regional_url}"

  info "Setting ALLOWED_ORIGINS → $allowed_origins"
  gcloud run services update "$BACKEND_SERVICE" \
    --region="$REGION" \
    --update-env-vars="^|^ALLOWED_ORIGINS=${allowed_origins}" \
    --quiet
  success "CORS configured"
}

# Canonical HTTPS URL for server-to-server calls (stable per revision).
di_canonical_url() {
  [[ -n "$PROJECT_NUMBER" ]] || die "PROJECT_NUMBER not loaded"
  regional_run_url "$DI_SERVICE"
}

# If the DI Cloud Run service exists, return its canonical URL; else empty.
try_resolve_di_url() {
  if $DRY_RUN; then
    echo ""
    return
  fi
  if gcloud run services describe "$DI_SERVICE" --region="$REGION" &>/dev/null; then
    di_canonical_url
  else
    echo ""
  fi
}

try_resolve_service_url() {
  local service_name="$1"
  if $DRY_RUN; then
    echo "$(regional_run_url "$service_name")"
    return
  fi
  if gcloud run services describe "$service_name" --region="$REGION" &>/dev/null; then
    regional_run_url "$service_name"
  else
    echo ""
  fi
}

patch_backend_document_intelligence_url() {
  local di_url="$1"
  [[ -z "$di_url" ]] && { warn "Document Intelligence not deployed — backend DOCUMENT_INTELLIGENCE_URL unchanged"; return; }
  info "Setting backend DOCUMENT_INTELLIGENCE_URL (Cloud Run) …"
  run gcloud run services update "$BACKEND_SERVICE" \
    --region="$REGION" \
    --update-env-vars="DOCUMENT_INTELLIGENCE_URL=${di_url}" \
    --quiet
  success "Backend → Document Intelligence wired"
}

wait_for_health() {
  local service_name="$1"
  local path="$2"
  local timeout_s="${3:-600}"
  local interval_s=10

  if $DRY_RUN; then
    info "[dry-run] Would wait for ${service_name} health at ${path}"
    return 0
  fi

  local service_url
  service_url="$(gcloud run services describe "$service_name" --region="$REGION" --format="value(status.url)" 2>/dev/null || echo "")"
  [[ -z "$service_url" ]] && die "Could not resolve URL for service '$service_name'"

  local deadline=$(( $(date +%s) + timeout_s ))
  while (( $(date +%s) < deadline )); do
    local code
    code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 20 "${service_url}${path}" 2>/dev/null || echo "000")
    if [[ "$code" == "200" ]]; then
      success "${service_name} healthy (HTTP 200)"
      return 0
    fi
    info "Waiting for ${service_name} health (${code}) …"
    sleep "$interval_s"
  done

  die "${service_name} did not become healthy within ${timeout_s}s (${service_url}${path})"
}

deploy_parser_services() {
  local mineru_image="${AR_HOST}/${PROJECT_ID}/textbook-tools/textbook-mineru-api"
  # Cloud Run only accepts images from gcr.io, docker.pkg.dev, or docker.io.
  # Mirror the upstream quay.io Docling image into the project's Artifact Registry
  # before deploying so Cloud Run can pull it without a remote-repo setup.
  local docling_ar_image="${AR_HOST}/${PROJECT_ID}/textbook-tools/docling-serve-cpu:latest"

  info "Deploying parser sidecars (Docling + MinerU) …"

  info "Mirroring Docling image (${DOCLING_IMAGE}) → Artifact Registry …"
  timer_start
  run gcloud builds submit --no-source \
    --config="$SCRIPT_DIR/cloudbuild/docling-mirror.yaml" \
    --substitutions="_SOURCE_IMAGE=${DOCLING_IMAGE},_IMAGE=${docling_ar_image}" \
    --timeout=1200 \
    --quiet
  success "Docling image mirrored to ${docling_ar_image}"; timer_show

  info "Deploying docling-serve to Cloud Run …"
  run gcloud run deploy "$DOCLING_SERVICE" \
    --image="${docling_ar_image}" \
    --region="$REGION" \
    --platform=managed \
    --memory="${PARSER_MEMORY}" \
    --cpu="${PARSER_CPU}" \
    --min-instances="${PARSER_MIN_INSTANCES}" \
    --max-instances="${PARSER_MAX_INSTANCES}" \
    --concurrency=1 \
    --timeout=1800 \
    --port=5001 \
    --allow-unauthenticated \
    --set-env-vars="DOCLING_SERVE_ENABLE_UI=false" \
    --quiet
  wait_for_health "$DOCLING_SERVICE" "/health" 1200

  info "Building mineru-api image …"
  run gcloud builds submit "$REPO_ROOT/document-intelligence/docker/mineru-api" \
    --tag="${mineru_image}" \
    --timeout=3600 \
    --quiet

  info "Deploying mineru-api to Cloud Run …"
  run gcloud run deploy "$MINERU_SERVICE" \
    --image="${mineru_image}" \
    --region="$REGION" \
    --platform=managed \
    --memory="${PARSER_MEMORY}" \
    --cpu="${PARSER_CPU}" \
    --min-instances="${PARSER_MIN_INSTANCES}" \
    --max-instances="${PARSER_MAX_INSTANCES}" \
    --concurrency=1 \
    --timeout=1800 \
    --port=8000 \
    --allow-unauthenticated \
    --startup-probe="timeoutSeconds=240,periodSeconds=240,failureThreshold=10,tcpSocket.port=8000" \
    --set-env-vars="MINERU_PORT=8000,MINERU_MODEL_SOURCE=${MINERU_MODEL_SOURCE_ENV}" \
    --quiet
  wait_for_health "$MINERU_SERVICE" "/health" 1800
}

# ── Validate project ───────────────────────────────────────────────────────
[[ -z "$PROJECT_ID" ]] && read -rp "GCP Project ID: " PROJECT_ID
[[ -z "$PROJECT_ID" ]] && die "PROJECT_ID required"

AR_HOST="${REGION}-docker.pkg.dev"
BACKEND_IMAGE="${AR_HOST}/${PROJECT_ID}/textbook-tools/textbook-backend"
FRONTEND_IMAGE="${AR_HOST}/${PROJECT_ID}/textbook-tools/textbook-frontend"
DI_IMAGE="${AR_HOST}/${PROJECT_ID}/textbook-tools/textbook-document-intelligence"

run gcloud config set project "$PROJECT_ID" --quiet

# Quick sanity check: verify project is accessible
if ! $DRY_RUN; then
  gcloud projects describe "$PROJECT_ID" --format="value(projectId)" >/dev/null 2>&1 \
    || die "Cannot access project '$PROJECT_ID'. Check permissions or run: gcloud auth login"
  PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format="value(projectNumber)")"
  gcloud secrets describe "$DATABASE_URL_SECRET" --project="$PROJECT_ID" >/dev/null 2>&1 \
    || die "Required Secret Manager secret '$DATABASE_URL_SECRET' not found in project '$PROJECT_ID'"
else
  PROJECT_NUMBER="PROJECT_NUMBER"
fi

echo ""
echo -e "${BOLD}Books-to-Anki Deploy${RESET}"
echo -e "  Project:  ${PROJECT_ID}"
echo -e "  Region:   ${REGION}"
echo -e "  Doc Intel: $($DEPLOY_DI && echo 'yes' || echo 'skip')"
echo -e "  Parsers:  $($DEPLOY_PARSERS && echo 'yes' || echo 'skip')"
echo -e "  Backend:  $($DEPLOY_BACKEND && echo 'yes' || echo 'skip')"
echo -e "  Frontend: $($DEPLOY_FRONTEND && echo 'yes' || echo 'skip')"
echo -e "  Migrate:  $($RUN_MIGRATE && echo 'yes' || echo 'skip')"
$DRY_RUN && echo -e "  ${YELLOW}DRY RUN — no changes will be made${RESET}"
echo ""

TOTAL_START=$(date +%s)

DI_CANONICAL_URL=""

# ═══════════════════════════════════════════════════════════════════════════
# DOCUMENT INTELLIGENCE (before backend — backend needs its URL)
# ═══════════════════════════════════════════════════════════════════════════
if $DEPLOY_DI; then
  if $DEPLOY_PARSERS; then
    deploy_parser_services
  fi

  info "Building Document Intelligence image …"
  timer_start
  run gcloud builds submit "$REPO_ROOT" \
    --config="$SCRIPT_DIR/cloudbuild/document-intelligence.yaml" \
    --substitutions="_IMAGE=${DI_IMAGE}" \
    --timeout=3600 \
    --quiet
  success "Document Intelligence image built"; timer_show

  DI_DOCLING_URL="${DI_DOCLING_SERVE_URL_ENV:-$(try_resolve_service_url "$DOCLING_SERVICE")}"
  DI_MINERU_URL="${DI_MINERU_API_URL_ENV:-$(try_resolve_service_url "$MINERU_SERVICE")}"
  [[ -z "$DI_DOCLING_URL" ]] && die "DI_DOCLING_SERVE_URL is empty and parser service '$DOCLING_SERVICE' was not found"
  [[ -z "$DI_MINERU_URL" ]] && die "DI_MINERU_API_URL is empty and parser service '$MINERU_SERVICE' was not found"

  info "Deploying Document Intelligence to Cloud Run …"
  timer_start
  run gcloud run deploy "$DI_SERVICE" \
    --image="$DI_IMAGE" \
    --region="$REGION" \
    --platform=managed \
    --memory="${DI_MEMORY}" \
    --cpu="${DI_CPU}" \
    --min-instances="${DI_MIN_INSTANCES}" \
    --max-instances="${DI_MAX_INSTANCES}" \
    --concurrency="${DI_CONCURRENCY}" \
    --timeout=900 \
    --port=8040 \
    --allow-unauthenticated \
    --set-env-vars="^|^ENVIRONMENT=production|DI_PORT=8040|DI_DEBUG=false|DI_ALLOWED_ORIGINS=*|HF_HOME=/tmp/hf-cache|TRANSFORMERS_CACHE=/tmp/hf-cache|DI_DOCLING_SERVE_URL=${DI_DOCLING_URL}|DI_MINERU_API_URL=${DI_MINERU_URL}|DI_MINERU_BACKEND=${DI_MINERU_BACKEND_ENV}|DI_MINERU_PARSE_METHOD=${DI_MINERU_PARSE_METHOD_ENV}" \
    --quiet
  success "Document Intelligence deployed"; timer_show

  if ! $DRY_RUN; then
    DI_CANONICAL_URL="$(di_canonical_url)"
    DI_PUBLIC_URL="$(gcloud run services describe "$DI_SERVICE" \
      --region="$REGION" --format="value(status.url)" 2>/dev/null || echo "")"
    info "Document Intelligence URL: ${DI_PUBLIC_URL:-$DI_CANONICAL_URL}"
    wait_for_health "$DI_SERVICE" "/health" 900
  else
    DI_CANONICAL_URL="$(di_canonical_url)"
  fi
else
  DI_CANONICAL_URL="$(try_resolve_di_url)"
fi

# ═══════════════════════════════════════════════════════════════════════════
# BACKEND
# ═══════════════════════════════════════════════════════════════════════════
if $DEPLOY_BACKEND; then
  # ── Build ──
  # Uses cloudbuild/backend.yaml so DOCKER_BUILDKIT=1 is set, enabling
  # --mount=type=cache directives in the Dockerfile.
  info "Building backend image …"
  timer_start
  run gcloud builds submit "$REPO_ROOT" \
    --config="$SCRIPT_DIR/cloudbuild/backend.yaml" \
    --substitutions="_IMAGE=${BACKEND_IMAGE}" \
    --timeout=600 \
    --quiet
  success "Backend image built"; timer_show

  # ── Deploy ──
  info "Deploying backend to Cloud Run …"
  timer_start
  run gcloud run deploy "$BACKEND_SERVICE" \
    --image="$BACKEND_IMAGE" \
    --region="$REGION" \
    --memory="${BACKEND_MEMORY}" \
    --cpu="${BACKEND_CPU}" \
    --min-instances="${BACKEND_MIN_INSTANCES}" \
    --max-instances="${BACKEND_MAX_INSTANCES}" \
    --concurrency="${BACKEND_CONCURRENCY}" \
    --timeout="${BACKEND_TIMEOUT}" \
    --quiet
  success "Backend deployed"; timer_show

  # Wire DOCUMENT_INTELLIGENCE_URL from env / Cloud Run (never hardcoded in the image).
  if ! $DRY_RUN; then
    WIRE_DI_URL="${DI_CANONICAL_URL:-}"
    [[ -z "$WIRE_DI_URL" ]] && WIRE_DI_URL="$(try_resolve_di_url)"
    if [[ -n "$WIRE_DI_URL" ]]; then
      patch_backend_document_intelligence_url "$WIRE_DI_URL"
    fi
  fi

  # ── Migrate ──
  if $RUN_MIGRATE; then
    info "Running database migrations …"
    timer_start
    # Create-or-update: try update first (faster), fall back to create
    run gcloud run jobs update "$MIGRATE_JOB" \
      --image="$BACKEND_IMAGE" \
      --region="$REGION" \
      --set-secrets="DATABASE_URL=${DATABASE_URL_SECRET}:latest" \
      --quiet 2>/dev/null \
    || run gcloud run jobs create "$MIGRATE_JOB" \
      --image="$BACKEND_IMAGE" \
      --region="$REGION" \
      --command="alembic" \
      --args="upgrade,head" \
      --set-secrets="DATABASE_URL=${DATABASE_URL_SECRET}:latest" \
      --quiet
    run gcloud run jobs execute "$MIGRATE_JOB" \
      --region="$REGION" \
      --wait \
      --quiet
    success "Migrations applied"; timer_show
  fi

  # ── Health check ──
  if ! $DRY_RUN; then
    BACKEND_URL=$(gcloud run services describe "$BACKEND_SERVICE" \
      --region="$REGION" --format="value(status.url)" 2>/dev/null || echo "")
    BACKEND_REGIONAL_URL="$(regional_run_url "$BACKEND_SERVICE")"
    if [[ -n "$BACKEND_URL" ]]; then
      info "Checking backend health …"
      HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 15 "${BACKEND_URL}/docs" 2>/dev/null || echo "000")
      if [[ "$HTTP_CODE" =~ ^(200|301|302)$ ]]; then
        success "Backend healthy (HTTP $HTTP_CODE) — $BACKEND_URL"
      else
        warn "Backend returned HTTP $HTTP_CODE — may still be starting (cold start)"
      fi
    fi

    # When deploying backend only, update CORS immediately from the existing
    # frontend service (so --backend-only deploys don't leave CORS broken).
    if ! $DEPLOY_FRONTEND; then
      update_cors
    fi
  fi
fi

# ═══════════════════════════════════════════════════════════════════════════
# FRONTEND
# ═══════════════════════════════════════════════════════════════════════════
if $DEPLOY_FRONTEND; then
  # Resolve backend URL for server-side wiring.
  # The VITE_API_URL baked into the frontend image is always the custom domain
  # (https://${API_DOMAIN}) so the browser always uses that URL.
  # The server-side BACKEND_URL uses the regional Cloud Run URL for container-to-
  # container calls (lower latency, no egress charge).
  if ! $DRY_RUN; then
    BACKEND_URL="${BACKEND_URL:-$(gcloud run services describe "$BACKEND_SERVICE" \
      --region="$REGION" --format="value(status.url)" 2>/dev/null || echo "")}"
    BACKEND_REGIONAL_URL="${BACKEND_REGIONAL_URL:-$(regional_run_url "$BACKEND_SERVICE")}"
  else
    BACKEND_URL="${BACKEND_URL:-$(regional_run_url "$BACKEND_SERVICE")}"
    BACKEND_REGIONAL_URL="$BACKEND_URL"
  fi
  CANONICAL_BACKEND_URL="${BACKEND_REGIONAL_URL:-$BACKEND_URL}"
  [[ -z "$CANONICAL_BACKEND_URL" ]] && die "Could not resolve backend URL. Deploy backend first."

  # Use the custom API domain for VITE_API_URL so the built JS always points
  # to https://${API_DOMAIN} (stable; won't change between Cloud Run revisions).
  VITE_API_URL_FOR_BUILD="https://${API_DOMAIN}"

  # ── Build ──
  info "Building frontend image (API → ${VITE_API_URL_FOR_BUILD}) …"
  timer_start
  run gcloud builds submit "$REPO_ROOT" \
    --config="$SCRIPT_DIR/cloudbuild/frontend.yaml" \
    --substitutions="_VITE_API_URL=${VITE_API_URL_FOR_BUILD},_IMAGE=${FRONTEND_IMAGE}" \
    --timeout=600 \
    --quiet
  success "Frontend image built"; timer_show

  # ── Deploy ──
  info "Deploying frontend to Cloud Run …"
  timer_start
  run gcloud run deploy "$FRONTEND_SERVICE" \
    --image="$FRONTEND_IMAGE" \
    --region="$REGION" \
    --memory="${FRONTEND_MEMORY}" \
    --cpu="${FRONTEND_CPU}" \
    --min-instances="${FRONTEND_MIN_INSTANCES}" \
    --max-instances="${FRONTEND_MAX_INSTANCES}" \
    --concurrency="${FRONTEND_CONCURRENCY}" \
    --set-env-vars="BACKEND_URL=${CANONICAL_BACKEND_URL},ORIGIN=https://${FRONTEND_DOMAIN}" \
    --quiet
  success "Frontend deployed"; timer_show

  # ── Resolve URLs and set CORS ──
  if ! $DRY_RUN; then
    FRONTEND_URL=$(gcloud run services describe "$FRONTEND_SERVICE" \
      --region="$REGION" --format="value(status.url)" 2>/dev/null || echo "")

    if [[ -n "$FRONTEND_URL" ]]; then
      # Update backend ALLOWED_ORIGINS — includes custom domain + run.app URLs
      update_cors
    fi
  fi

  # ── Health check ──
  if ! $DRY_RUN && [[ -n "${FRONTEND_URL:-}" ]]; then
    info "Checking frontend health …"
    HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 15 "$FRONTEND_URL" 2>/dev/null || echo "000")
    if [[ "$HTTP_CODE" =~ ^(200|301|302)$ ]]; then
      success "Frontend healthy (HTTP $HTTP_CODE) — $FRONTEND_URL"
    else
      warn "Frontend returned HTTP $HTTP_CODE — may still be starting (cold start)"
    fi
  fi
fi

# ═══════════════════════════════════════════════════════════════════════════
# Summary
# ═══════════════════════════════════════════════════════════════════════════
TOTAL_SECS=$(( $(date +%s) - TOTAL_START ))
echo ""
echo -e "${GREEN}${BOLD}Deploy complete${RESET} in ${TOTAL_SECS}s"
$DEPLOY_DI && [[ -n "${DI_CANONICAL_URL:-}" ]] && echo -e "  Doc Intel: ${DI_CANONICAL_URL} (internal)"
$DEPLOY_BACKEND  && echo -e "  Backend:  ${BACKEND_URL:-deployed}  →  https://${API_DOMAIN}"
$DEPLOY_FRONTEND && echo -e "  Frontend: ${FRONTEND_URL:-deployed}  →  https://${FRONTEND_DOMAIN}"
echo ""
echo -e "${DIM}Next step: run ./infra/gcp/domain.sh to map ${FRONTEND_DOMAIN} and ${API_DOMAIN} to Cloud Run${RESET}"
echo ""
