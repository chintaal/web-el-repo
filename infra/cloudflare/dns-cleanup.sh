#!/bin/bash
# Cloudflare DNS cleanup and update script for Cloud Run custom domains.
# Usage:
#   CLOUDFLARE_API_TOKEN=xxx CLOUDFLARE_ZONE_ID=xxx \
#   DOMAIN=your-domain.example.com \
#   bash infra/cloudflare/dns-cleanup.sh

set -euo pipefail

API_TOKEN="${CLOUDFLARE_API_TOKEN:?Set CLOUDFLARE_API_TOKEN}"
ZONE_ID="${CLOUDFLARE_ZONE_ID:?Set CLOUDFLARE_ZONE_ID}"
DOMAIN="${DOMAIN:?Set DOMAIN (e.g. your-domain.example.com)}"
WWW_DOMAIN="www.${DOMAIN}"
API_DOMAIN="${API_DOMAIN:-api.${DOMAIN}}"

echo "=== Fetching existing DNS records for ${DOMAIN} ==="
RECORDS=$(curl -s -X GET "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "Content-Type: application/json")

echo "=== Deleting old conflicting records ==="
echo "$RECORDS" | jq -r ".result[] | select(.name == \"${DOMAIN}\" or .name == \"${WWW_DOMAIN}\" or .name == \"${API_DOMAIN}\") | .id" | while read RECORD_ID; do
  echo "Deleting record ID: $RECORD_ID"
  curl -s -X DELETE "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records/$RECORD_ID" \
    -H "Authorization: Bearer $API_TOKEN" \
    -H "Content-Type: application/json" | jq '.'
done

echo ""
echo "=== Creating new DNS records ==="

# Add 4 A records for apex
for IP in 216.239.32.21 216.239.34.21 216.239.36.21 216.239.38.21; do
  echo "Adding A record: @ → $IP"
  curl -s -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
    -H "Authorization: Bearer $API_TOKEN" \
    -H "Content-Type: application/json" \
    -d "{\"type\":\"A\",\"name\":\"${DOMAIN}\",\"content\":\"${IP}\",\"ttl\":3600,\"proxied\":false}" | jq '.'
done

# Add CNAME for www
echo "Adding CNAME: www → ghs.googlehosted.com"
curl -s -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"type\":\"CNAME\",\"name\":\"${WWW_DOMAIN}\",\"content\":\"ghs.googlehosted.com\",\"ttl\":3600,\"proxied\":false}" | jq '.'

# Add CNAME for api
echo "Adding CNAME: api → ghs.googlehosted.com"
curl -s -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"type\":\"CNAME\",\"name\":\"${API_DOMAIN}\",\"content\":\"ghs.googlehosted.com\",\"ttl\":3600,\"proxied\":false}" | jq '.'

echo ""
echo "=== Done! DNS records updated ==="
echo "Wait 5-60 minutes for propagation, then test:"
echo "  curl -I https://${DOMAIN}"
echo "  curl -I https://${API_DOMAIN}/docs"
