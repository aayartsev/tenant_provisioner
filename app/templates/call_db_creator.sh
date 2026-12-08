set -eu
H="X-API-Key: $$API_KEY"
echo "POST $dbc_url/api/v1/tenants subdomain=$tenant_name"
code=$$(curl -sS --retry 10 --retry-connrefused --retry-delay 2 -o /tmp/out -w '%{http_code}' \
  -X POST -H "$$H" -H 'Content-Type: application/json' \
  -d '$body_json' \
  "$dbc_url/api/v1/tenants")
echo "HTTP $$code"
cat /tmp/out || true
echo
[ "$$code" = "201" ] || [ "$$code" = "200" ]
