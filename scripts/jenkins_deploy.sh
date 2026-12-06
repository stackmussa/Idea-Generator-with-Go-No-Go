#!/bin/sh
set -eu

ACTION="${1:-}"
TARGET_SERVICE="${TARGET_SERVICE:-web-ui}"
IMAGE_TAG="${IMAGE_TAG:-dev}"
OLLAMA_HOST_IP="${OLLAMA_HOST_IP:-192.168.65.254}"
MINIKUBE_CONTAINER="${MINIKUBE_CONTAINER:-idea-validator}"
K8S_NAMESPACE="${K8S_NAMESPACE:-idea-validator}"

case "$TARGET_SERVICE" in
  web-ui)            DOCKERFILE="services/web_ui/Dockerfile";       IMAGE_SUFFIX="web-ui" ;;
  gateway)           DOCKERFILE="services/gateway/Dockerfile";      IMAGE_SUFFIX="gateway" ;;
  profile)           DOCKERFILE="services/profile/Dockerfile";      IMAGE_SUFFIX="profile" ;;
  knowledge-live)    DOCKERFILE="services/knowledge_base/Dockerfile"; IMAGE_SUFFIX="knowledge-live" ;;
  niche-analyst)     DOCKERFILE="services/niche_analyst/Dockerfile"; IMAGE_SUFFIX="niches" ;;
  orchestrator)      DOCKERFILE="services/orchestrator/Dockerfile"; IMAGE_SUFFIX="orchestrator" ;;
  ideation)          DOCKERFILE="services/ideation/Dockerfile";     IMAGE_SUFFIX="ideation" ;;
  validation-agents) DOCKERFILE="services/validation/Dockerfile";   IMAGE_SUFFIX="validation" ;;
  verdict-engine)    DOCKERFILE="services/verdict_engine/Dockerfile"; IMAGE_SUFFIX="verdict" ;;
  scorer)            DOCKERFILE="services/scorer/Dockerfile";       IMAGE_SUFFIX="scorer" ;;
  critic)            DOCKERFILE="services/critic/Dockerfile";       IMAGE_SUFFIX="critic" ;;
  tool-live)         DOCKERFILE="services/tool_layer/Dockerfile";   IMAGE_SUFFIX="tools-live" ;;
  *)
    echo "Unsupported TARGET_SERVICE: $TARGET_SERVICE" >&2
    exit 1
    ;;
esac

IMAGE_REF="idea-validator-${IMAGE_SUFFIX}:${IMAGE_TAG}"

case "$ACTION" in
  build)
    echo "[build] Building ${IMAGE_REF} from ${DOCKERFILE} (BuildKit)"
    export DOCKER_BUILDKIT=1
    if docker image inspect "$IMAGE_REF" >/dev/null 2>&1; then
      echo "[build] Reusing existing SHA-tagged image ${IMAGE_REF}"
    else
      docker build -f "$DOCKERFILE" -t "$IMAGE_REF" .
    fi
    ;;
  scan)
    echo "[scan] Scanning ${IMAGE_REF} for CRITICAL vulnerabilities and repo secrets"
    mkdir -p output/security/ci
    docker image save -o output/security/ci/delivery.tar "$IMAGE_REF"
    trivy image --db-repository ghcr.io/aquasecurity/trivy-db:2 --cache-dir "${TRIVY_CACHE_DIR:-/var/jenkins_home/.cache/trivy}" --input output/security/ci/delivery.tar --scanners vuln --exit-code 1 --severity CRITICAL --no-progress
    rm -f output/security/ci/delivery.tar
    trivy fs --scanners secret --exit-code 1 --skip-dirs .git --skip-dirs .venv-ci --skip-dirs output --skip-dirs services/web_ui/node_modules .
    ;;
  deploy)
    echo "[deploy] Checking cluster secret app-secrets in ${K8S_NAMESPACE}"
    kubectl -n "$K8S_NAMESPACE" get secret app-secrets >/dev/null
    PRE_IMAGE=$(kubectl -n "$K8S_NAMESPACE" get deploy "$TARGET_SERVICE" -o jsonpath='{.spec.template.spec.containers[0].image}' 2>/dev/null || true)
    echo "[deploy] Loading ${IMAGE_REF} into Minikube (${MINIKUBE_CONTAINER})"
    docker save "$IMAGE_REF" | docker exec -i "$MINIKUBE_CONTAINER" ctr -n k8s.io images import -
    echo "[deploy] Rendering Step 7B manifests with OLLAMA_HOST_IP=${OLLAMA_HOST_IP}"
    OLLAMA_HOST_IP="$OLLAMA_HOST_IP" python3 k8s/step7b/render.py
    if [ -n "$PRE_IMAGE" ]; then
      TARGET_SERVICE="$TARGET_SERVICE" PRE_IMAGE="$PRE_IMAGE" python3 -c "
import os, yaml
from pathlib import Path
p = Path('k8s/step7b/manifests.yaml')
docs = list(yaml.safe_load_all(p.read_text()))
for d in docs:
    if d and d.get('kind') == 'Deployment' and d['metadata']['name'] == os.environ['TARGET_SERVICE']:
        d['spec']['template']['spec']['containers'][0]['image'] = os.environ['PRE_IMAGE']
p.write_text(yaml.safe_dump_all(docs, sort_keys=False))
"
    fi
    kubectl apply -f k8s/namespace.yaml
    kubectl apply -f k8s/network-policies/default-deny.yaml
    kubectl apply -f k8s/step7b/manifests.yaml
    python3 k8s/step7b/render.py
    echo "[deploy] Updating deploy/${TARGET_SERVICE} to ${IMAGE_REF}"
    kubectl -n "$K8S_NAMESPACE" set image "deploy/${TARGET_SERVICE}" "${TARGET_SERVICE}=${IMAGE_REF}"
    kubectl -n "$K8S_NAMESPACE" rollout status "deploy/${TARGET_SERVICE}" --timeout=180s
    kubectl -n "$K8S_NAMESPACE" rollout history "deploy/${TARGET_SERVICE}"
    ;;
  rollback)
    echo "[rollback] Rolling back deploy/${TARGET_SERVICE} in ${K8S_NAMESPACE}"
    kubectl -n "$K8S_NAMESPACE" rollout undo "deploy/${TARGET_SERVICE}"
    kubectl -n "$K8S_NAMESPACE" rollout status "deploy/${TARGET_SERVICE}" --timeout=180s
    kubectl -n "$K8S_NAMESPACE" get deploy "$TARGET_SERVICE" -o wide
    kubectl -n "$K8S_NAMESPACE" rollout history "deploy/${TARGET_SERVICE}"
    ;;
  *)
    echo "Usage: $0 {build|scan|deploy|rollback}" >&2
    exit 1
    ;;
esac
