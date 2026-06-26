#!/usr/bin/env bash
# LEGACY one-off redeploy helper for a single region.
# Prefer `./infra/gcp/deploy.sh` for routine deploys.
#
# Usage: edit the variables below (or load from .env), then:
#   bash infra/gcp/redeploy-us-central1.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../" && pwd)"
if [[ -f "${ROOT}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT}/.env"
  set +a
fi

PROJECT="${GCP_PROJECT_ID:-YOUR_GCP_PROJECT_ID}"
REGION="${GCP_REGION:-us-central1}"
AR="${REGION}-docker.pkg.dev/${PROJECT}/textbook-tools"
BACKEND_SERVICE="${BACKEND_SERVICE_NAME:-textbook-backend}"
FRONTEND_SERVICE="${FRONTEND_SERVICE_NAME:-textbook-frontend}"
FRONTEND_DOMAIN="${FRONTEND_DOMAIN:-your-domain.example.com}"
API_DOMAIN="${API_DOMAIN:-api.your-domain.example.com}"
SA="textbook-cloudrun-sa@${PROJECT}.iam.gserviceaccount.com"
DB_SECRET="${DATABASE_URL_SECRET_NAME:-textbook-database-url}"
GCS_BUCKET="${GCS_BUCKET_NAME:-${PROJECT}-textbook-uploads}"
CLOUDSQL_INSTANCE="${CLOUDSQL_INSTANCE:-${PROJECT}:${REGION}:textbook-db}"
DI_URL="${DOCUMENT_INTELLIGENCE_URL:-}"

if [[ "$PROJECT" == "YOUR_GCP_PROJECT_ID" ]]; then
  echo "ERROR: Set GCP_PROJECT_ID in .env or edit this script before running."
  exit 1
fi

echo "=== Deploying backend to ${REGION} ==="
gcloud run deploy "${BACKEND_SERVICE}" \
  --image="${AR}/${BACKEND_SERVICE}" \
  --region="${REGION}" \
  --service-account="${SA}" \
  --port=8039 \
  --memory=1Gi \
  --cpu=2 \
  --min-instances=1 \
  --max-instances=5 \
  --concurrency=20 \
  --timeout=300 \
  --allow-unauthenticated \
  --add-cloudsql-instances="${CLOUDSQL_INSTANCE}" \
  --set-secrets="DATABASE_URL=${DB_SECRET}:latest" \
  --update-env-vars="^|^GCS_BUCKET_NAME=${GCS_BUCKET}|GCP_PROJECT_ID=${PROJECT}|UPLOAD_DIR=/tmp/uploads|BACKEND_DEBUG=false|ENVIRONMENT=production|DOCUMENT_INTELLIGENCE_URL=${DI_URL}|ALLOWED_ORIGINS=https://${FRONTEND_DOMAIN} https://www.${FRONTEND_DOMAIN}" \
  --quiet

BACKEND_URL=$(gcloud run services describe "${BACKEND_SERVICE}" --region="${REGION}" --format="value(status.url)")
echo "Backend URL: ${BACKEND_URL}"

echo "=== Deploying frontend to ${REGION} ==="
gcloud run deploy "${FRONTEND_SERVICE}" \
  --image="${AR}/${FRONTEND_SERVICE}" \
  --region="${REGION}" \
  --port=3000 \
  --memory=512Mi \
  --cpu=1 \
  --min-instances=1 \
  --max-instances=5 \
  --concurrency=80 \
  --timeout=300 \
  --allow-unauthenticated \
  --set-env-vars="ORIGIN=https://${FRONTEND_DOMAIN},BACKEND_URL=${BACKEND_URL}" \
  --quiet

FRONTEND_URL=$(gcloud run services describe "${FRONTEND_SERVICE}" --region="${REGION}" --format="value(status.url)")
echo "Frontend URL: ${FRONTEND_URL}"

echo "=== Updating backend ALLOWED_ORIGINS with new frontend URL ==="
gcloud run services update "${BACKEND_SERVICE}" \
  --region="${REGION}" \
  --update-env-vars="^|^ALLOWED_ORIGINS=https://${FRONTEND_DOMAIN} https://www.${FRONTEND_DOMAIN} ${FRONTEND_URL}" \
  --quiet

echo "=== Creating domain mappings ==="
gcloud beta run domain-mappings create \
  --service="${FRONTEND_SERVICE}" \
  --domain="${FRONTEND_DOMAIN}" \
  --region="${REGION}" \
  --quiet 2>&1 || echo "WARN: ${FRONTEND_DOMAIN} mapping may already exist"

gcloud beta run domain-mappings create \
  --service="${FRONTEND_SERVICE}" \
  --domain="www.${FRONTEND_DOMAIN}" \
  --region="${REGION}" \
  --quiet 2>&1 || echo "WARN: www mapping may already exist"

gcloud beta run domain-mappings create \
  --service="${BACKEND_SERVICE}" \
  --domain="${API_DOMAIN}" \
  --region="${REGION}" \
  --quiet 2>&1 || echo "WARN: ${API_DOMAIN} mapping may already exist"

echo ""
echo "=== DNS records needed for Cloudflare ==="
echo "Update these CNAMEs (proxy OFF / DNS-only for domain mappings):"
gcloud beta run domain-mappings describe --domain="${FRONTEND_DOMAIN}" --region="${REGION}" \
  --format="table(resourceRecords[].name,resourceRecords[].type,resourceRecords[].rrdata)" 2>/dev/null || true
echo ""
gcloud beta run domain-mappings describe --domain="${API_DOMAIN}" --region="${REGION}" \
  --format="table(resourceRecords[].name,resourceRecords[].type,resourceRecords[].rrdata)" 2>/dev/null || true

echo ""
echo "=== All done ==="
echo "Backend (${REGION}): ${BACKEND_URL}"
echo "Frontend (${REGION}): ${FRONTEND_URL}"
