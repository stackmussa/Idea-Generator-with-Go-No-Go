# Kubernetes foundation
Only namespace and default-deny policy are prepared. Application manifests, ConfigMaps generated from config/verdict-v1.json, Secrets, DNS/service allow rules, M5-only public egress, probes/HPA/jobs/PVCs remain future work. Never apply a broad namespace allow rule: UI must reach gateway only. Native NetworkPolicy cannot enforce domain allow-lists; M5 applies them in code. Exclude cluster/private ranges from public egress, allow only required ports.

Use isolated test namespace for enforcement proof. First verify two identical non-root HTTP client pods can reach a known reachable external HTTP endpoint. Apply deny egress to both; verify external access fails. Label one as tool-layer and permit only that pod's external egress, plus DNS UDP/TCP 53 to kube-dns. Verify M5 succeeds and non-M5 fails with bounded timeouts. Also verify permitted service traffic succeeds and forbidden service traffic fails. Capture commands, exit codes and screenshots; merely accepting YAML is not proof. Do not test against a destination that was never reachable before the policy.

Secret example command, PowerShell at project root: `kubectl --context idea-validator -n idea-validator create secret generic app-secrets --from-env-file=.env` (review names first; preferably use service-specific secret files). Never export Secret YAML to Git. Resources from guide examples are starting points, not measurements. Cluster is not declared operational until actual node, deployment, service and policy checks pass.

## Executed smoke fixtures
`smoke.yaml` is a non-root HTTP server deployment/service in idea-validator-smoke. Two temporary busybox clients were created with kubectl run (client role=client, tools role=tools). `smoke-policy.yaml` selects only the client for restricted egress, allowing cluster DNS and the web service. The unrestricted control is intentional for this isolated test; it is not the final production M5 policy. Successful enforcement results are in docs/VALIDATION.md. Final namespace-wide deny plus explicit M5-only public egress still needs service contracts.

PowerShell from C:\SCD_Project, context idea-validator:
```powershell
kubectl --context idea-validator get nodes
kubectl --context idea-validator -n idea-validator-smoke get pods
kubectl --context idea-validator -n idea-validator-smoke exec client -- wget -T 10 -qO- http://web:8080
kubectl --context idea-validator -n idea-validator-smoke exec client -- wget -T 10 -q -O /dev/null http://example.com
kubectl --context idea-validator -n idea-validator-smoke exec tools -- wget -T 15 -q -O /dev/null http://example.com
```
Expect Ready, running pods, `ready`, timeout/nonzero for restricted external access, then success/zero for control. No test resources deleted automatically.
