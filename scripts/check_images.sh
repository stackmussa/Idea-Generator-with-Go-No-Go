#!/bin/sh
set -eu
mkdir -p output/security/ci
docker compose build postgres
for image in $(docker compose config --images); do
  if ! docker image inspect "$image" >/dev/null 2>&1; then
    docker compose pull redis qdrant
    break
  fi
done
for image in $(docker compose config --images); do
  docker image save -o output/security/ci/image.tar "$image"
  if command -v trivy >/dev/null 2>&1; then
    trivy image --db-repository ghcr.io/aquasecurity/trivy-db:2 --cache-dir "${TRIVY_CACHE_DIR:-/var/jenkins_home/.cache/trivy}" --input output/security/ci/image.tar --scanners vuln --exit-code 1 --severity CRITICAL --no-progress
  else
    docker run --rm -v "$PWD/output/security/ci:/scan:ro" -v scd-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --db-repository ghcr.io/aquasecurity/trivy-db:2 --input /scan/image.tar --scanners vuln --exit-code 1 --severity CRITICAL --no-progress
  fi
  rm -f output/security/ci/image.tar
done
