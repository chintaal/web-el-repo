#!/usr/bin/env bash
# =============================================================================
# Textbook Tools — Google Cloud Platform Setup Script
# =============================================================================
# Run this ONCE to provision all cloud resources.
# Prerequisites: gcloud CLI installed and authenticated (`gcloud auth login`)
#
# Usage (run from anywhere):
#   chmod +x infra/gcp/setup.sh
#   ./infra/gcp/setup.sh
#
# The script is IDEMPOTENT — re-running it is safe; existing resources are
# skipped rather than recreated.
# =============================================================================
set -euo pipefail

# ---------------------------------------------------------------------------
# CONFIGURATION — reads from .env or environment variables
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"   # repository root (this script lives in infra/gcp)
[[ -f "$REPO_ROOT/.env" ]] && set -a && source "$REPO_ROOT/.env" && set +a

PROJECT_ID="${GCP_PROJECT_ID:-}"
REGION="${GCP_REGION:-asia-south1}"
DB_INSTANCE_NAME="${DB_INSTANCE_NAME:-textbook-db}"
DB_NAME="${POSTGRES_DB:-textbook_tools_db}"
DB_USER="${POSTGRES_USER:-textbook_user}"
DB_PASSWORD="${POSTGRES_PASSWORD:-}"
GCS_BUCKET_NAME="${GCS_BUCKET_NAME:-${PROJECT_ID}-textbook-uploads}"
BACKEND_SERVICE_NAME="${BACKEND_SERVICE_NAME:-textbook-backend}"
FRONTEND_SERVICE_NAME="${FRONTEND_SERVICE_NAME:-textbook-frontend}"
BACKEND_IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/textbook-tools/${BACKEND_SERVICE_NAME}"
FRONTEND_IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/textbook-tools/${FRONTEND_SERVICE_NAME}"
SECRET_NAME_DB_URL="${SECRET_NAME_DB_URL:-textbook-database-url}"
SECRET_NAME_DB_PASS="${SECRET_NAME_DB_PASS:-textbook-db-password}"
BACKEND_PORT="${BACKEND_PORT:-8039}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
FRONTEND_DOMAIN="${FRONTEND_DOMAIN:-}"
API_DOMAIN="${API_DOMAIN:-}"
PROJECT_NUMBER=""

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
info()    { echo -e "\033[1;34m[INFO]\033[0m  $*"; }
success() { echo -e "\033[1;32m[OK]\033[0m    $*"; }
warn()    { echo -e "\033[1;33m[WARN]\033[0m  $*"; }
die()     { echo -e "\033[1;31m[ERROR]\033[0m $*" >&2; exit 1; }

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

# ---------------------------------------------------------------------------
# Step 0: Validate inputs
# ---------------------------------------------------------------------------
if [[ -z "$PROJECT_ID" ]]; then
  read -rp "Enter your GCP Project ID: " PROJECT_ID
fi
if [[ -z "$DB_PASSWORD" ]]; then
  read -rsp "Enter a password for the Cloud SQL database user '$DB_USER': " DB_PASSWORD
  echo
fi
[[ -z "$PROJECT_ID" ]]  && die "PROJECT_ID is required"
[[ -z "$DB_PASSWORD" ]] && die "DB_PASSWORD is required"

info "Using project: $PROJECT_ID  |  region: $REGION"

# ---------------------------------------------------------------------------
# Step 1: Set project and enable APIs
# ---------------------------------------------------------------------------
info "Setting active project..."
gcloud config set project "$PROJECT_ID"
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format="value(projectNumber)")"

info "Enabling required GCP APIs (this may take a minute)..."
gcloud services enable \
  run.googleapis.com \
  sqladmin.googleapis.com \
  storage.googleapis.com \
  secretmanager.googleapis.com \
  containerregistry.googleapis.com \
  cloudbuild.googleapis.com \
  --quiet

success "APIs enabled"

# ---------------------------------------------------------------------------
# Step 2: Cloud SQL — PostgreSQL (db-f1-micro is the cheapest tier)
# ---------------------------------------------------------------------------
info "Checking Cloud SQL instance '$DB_INSTANCE_NAME'..."
if gcloud sql instances describe "$DB_INSTANCE_NAME" --quiet &>/dev/null; then
  warn "Cloud SQL instance '$DB_INSTANCE_NAME' already exists — skipping create"
else
  info "Creating Cloud SQL instance (db-f1-micro) — this takes ~5 minutes..."
  gcloud sql instances create "$DB_INSTANCE_NAME" \
    --database-version=POSTGRES_18 \
    --tier=db-f1-micro \
    --region="$REGION" \
    --storage-type=HDD \
    --storage-size=10GB \
    --no-backup \
    --quiet
  success "Cloud SQL instance created"
fi

info "Ensuring database '$DB_NAME' exists..."
gcloud sql databases create "$DB_NAME" \
  --instance="$DB_INSTANCE_NAME" \
  --quiet 2>/dev/null || warn "Database '$DB_NAME' already exists — skipping"

info "Setting password for user '$DB_USER'..."
# Try creating user first; if exists, just set the password
gcloud sql users create "$DB_USER" \
  --instance="$DB_INSTANCE_NAME" \
  --password="$DB_PASSWORD" \
  --quiet 2>/dev/null \
|| gcloud sql users set-password "$DB_USER" \
  --instance="$DB_INSTANCE_NAME" \
  --password="$DB_PASSWORD" \
  --quiet

SUCCESS_INSTANCE_CONNECTION=$(gcloud sql instances describe "$DB_INSTANCE_NAME" \
  --format="value(connectionName)")
info "Cloud SQL connection name: $SUCCESS_INSTANCE_CONNECTION"
success "Cloud SQL ready"

# ---------------------------------------------------------------------------
# Step 3: Cloud Storage bucket
# ---------------------------------------------------------------------------
info "Checking GCS bucket 'gs://$GCS_BUCKET_NAME'..."
if gsutil ls "gs://$GCS_BUCKET_NAME" &>/dev/null; then
  warn "Bucket 'gs://$GCS_BUCKET_NAME' already exists — skipping"
else
  gsutil mb -p "$PROJECT_ID" -l "$REGION" "gs://$GCS_BUCKET_NAME"
  # Block all public access
  gsutil perm ch -d allUsers "gs://$GCS_BUCKET_NAME" 2>/dev/null || true
  gsutil uniformbucketlevelaccess set on "gs://$GCS_BUCKET_NAME"
  success "GCS bucket created: gs://$GCS_BUCKET_NAME"
fi

# ---------------------------------------------------------------------------
# Step 4: Service account for Cloud Run
# ---------------------------------------------------------------------------
SA_NAME="textbook-cloudrun-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

info "Checking service account '$SA_NAME'..."
if gcloud iam service-accounts describe "$SA_EMAIL" --quiet &>/dev/null; then
  warn "Service account already exists — skipping"
else
  gcloud iam service-accounts create "$SA_NAME" \
    --display-name="Textbook Tools Cloud Run SA" \
    --quiet
  success "Service account created: $SA_EMAIL"
fi

info "Granting IAM roles to service account..."
for ROLE in \
  "roles/cloudsql.client" \
  "roles/storage.objectAdmin" \
  "roles/secretmanager.secretAccessor"
do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:$SA_EMAIL" \
    --role="$ROLE" \
    --quiet &>/dev/null
done
success "IAM roles granted"

# ---------------------------------------------------------------------------
# Step 5: Store DATABASE_URL in Secret Manager
# ---------------------------------------------------------------------------
DB_URL="postgresql://${DB_USER}:${DB_PASSWORD}@/${DB_NAME}?host=/cloudsql/${SUCCESS_INSTANCE_CONNECTION}"

info "Storing DATABASE_URL in Secret Manager..."
if gcloud secrets describe "$SECRET_NAME_DB_URL" --quiet &>/dev/null; then
  echo -n "$DB_URL" | gcloud secrets versions add "$SECRET_NAME_DB_URL" --data-file=-
  warn "Secret '$SECRET_NAME_DB_URL' already existed — added new version"
else
  echo -n "$DB_URL" | gcloud secrets create "$SECRET_NAME_DB_URL" \
    --replication-policy=automatic \
    --data-file=-
  success "Secret '$SECRET_NAME_DB_URL' created"
fi

# ---------------------------------------------------------------------------
# Step 6: Build and push backend image via Cloud Build
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

info "Building and pushing backend image..."
gcloud builds submit "$REPO_ROOT" \
  --config="$SCRIPT_DIR/cloudbuild/backend.yaml" \
  --substitutions="_IMAGE=${BACKEND_IMAGE}" \
  --quiet

success "Backend image pushed"

# ---------------------------------------------------------------------------
# Step 7: Deploy backend to Cloud Run
# ---------------------------------------------------------------------------
info "Deploying backend to Cloud Run..."
gcloud run deploy "$BACKEND_SERVICE_NAME" \
  --image="$BACKEND_IMAGE" \
  --region="$REGION" \
  --platform=managed \
  --service-account="$SA_EMAIL" \
  --set-cloudsql-instances="$SUCCESS_INSTANCE_CONNECTION" \
  --set-env-vars="GCS_BUCKET_NAME=${GCS_BUCKET_NAME},GCP_PROJECT_ID=${PROJECT_ID},UPLOAD_DIR=/tmp/uploads,BACKEND_DEBUG=false,ENVIRONMENT=production" \
  --set-secrets="DATABASE_URL=${SECRET_NAME_DB_URL}:latest" \
  --memory=1Gi \
  --cpu=2 \
  --min-instances=1 \
  --max-instances=5 \
  --concurrency=20 \
  --timeout=300 \
  --port=${BACKEND_PORT} \
  --no-allow-unauthenticated \
  --quiet

# Set ALLOWED_ORIGINS separately — the value contains spaces which would break
# gcloud's comma-delimited --set-env-vars parsing; use ^|^ as the delimiter instead.
gcloud run services update "$BACKEND_SERVICE_NAME" \
  --region="$REGION" \
  --update-env-vars="^|^ALLOWED_ORIGINS=https://${FRONTEND_DOMAIN} https://www.${FRONTEND_DOMAIN}" \
  --quiet

# Make backend publicly accessible (remove if you want auth)
gcloud run services add-iam-policy-binding "$BACKEND_SERVICE_NAME" \
  --region="$REGION" \
  --member="allUsers" \
  --role="roles/run.invoker" \
  --quiet

BACKEND_URL=$(gcloud run services describe "$BACKEND_SERVICE_NAME" \
  --region="$REGION" \
  --format="value(status.url)")
BACKEND_REGIONAL_URL="$(regional_run_url "$BACKEND_SERVICE_NAME")"
CANONICAL_BACKEND_URL="${BACKEND_REGIONAL_URL:-$BACKEND_URL}"
success "Backend deployed: $BACKEND_URL"

# ---------------------------------------------------------------------------
# Step 8: Build and deploy frontend to Cloud Run
# ---------------------------------------------------------------------------
info "Building and pushing frontend image..."
gcloud builds submit "$REPO_ROOT" \
  --config="$SCRIPT_DIR/cloudbuild/frontend.yaml" \
  --substitutions="_VITE_API_URL=https://${API_DOMAIN},_IMAGE=${FRONTEND_IMAGE}" \
  --quiet

success "Frontend image pushed"

info "Deploying frontend to Cloud Run..."
gcloud run deploy "$FRONTEND_SERVICE_NAME" \
  --image="$FRONTEND_IMAGE" \
  --region="$REGION" \
  --platform=managed \
  --set-env-vars="ORIGIN=https://${FRONTEND_DOMAIN},BACKEND_URL=${CANONICAL_BACKEND_URL}" \
  --memory=512Mi \
  --cpu=1 \
  --min-instances=1 \
  --max-instances=5 \
  --concurrency=80 \
  --port=${FRONTEND_PORT} \
  --allow-unauthenticated \
  --quiet

FRONTEND_URL=$(gcloud run services describe "$FRONTEND_SERVICE_NAME" \
  --region="$REGION" \
  --format="value(status.url)")
FRONTEND_REGIONAL_URL="$(regional_run_url "$FRONTEND_SERVICE_NAME")"
# CORS includes the custom domain + run.app URLs for flexibility during DNS cutover
FRONTEND_ALLOWED_ORIGINS="https://${FRONTEND_DOMAIN} https://www.${FRONTEND_DOMAIN} ${FRONTEND_URL} ${FRONTEND_REGIONAL_URL}"

gcloud run services update "$BACKEND_SERVICE_NAME" \
  --region="$REGION" \
  --update-env-vars="ALLOWED_ORIGINS=${FRONTEND_ALLOWED_ORIGINS}" \
  --quiet

success "Frontend deployed: $FRONTEND_URL"

# ---------------------------------------------------------------------------
# Step 9: Run database migrations
# ---------------------------------------------------------------------------
info "Running Alembic migrations via Cloud Run job..."
gcloud run jobs create "${MIGRATE_JOB_NAME:-textbook-migrate}" \
  --image="$BACKEND_IMAGE" \
  --region="$REGION" \
  --service-account="$SA_EMAIL" \
  --set-cloudsql-instances="$SUCCESS_INSTANCE_CONNECTION" \
  --set-secrets="DATABASE_URL=${SECRET_NAME_DB_URL}:latest" \
  --command="alembic" \
  --args="upgrade,head" \
  --quiet 2>/dev/null \
|| gcloud run jobs update "${MIGRATE_JOB_NAME:-textbook-migrate}" \
  --image="$BACKEND_IMAGE" \
  --region="$REGION" \
  --service-account="$SA_EMAIL" \
  --add-cloudsql-instances="$SUCCESS_INSTANCE_CONNECTION" \
  --set-secrets="DATABASE_URL=${SECRET_NAME_DB_URL}:latest" \
  --command="alembic" \
  --args="upgrade,head" \
  --quiet

gcloud run jobs execute "${MIGRATE_JOB_NAME:-textbook-migrate}" --region="$REGION" --wait --quiet
success "Migrations complete"

# ---------------------------------------------------------------------------
# Done
# ---------------------------------------------------------------------------
echo ""
echo "============================================================"
echo "  Deployment Complete!"
echo "============================================================"
echo "  Frontend:  $FRONTEND_URL"
echo "  Backend:   $BACKEND_URL"
echo "  Database:  $SUCCESS_INSTANCE_CONNECTION"
echo "  Bucket:    gs://$GCS_BUCKET_NAME"
echo ""
echo "  Next steps:"
  echo "  1. Run ./infra/gcp/domain.sh to map ${FRONTEND_DOMAIN} + ${API_DOMAIN} to Cloud Run"
  echo "  2. Add DNS records at your registrar as instructed by infra/gcp/domain.sh"
  echo "  3. Run ./infra/gcp/deploy.sh for future code updates"
echo "============================================================"
