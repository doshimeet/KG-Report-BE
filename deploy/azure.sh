#!/usr/bin/env bash
# Puts the API and the worker on Azure Container Apps, as two apps from one image.
#
# Not run yet. The flags were checked against the help of Azure CLI 2.91, and the script against a stand-in for az.
#
# Needs: az login, a resource group, a container registry, and the services .env.azure points at.
#
#   cp .env.azure.example .env.azure        then fill it in
#   RESOURCE_GROUP=... REGISTRY=... ./deploy/azure.sh
#
# Run it again to put a new commit in place. It keeps what exists and changes the image and the settings.
set -euo pipefail

: "${RESOURCE_GROUP:?Set RESOURCE_GROUP}"
: "${REGISTRY:?Set REGISTRY to the name of the container registry}"
LOCATION="${LOCATION:-eastus}"
ENVIRONMENT="${ENVIRONMENT:-atlas}"
INGRESS="${INGRESS:-internal}"
SETTINGS="${SETTINGS:-.env.azure}"
TAG="${TAG:-$(git rev-parse --short HEAD)}"
IMAGE="$REGISTRY.azurecr.io/atlas-backend:$TAG"

# Each setting becomes an environment variable of both apps. The four that hold a password or a key are kept as secrets.
secrets=()
variables=(APP_ENV=azure)
auth=""
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in '' | '#'*) continue ;; esac
  name="${line%%=*}"
  value="${line#*=}"
  [ "$name" = AUTH_MODE ] && auth="$value"
  case "$name" in
    DATABASE_URL | QUEUE_CONNECTION | FILES_CONNECTION | MODEL_KEY)
      if [ -n "$value" ]; then
        secret="$(printf %s "$name" | tr 'A-Z_' 'a-z-')"
        secrets+=("$secret=$value")
        variables+=("$name=secretref:$secret")
        continue
      fi
      ;;
  esac
  variables+=("$name=$value")
done < "$SETTINGS"

if [ "${#secrets[@]}" -lt 3 ]; then
  echo "$SETTINGS must give DATABASE_URL, QUEUE_CONNECTION and FILES_CONNECTION." >&2
  exit 1
fi
if [ "$auth" = dev ] && [ "$INGRESS" = external ]; then
  echo "AUTH_MODE=dev answers anyone as one user with every role. Keep INGRESS=internal, or set AUTH_MODE=entra." >&2
  exit 1
fi

az acr build --registry "$REGISTRY" --image "atlas-backend:$TAG" .

if ! az containerapp env show --name "$ENVIRONMENT" --resource-group "$RESOURCE_GROUP" > /dev/null 2>&1; then
  az containerapp env create --name "$ENVIRONMENT" --resource-group "$RESOURCE_GROUP" --location "$LOCATION"
fi

# Each worker takes one job at a time, so this is how many jobs run at once. All of them share one call a second to Data360.
WORKERS_ON_AZURE="${WORKERS_ON_AZURE:-3}"

# deploy NAME ROLE, then the flags only a new app takes.
deploy() {
  local name="$1" role="$2"
  shift 2
  # Without a scale rule an app stays at its least number of replicas, so both numbers are set, also on an app that exists.
  local scale=()
  if [ "$role" = worker ]; then
    scale=(--min-replicas "$WORKERS_ON_AZURE" --max-replicas "$WORKERS_ON_AZURE")
  fi
  if az containerapp show --name "$name" --resource-group "$RESOURCE_GROUP" > /dev/null 2>&1; then
    az containerapp secret set --name "$name" --resource-group "$RESOURCE_GROUP" --secrets "${secrets[@]}" > /dev/null
    az containerapp update --name "$name" --resource-group "$RESOURCE_GROUP" --image "$IMAGE" \
      --set-env-vars "${variables[@]}" "ROLE=$role" \
      ${scale[@]+"${scale[@]}"}
  else
    az containerapp create --name "$name" --resource-group "$RESOURCE_GROUP" --environment "$ENVIRONMENT" \
      --image "$IMAGE" --registry-server "$REGISTRY.azurecr.io" --registry-identity system --system-assigned \
      --secrets "${secrets[@]}" --env-vars "${variables[@]}" "ROLE=$role" "$@" ${scale[@]+"${scale[@]}"}
  fi
}

deploy atlas-api api --ingress "$INGRESS" --target-port 8000 --min-replicas 1 --max-replicas 3
deploy atlas-worker worker

echo "The API is at:"
az containerapp show --name atlas-api --resource-group "$RESOURCE_GROUP" \
  --query properties.configuration.ingress.fqdn --output tsv
