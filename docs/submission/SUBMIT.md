# Submission and demonstration

1. Share the GitHub repository link in GCR and confirm the instructor can open it. Review the final PR with the counterpart before merging.
2. Upload Final_Report.pdf and the captioned screenshot evidence. Consult SCREENSHOTS.md for gaps.
3. Have Mussa and Nisar sign CONTRIBUTIONS.md or its printed copy. Include the AI usage log and decisions 001–004.
4. Use the approved course channel for the private fine-tuning dataset if required. The public repository includes manifests and training scripts.

For the existing cluster, use two PowerShell windows:

    kubectl --context idea-validator --request-timeout=10s -n idea-validator get deploy,sts,pods,pvc
    kubectl --context idea-validator -n idea-validator port-forward svc/web-ui 18080:8080

Open http://127.0.0.1:18080 and check /health and /api/health. Register and save a profile, then demonstrate evidence search, niches and the activity view when their dependencies are ready. Use existing documented verdict and trace evidence when the live dependency is unavailable. Demo fixtures are labeled in the UI. For a new local cluster, follow docs/STEP7B.md. For the Compose UI and a preinstalled pinned Ollama model, follow docs/STEP7A.md.
