#!/bin/sh
set -eu

K8S_NAMESPACE="${K8S_NAMESPACE:-idea-validator}"
OLLAMA_HOST_IP="${OLLAMA_HOST_IP:-192.168.65.254}"

echo "[eval] Refreshing retrieval-eval Job in ${K8S_NAMESPACE}"
kubectl -n "$K8S_NAMESPACE" delete job retrieval-eval --ignore-not-found
OLLAMA_HOST_IP="$OLLAMA_HOST_IP" python3 k8s/step7b/render.py
python3 -c "
import yaml
from pathlib import Path
docs = [d for d in yaml.safe_load_all(Path('k8s/step7b/manifests.yaml').read_text()) if d and d.get('kind') == 'Job' and d['metadata']['name'] == 'retrieval-eval']
Path('output/eval-job.yaml').write_text(yaml.safe_dump_all(docs, sort_keys=False))
"
python3 k8s/step7b/render.py
kubectl apply -f output/eval-job.yaml
rm -f output/eval-job.yaml

kubectl -n "$K8S_NAMESPACE" wait --for=condition=complete job/retrieval-eval --timeout=120s
REPORT=$(kubectl -n "$K8S_NAMESPACE" logs job/retrieval-eval)
echo "$REPORT"
printf '%s\n' "$REPORT" | python3 -c "
import json, sys
data = json.load(sys.stdin)
hybrid = data['metrics']['hybrid']
assert hybrid['recall_at_5'] >= 0.7 and hybrid['mrr_at_5'] >= 0.7, hybrid
print('Eval gate passed:', hybrid)
"
