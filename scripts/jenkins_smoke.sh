#!/bin/sh
set -eu

K8S_NAMESPACE="${K8S_NAMESPACE:-idea-validator}"
SIMULATE_ROLLBACK_TEST="${SIMULATE_ROLLBACK_TEST:-false}"

echo "[smoke] Verifying pod readiness in ${K8S_NAMESPACE}"
kubectl -n "$K8S_NAMESPACE" get pods -o wide

for deploy in web-ui gateway profile knowledge-live niche-analyst orchestrator ideation validation-agents verdict-engine scorer critic tool-live; do
  kubectl -n "$K8S_NAMESPACE" rollout status "deploy/${deploy}" --timeout=60s
done

echo "[smoke] Checking web-ui -> gateway routing"
kubectl -n "$K8S_NAMESPACE" exec deploy/web-ui -- node -e "
Promise.all(['/health','/ready','/','/api/health','/api/ready'].map(async p => {
  const r = await fetch('http://127.0.0.1:8080' + p, { signal: AbortSignal.timeout(5000) });
  if (r.status !== 200) throw new Error(p + ' returned ' + r.status);
  return p + '=' + r.status;
})).then(res => console.log(res.join(' '))).catch(err => { console.error(err); process.exit(1); });
"

echo "[smoke] Checking Ollama base scorer and orchestrator readiness"
kubectl -n "$K8S_NAMESPACE" exec deploy/scorer -- python -c "
import json, urllib.request
d = json.loads(urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=5).read())
assert d['status'] == 'ready' and d['loaded'] is True and d['hosted_fallback_enabled'] is False, d
assert d['tag'] == 'qwen2.5:3b-instruct-q8_0' and d['fine_tuned'] is False, d
print('scorer ready:', d['tag'], d['contract'])
"
kubectl -n "$K8S_NAMESPACE" exec deploy/orchestrator -- python -c "
import json, urllib.request
d = json.loads(urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=5).read())
assert d['status'] == 'ready' and d['mode'] == 'step5', d
print('orchestrator ready:', d['mode'], d['model']['tag'])
"

echo "[smoke] Checking M11 verdict-engine readiness"
kubectl -n "$K8S_NAMESPACE" exec deploy/verdict-engine -- python -c "
import json, urllib.request
d = json.loads(urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=5).read())
assert d['status'] == 'ready' and d['version'] == 'm11@v1', d
print('verdict-engine ready:', d['version'])
"

echo "[smoke] Checking Calico NetworkPolicy boundary (web-ui -> scorer blocked)"
kubectl -n "$K8S_NAMESPACE" exec deploy/web-ui -- node -e "
fetch('http://scorer:8000/health', { signal: AbortSignal.timeout(3000) })
  .then(r => { console.error('Unexpected allow:', r.status); process.exit(1); })
  .catch(() => console.log('NetworkPolicy enforced: web-ui -> scorer blocked'));
"

if [ "$SIMULATE_ROLLBACK_TEST" = "true" ]; then
  echo "[smoke] SIMULATE_ROLLBACK_TEST=true: failing smoke check to trigger automated rollback" >&2
  exit 1
fi

echo "[smoke] All Kubernetes smoke checks passed"
