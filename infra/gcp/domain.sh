#!/usr/bin/env bash
# =============================================================================
# Textbook Tools — Custom Domain Mapping
# =============================================================================
# Maps FRONTEND_DOMAIN and API_DOMAIN (from envs/production.env) to Cloud Run.
#
# Run this ONCE after the first deploy (or any time the domain mapping is lost).
# It is safe to re-run — existing mappings are left in place.
#
# Prerequisites:
#   1. ./infra/gcp/deploy.sh has been run and services are live.
#   2. Your domains are registered and DNS can be updated from script output.
#   3. gcloud CLI is authenticated and pointing at the right project.
#
# Usage (run from anywhere, or `make domain`):
#   ./infra/gcp/domain.sh              # map both domains
#   ./infra/gcp/domain.sh --dry-run   # show what would happen
#
# After running:
#   • Go to your DNS registrar and add the CNAME / A records printed by this script.
#   • Cloud Run will provision a free TLS certificate once DNS propagates (usually < 30 min).
# =============================================================================
set -euo pipefail

# ── gcloud path ──────────────────────────────────────────────────────────────
for p in /opt/homebrew/share/google-cloud-sdk/bin /usr/local/share/google-cloud-sdk/bin; do
  [[ -d "$p" ]] && export PATH="$p:$PATH" && break
done
command -v gcloud >/dev/null 2>&1 || { echo "ERROR: gcloud not found." >&2; exit 1; }

# ── Config ───────────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"   # repository root (this script lives in infra/gcp)
[[ -f "$REPO_ROOT/.env" ]] && set -a && source "$REPO_ROOT/.env" && set +a

PROJECT_ID="${GCP_PROJECT_ID:-}"
REGION="${GCP_REGION:-asia-south1}"
FRONTEND_SERVICE="${FRONTEND_SERVICE_NAME:-textbook-frontend}"
BACKEND_SERVICE="${BACKEND_SERVICE_NAME:-textbook-backend}"
FRONTEND_DOMAIN="${FRONTEND_DOMAIN:-}"
API_DOMAIN="${API_DOMAIN:-}"
DRY_RUN=false

[[ "${1:-}" == "--dry-run" ]] && DRY_RUN=true

# ── Helpers ──────────────────────────────────────────────────────────────────
BLUE='\033[1;34m'  GREEN='\033[1;32m'  YELLOW='\033[1;33m'  RESET='\033[0m'  DIM='\033[2m'
info()    { echo -e "${BLUE}▸${RESET} $*"; }
success() { echo -e "${GREEN}✓${RESET} $*"; }
warn()    { echo -e "${YELLOW}⚠${RESET} $*"; }

run() {
  if $DRY_RUN; then
    echo -e "  ${DIM}[dry-run] $*${RESET}"
  else
    "$@"
  fi
}

map_domain() {
  local domain="$1"
  local service="$2"

  info "Mapping ${domain} → ${service} …"

  # Check if mapping already exists
  if gcloud beta run domain-mappings describe \
      --domain="$domain" \
      --region="$REGION" \
      --quiet &>/dev/null; then
    warn "Domain mapping for '${domain}' already exists — skipping (delete it first to re-create)"
    return 0
  fi

  run gcloud beta run domain-mappings create \
    --service="$service" \
    --domain="$domain" \
    --region="$REGION" \
    --quiet

  success "Mapping created: ${domain} → ${service}"
}

print_dns_instructions() {
  echo ""
  echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}"
  echo -e "${GREEN} DNS Records Required${RESET}"
  echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}"
  echo ""
  echo "Add these DNS records at your registrar for ${FRONTEND_DOMAIN}:"
  echo ""
  echo "  For ${FRONTEND_DOMAIN} (root domain — use ALIAS/ANAME or A records):"
  gcloud beta run domain-mappings describe \
    --domain="$FRONTEND_DOMAIN" \
    --region="$REGION" \
    --format="table(resourceRecords[].name,resourceRecords[].type,resourceRecords[].rrdata)" \
    2>/dev/null || echo "  (run without --dry-run to see records)"
  echo ""
  echo "  For ${API_DOMAIN} (subdomain — use CNAME):"
  gcloud beta run domain-mappings describe \
    --domain="$API_DOMAIN" \
    --region="$REGION" \
    --format="table(resourceRecords[].name,resourceRecords[].type,resourceRecords[].rrdata)" \
    2>/dev/null || echo "  (run without --dry-run to see records)"
  echo ""
  echo "  Note: www.${FRONTEND_DOMAIN} → add a CNAME record pointing to ghs.googlehosted.com."
  echo "        If your registrar supports ALIAS/ANAME, also point the bare domain there."
  echo ""
  echo "  TLS certificates are provisioned automatically by Cloud Run once DNS propagates."
  echo "  This typically takes 5–30 minutes after DNS records are set."
  echo ""
}

# ── Main ─────────────────────────────────────────────────────────────────────
gcloud config set project "$PROJECT_ID" --quiet

echo ""
echo "Configuring custom domains"
echo "  Project:         ${PROJECT_ID}"
echo "  Region:          ${REGION}"
echo "  Frontend:        ${FRONTEND_DOMAIN}  →  ${FRONTEND_SERVICE}"
echo "  API:             ${API_DOMAIN}  →  ${BACKEND_SERVICE}"
$DRY_RUN && echo "  (DRY RUN — no changes)"
echo ""

map_domain "$FRONTEND_DOMAIN" "$FRONTEND_SERVICE"
map_domain "www.${FRONTEND_DOMAIN}" "$FRONTEND_SERVICE"
map_domain "$API_DOMAIN" "$BACKEND_SERVICE"

if ! $DRY_RUN; then
  print_dns_instructions
fi

echo ""
success "Domain configuration complete."
echo ""
echo "After setting DNS records, verify with:"
echo "  curl -I https://${FRONTEND_DOMAIN}"
echo "  curl -I https://${API_DOMAIN}/docs"
echo ""
