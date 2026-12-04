#!/bin/sh
set -eu
mkdir -p output/security/ci
docker compose build postgres
docker compose pull redis qdrant
for image in $(docker compose config --images); do
  docker image save -o output/security/ci/image.tar "$image"
  docker run --rm -v "$PWD/output/security/ci:/scan:ro" -v scd-trivy-cache:/root/.cache aquasec/trivy:0.76.2 image --db-repository ghcr.io/aquasecurity/trivy-db:2 --input /scan/image.tar --scanners vuln --exit-code 1 --severity CRITICAL --no-progress
done
