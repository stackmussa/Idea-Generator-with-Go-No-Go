"""Render the laptop-sized Step 7B stack without embedding secrets.

Set OLLAMA_HOST_IP to the cluster-reachable Windows host address before deployment.
The default documentation address fails closed until that mapping is configured.
"""

import ipaddress
import os
from pathlib import Path

import yaml

NS = "idea-validator"
ROOT = Path(__file__).resolve().parents[2]
HOST = ipaddress.ip_address(os.getenv("OLLAMA_HOST_IP", "192.0.2.1"))
if HOST.version != 4:
    raise SystemExit("OLLAMA_HOST_IP must be an IPv4 address")
IMAGE = {
    "web-ui": "web-ui", "gateway": "gateway", "profile": "profile",
    "knowledge-live": "knowledge-live", "niche-analyst": "niches",
    "orchestrator": "orchestrator", "ideation": "ideation",
    "validation-agents": "validation", "verdict-engine": "verdict",
    "scorer": "scorer", "critic": "critic", "tool-live": "tools-live",
}
TARGETS = {
    "web-ui": ["gateway"],
    "gateway": ["profile", "orchestrator", "knowledge-live", "niche-analyst"],
    "profile": ["postgres", "redis"],
    "knowledge-live": ["postgres", "qdrant"],
    "niche-analyst": ["postgres", "knowledge-live"],
    "orchestrator": [
        "profile", "knowledge-live", "niche-analyst", "ideation",
        "validation-agents", "verdict-engine", "critic", "scorer", "redis",
    ],
    "ideation": ["scorer"], "validation-agents": ["scorer"],
    "scorer": ["tool-live"], "critic": [], "verdict-engine": [],
    "tool-live": [], "postgres": [], "redis": [], "qdrant": [],
    "ingest": ["tool-live", "knowledge-live", "postgres", "qdrant"],
    "profile-migrate": ["postgres"], "knowledge-migrate": ["postgres"],
    "niche-migrate": ["postgres"], "retrieval-eval": [],
}
MEMORY = {
    "web-ui": (32, 128), "gateway": (64, 128), "profile": (128, 256),
    "knowledge-live": (192, 512), "niche-analyst": (96, 256),
    "orchestrator": (96, 256), "ideation": (64, 128),
    "validation-agents": (64, 128), "verdict-engine": (64, 128),
    "scorer": (64, 128), "critic": (64, 128), "tool-live": (96, 192),
}
CPU_LIMIT = {
    "knowledge-live": "1500m",
    "niche-analyst": "1000m",
}
DB = {
    "POSTGRES_HOST": "postgres", "POSTGRES_PORT": "5432",
    "POSTGRES_DB": "idea_validator", "POSTGRES_USER": "idea_app",
}
def url(name: str) -> str:
    return f"http://{name}:8000"


ENV = {
    "web-ui": {"GATEWAY_URL": url("gateway")},
    "gateway": {
        "WORKFLOW_MODE": "step5", "STEP5_MODEL_PROVIDER": "ollama",
        "STEP5_MODEL_VARIANT": "base", "GATEWAY_REQUESTS_PER_MINUTE": "120",
        "PROFILE_SERVICE_URL": url("profile"),
        "ORCHESTRATOR_SERVICE_URL": url("orchestrator"),
        "KNOWLEDGE_SERVICE_URL": url("knowledge-live"),
        "NICHE_SERVICE_URL": url("niche-analyst"),
    },
    "profile": DB | {
        "REDIS_URL": "redis://redis:6379/0",
        "SESSION_TTL_SECONDS": "3600",
        "PROFILE_CACHE_TTL_SECONDS": "300",
        "AUTH_ATTEMPTS_PER_MINUTE": "10",
        "RUBRIC_VERSION": "v1",
    },
    "knowledge-live": DB | {
        "VECTOR_STORE_URL": "http://qdrant:6333",
        "KNOWLEDGE_SEARCH_MODE": "hybrid",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
    },
    "niche-analyst": DB | {"KNOWLEDGE_SERVICE_URL": url("knowledge-live")},
    "orchestrator": {
        "WORKFLOW_MODE": "step5", "STEP5_MODEL_PROVIDER": "ollama",
        "STEP5_MODEL_VARIANT": "base", "HOSTED_FALLBACK_ENABLED": "false",
        "PROFILE_SERVICE_URL": url("profile"),
        "KNOWLEDGE_SERVICE_URL": url("knowledge-live"),
        "NICHE_SERVICE_URL": url("niche-analyst"),
        "IDEATION_SERVICE_URL": url("ideation"),
        "VALIDATION_SERVICE_URL": url("validation-agents"),
        "VERDICT_SERVICE_URL": url("verdict-engine"),
        "CRITIC_SERVICE_URL": url("critic"),
        "SCORER_SERVICE_URL": url("scorer"),
        "TOOL_SERVICE_URL": url("tool-live"),
        "REDIS_URL": "redis://redis:6379/0",
    },
    "ideation": {"SCORER_SERVICE_URL": url("scorer")},
    "validation-agents": {"SCORER_SERVICE_URL": url("scorer")},
    "scorer": {
        "SCORER_MODE": "ollama", "MODEL_LOAD": "true",
        "OLLAMA_URL": "http://host.docker.internal:11434",
        "OLLAMA_TEMPERATURE": "0", "OLLAMA_KEEP_ALIVE": "1m",
        "MODEL_CONTEXT_LENGTH": "2048", "MODEL_MAX_NEW_TOKENS": "256",
        "MODEL_MAX_CONCURRENT_REQUESTS": "1", "MODEL_TIMEOUT_SECONDS": "220",
    },
    "tool-live": {
        "TOOL_MODE": "live", "HOSTED_FALLBACK_ENABLED": "false",
        "HOSTED_FALLBACK_MAX_CALLS": "0",
        "TOOL_ALLOWED_DOMAINS": "hacker-news.firebaseio.com,api.github.com,api.stackexchange.com",
        "TOOL_TIMEOUT_SECONDS": "10",
        "TOOL_REQUESTS_PER_MINUTE": "120",
        "TOOL_DOMAIN_LIMITS": '{"api.github.com":6,"api.stackexchange.com":10,"hacker-news.firebaseio.com":120}',
    },
}
SECRET_KEYS = {
    "profile": ["POSTGRES_PASSWORD", "WORKFLOW_SERVICE_TOKEN"],
    "knowledge-live": ["POSTGRES_PASSWORD"],
    "niche-analyst": ["POSTGRES_PASSWORD"],
    "orchestrator": ["WORKFLOW_SERVICE_TOKEN"],
    "scorer": ["WORKFLOW_SERVICE_TOKEN"],
    "critic": ["WORKFLOW_SERVICE_TOKEN"],
    "tool-live": ["WORKFLOW_SERVICE_TOKEN"],
}
NONROOT_POD = {
    "runAsNonRoot": True, "runAsUser": 10001,
    "seccompProfile": {"type": "RuntimeDefault"},
}
HARDENED_CONTAINER = {
    "allowPrivilegeEscalation": False,
    "capabilities": {"drop": ["ALL"]},
}


def obj(kind, name, spec, *, api="v1", metadata_extra=None):
    metadata = {"name": name, "namespace": NS}
    if metadata_extra:
        metadata |= metadata_extra
    return {"apiVersion": api, "kind": kind, "metadata": metadata, "spec": spec}


def env(name):
    values = ENV.get(name, {})
    result = [{"name": k, "value": v} for k, v in values.items()]
    if name == "orchestrator":
        result += [
            {"name": k, "valueFrom": {"configMapKeyRef": {"name": "runtime-config", "key": k}}}
            for k in (
                "M12_TOKEN_BUDGET", "M12_TOOL_CALL_BUDGET",
                "M12_STEP_BUDGET", "M12_COST_BUDGET_USD",
            )
        ]
    if name == "scorer":
        result += [
            {"name": k, "valueFrom": {"configMapKeyRef": {"name": "runtime-config", "key": k}}}
            for k in ("SCORER_MODEL_VARIANT", "OLLAMA_MODEL_TAG", "HOSTED_FALLBACK_ENABLED")
        ]
    if name == "verdict-engine":
        result.append({"name": "VERDICT_CONFIG_PATH", "value": "/app/config/verdict-v1.json"})
    result += [
        {"name": k, "valueFrom": {"secretKeyRef": {"name": "app-secrets", "key": k}}}
        for k in SECRET_KEYS.get(name, [])
    ]
    return result


def resources(name):
    request, limit = MEMORY[name]
    return {
        "requests": {"cpu": "25m", "memory": f"{request}Mi"},
        "limits": {"cpu": CPU_LIMIT.get(name, "500m"), "memory": f"{limit}Mi"},
    }


def probe(path, port, *, failure_threshold=12, timeout=3):
    return {
        "httpGet": {"path": path, "port": port},
        "initialDelaySeconds": 5,
        "periodSeconds": 10,
        "timeoutSeconds": timeout,
        "failureThreshold": failure_threshold,
    }


objects = []
objects.append({
    "apiVersion": "v1",
    "kind": "ConfigMap",
    "metadata": {"name": "runtime-config", "namespace": NS},
    "data": {
        "SCORER_MODEL_VARIANT": "base",
        "OLLAMA_MODEL_TAG": "qwen2.5:3b-instruct-q8_0",
        "HOSTED_FALLBACK_ENABLED": "false",
        "M12_TOKEN_BUDGET": "60000",
        "M12_TOOL_CALL_BUDGET": "30",
        "M12_STEP_BUDGET": "15",
        "M12_COST_BUDGET_USD": "0.05",
        "VERDICT_CONFIG_VERSION": "v1",
    },
})
objects.append({
    "apiVersion": "v1",
    "kind": "ConfigMap",
    "metadata": {"name": "verdict-config", "namespace": NS},
    "data": {"verdict-v1.json": (ROOT / "config/verdict-v1.json").read_text(encoding="utf-8")},
})
objects.append({
    "apiVersion": "v1",
    "kind": "ConfigMap",
    "metadata": {"name": "eval-retrieval-config", "namespace": NS},
    "data": {
        "run.py": (ROOT / "eval/retrieval/run.py").read_text(encoding="utf-8"),
        "cases.json": (ROOT / "eval/retrieval/cases.json").read_text(encoding="utf-8"),
    },
})

for name, suffix in IMAGE.items():
    port = 8080 if name == "web-ui" else 8000
    security = dict(HARDENED_CONTAINER)
    if name == "web-ui":
        security["readOnlyRootFilesystem"] = True
    probe_timeout = 8 if name in {"knowledge-live", "niche-analyst"} else 3
    container = {
        "name": name,
        "image": f"idea-validator-{suffix}:foundation",
        "imagePullPolicy": "Never",
        "ports": [{"containerPort": port}],
        "env": env(name),
        "resources": resources(name),
        "securityContext": security,
        "livenessProbe": probe("/health", port, failure_threshold=6, timeout=probe_timeout),
        "readinessProbe": probe("/ready", port, failure_threshold=18, timeout=probe_timeout),
    }
    pod = {"containers": [container], "securityContext": dict(NONROOT_POD)}
    if name == "scorer":
        pod["hostAliases"] = [{"ip": str(HOST), "hostnames": ["host.docker.internal"]}]
    if name == "verdict-engine":
        pod["volumes"] = [{"name": "verdict-config", "configMap": {"name": "verdict-config"}}]
        container["volumeMounts"] = [{
            "name": "verdict-config",
            "mountPath": "/app/config/verdict-v1.json",
            "subPath": "verdict-v1.json",
            "readOnly": True,
        }]
    objects.append(obj("Deployment", name, {
        "replicas": 1,
        "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
        "selector": {"matchLabels": {"app": name}},
        "template": {"metadata": {"labels": {"app": name}}, "spec": pod},
    }, api="apps/v1"))
    objects.append(obj("Service", name, {
        "type": "ClusterIP",
        "selector": {"app": name},
        "ports": [{"name": "http", "port": port, "targetPort": port}],
    }))

objects.append(obj("HorizontalPodAutoscaler", "gateway", {
    "scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": "gateway"},
    "minReplicas": 1,
    "maxReplicas": 3,
    "metrics": [{
        "type": "Resource",
        "resource": {"name": "cpu", "target": {"type": "Utilization", "averageUtilization": 75}},
    }],
}, api="autoscaling/v2"))

objects.append(obj("Ingress", "idea-validator", {
    "ingressClassName": "nginx",
    "rules": [{
        "http": {
            "paths": [{
                "path": "/",
                "pathType": "Prefix",
                "backend": {"service": {"name": "web-ui", "port": {"number": 8080}}},
            }],
        },
    }],
}, api="networking.k8s.io/v1"))

STATEFUL = [
    ("postgres", "idea-validator-postgres:foundation", 5432, "/var/lib/postgresql/data", "2Gi",
     ("64Mi", "256Mi"), "500m",
     ["postgres", "-c", "shared_buffers=32MB", "-c", "work_mem=2MB",
      "-c", "maintenance_work_mem=32MB", "-c", "max_connections=40",
      "-c", "max_parallel_workers_per_gather=0"]),
    ("redis", "redis:7.4.2-alpine", 6379,
     "/data", "512Mi", ("32Mi", "64Mi"), "250m",
     ["--appendonly", "yes", "--maxmemory", "48mb", "--maxmemory-policy", "noeviction"]),
    ("qdrant", "qdrant/qdrant:v1.13.2",
     6333, "/qdrant/storage", "2Gi", ("64Mi", "192Mi"), "500m", None),
]

for name, image, port, path, size, (mem_req, mem_lim), cpu_lim, args in STATEFUL:
    envs = []
    if name == "postgres":
        envs = [{"name": k, "value": v} for k, v in DB.items() if k != "POSTGRES_HOST"]
        envs += [
            {"name": "PGDATA", "value": "/var/lib/postgresql/data/pgdata"},
            {"name": "POSTGRES_PASSWORD", "valueFrom": {"secretKeyRef": {"name": "app-secrets", "key": "POSTGRES_PASSWORD"}}},
        ]
    elif name == "qdrant":
        envs = [
            {"name": "QDRANT__STORAGE__PERFORMANCE__MAX_SEARCH_THREADS", "value": "1"},
            {"name": "QDRANT__STORAGE__OPTIMIZERS__MAX_OPTIMIZATION_THREADS", "value": "1"},
        ]
    command = {
        "postgres": ["sh", "-c", "pg_isready -U idea_app -d idea_validator"],
        "redis": ["redis-cli", "ping"],
    }.get(name)
    state_probe = (
        {"exec": {"command": command}}
        if command
        else {"httpGet": {"path": "/readyz", "port": port}}
    ) | {
        "initialDelaySeconds": 15 if name == "postgres" else 5,
        "periodSeconds": 10,
        "timeoutSeconds": 3,
        "failureThreshold": 18 if name == "postgres" else 12,
    }
    container = {
        "name": name,
        "image": image,
        "imagePullPolicy": "IfNotPresent" if name != "postgres" else "Never",
        "ports": [{"containerPort": port}],
        "env": envs,
        "volumeMounts": [{"name": "data", "mountPath": path}],
        "resources": {"requests": {"cpu": "25m", "memory": mem_req}, "limits": {"cpu": cpu_lim, "memory": mem_lim}},
        "securityContext": dict(HARDENED_CONTAINER),
        "livenessProbe": dict(state_probe),
        "readinessProbe": dict(state_probe),
    }
    if name == "redis":
        container["command"] = ["redis-server"]
    if args is not None:
        container["args"] = args
    pod_spec = {"containers": [container]}
    if name == "postgres":
        pod_spec["securityContext"] = {
            "runAsNonRoot": True, "runAsUser": 70, "runAsGroup": 70, "fsGroup": 70,
            "seccompProfile": {"type": "RuntimeDefault"},
        }
    elif name == "redis":
        pod_spec["securityContext"] = {
            "runAsNonRoot": True, "runAsUser": 999, "runAsGroup": 1000, "fsGroup": 1000,
            "seccompProfile": {"type": "RuntimeDefault"},
        }
    else:
        pod_spec["securityContext"] = {"seccompProfile": {"type": "RuntimeDefault"}}
    objects.append(obj("StatefulSet", name, {
        "serviceName": name,
        "replicas": 1,
        "selector": {"matchLabels": {"app": name}},
        "template": {"metadata": {"labels": {"app": name}}, "spec": pod_spec},
        "volumeClaimTemplates": [{
            "metadata": {"name": "data"},
            "spec": {"accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": size}}},
        }],
    }, api="apps/v1"))
    objects.append(obj("Service", name, {
        "selector": {"app": name},
        "ports": [{"port": port, "targetPort": port}],
    }))

for name, module, image in [
    ("profile-migrate", "services/profile/alembic.ini", "profile"),
    ("knowledge-migrate", "services/knowledge_base/alembic.ini", "knowledge-live"),
    ("niche-migrate", "services/niche_analyst/alembic.ini", "niches"),
]:
    container = {
        "name": name,
        "image": f"idea-validator-{image}:foundation",
        "imagePullPolicy": "Never",
        "command": ["python", "-m", "alembic", "-c", module, "upgrade", "head"],
        "env": [{"name": k, "value": v} for k, v in DB.items()] + [
            {"name": "POSTGRES_PASSWORD", "valueFrom": {"secretKeyRef": {"name": "app-secrets", "key": "POSTGRES_PASSWORD"}}}
        ],
        "resources": {"requests": {"cpu": "25m", "memory": "64Mi"}, "limits": {"cpu": "250m", "memory": "256Mi"}},
        "securityContext": dict(HARDENED_CONTAINER),
    }
    objects.append(obj("Job", name, {
        "ttlSecondsAfterFinished": 86400,
        "template": {
            "metadata": {"labels": {"app": name}},
            "spec": {"restartPolicy": "OnFailure", "securityContext": dict(NONROOT_POD), "containers": [container]},
        },
    }, api="batch/v1"))

objects.append(obj("Job", "retrieval-eval", {
    "ttlSecondsAfterFinished": 86400,
    "template": {
        "metadata": {"labels": {"app": "retrieval-eval"}},
        "spec": {
            "restartPolicy": "OnFailure",
            "securityContext": dict(NONROOT_POD),
            "volumes": [{"name": "eval-retrieval-config", "configMap": {"name": "eval-retrieval-config"}}],
            "containers": [{
                "name": "retrieval-eval",
                "image": "idea-validator-knowledge-live:foundation",
                "imagePullPolicy": "Never",
                "command": ["python", "/app/eval/retrieval/run.py"],
                "env": [{"name": "PYTHONPATH", "value": "/app"}],
                "volumeMounts": [{
                    "name": "eval-retrieval-config",
                    "mountPath": "/app/eval/retrieval",
                    "readOnly": True,
                }],
                "resources": {"requests": {"cpu": "25m", "memory": "64Mi"}, "limits": {"cpu": "500m", "memory": "256Mi"}},
                "securityContext": dict(HARDENED_CONTAINER),
            }],
        },
    },
}, api="batch/v1"))

objects.append(obj("CronJob", "ingest-freshness", {
    "schedule": "0 3 * * *",
    "suspend": True,
    "concurrencyPolicy": "Forbid",
    "jobTemplate": {
        "spec": {
            "template": {
                "metadata": {"labels": {"app": "ingest"}},
                "spec": {
                    "restartPolicy": "OnFailure",
                    "securityContext": dict(NONROOT_POD),
                    "containers": [{
                        "name": "ingest",
                        "image": "idea-validator-ingest:foundation",
                        "imagePullPolicy": "Never",
                        "env": [{"name": k, "value": v} for k, v in DB.items()] + [
                            {"name": "POSTGRES_PASSWORD", "valueFrom": {"secretKeyRef": {"name": "app-secrets", "key": "POSTGRES_PASSWORD"}}},
                            {"name": "TOOL_SERVICE_URL", "value": url("tool-live")},
                            {"name": "VECTOR_STORE_URL", "value": "http://qdrant:6333"},
                        ],
                        "resources": {"requests": {"cpu": "50m", "memory": "128Mi"}, "limits": {"cpu": "500m", "memory": "768Mi"}},
                        "securityContext": dict(HARDENED_CONTAINER),
                    }],
                },
            },
        },
    },
}, api="batch/v1"))

for name, targets in TARGETS.items():
    egress = [{
        "to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}}}],
        "ports": [{"protocol": "UDP", "port": 53}, {"protocol": "TCP", "port": 53}],
    }]
    egress += [{
        "to": [{"podSelector": {"matchLabels": {"app": target}}}],
        "ports": [{"protocol": "TCP", "port": (
            5432 if target == "postgres" else
            6379 if target == "redis" else
            6333 if target == "qdrant" else
            8080 if target == "web-ui" else 8000
        )}],
    } for target in targets]
    if name == "scorer":
        egress.append({
            "to": [{"ipBlock": {"cidr": f"{HOST}/32"}}],
            "ports": [{"protocol": "TCP", "port": 11434}],
        })
    if name == "tool-live":
        egress.append({
            "to": [{"ipBlock": {"cidr": "0.0.0.0/0", "except": [
                "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16",
            ]}}],
            "ports": [{"protocol": "TCP", "port": 443}],
        })
    clients = [source for source, destinations in TARGETS.items() if name in destinations]
    ingress = [{"from": [{"podSelector": {"matchLabels": {"app": source}}}]} for source in clients]
    if name == "web-ui":
        ingress.append({
            "from": [{"ipBlock": {"cidr": "0.0.0.0/0"}}, {"namespaceSelector": {}}],
            "ports": [{"protocol": "TCP", "port": 8080}],
        })
    objects.append(obj("NetworkPolicy", f"allow-{name}", {
        "podSelector": {"matchLabels": {"app": name}},
        "policyTypes": ["Ingress", "Egress"],
        "ingress": ingress,
        "egress": egress,
    }, api="networking.k8s.io/v1"))

output = Path(__file__).with_name("manifests.yaml")
output.write_text(yaml.safe_dump_all(objects, sort_keys=False), encoding="utf-8")
print(f"Rendered {len(objects)} resources to {output}")
