# Environment audit
Observed 2026-11-29; PATH differs between sandbox and normal Windows shell. Missing on sandbox PATH does not imply absent installation.

Windows 11 Enterprise 10.0.26200 x64 (brief said Pro); Core Ultra 7 255H; 7,857,736 KiB RAM (~7.5 GiB); C: ~404 GiB free / 476 GiB. CIM virtualization flag False, yet Ubuntu WSL2 actually launches: do not change BIOS based on this flag alone.

| Tool | Installed | Version | Working | Action Required |
|---|---|---|---|---|
| Git Windows | Yes | 2.56.1 | Yes | Configure user.name/email before commit; unset locally/effectively |
| Git Ubuntu | Yes | 2.53.0 | Yes | Identity check before commits |
| GitHub remote | Configured | HTTPS | ls-remote exit 0, no refs | Authentication/write permission and collaborator state not verified |
| Windows Python | Yes | 3.1.2 | Version command only | Install project Python 3.12 alongside; do not replace old runtime |
| Ubuntu Python | Yes | 3.14.4 | Yes | Use 3.12 project environment |
| pip/venv Ubuntu | No usable setup | pip absent | venv fails: ensurepip unavailable | Project 3.12 runtime needed |
| WSL/Ubuntu | Yes | WSL2 / Ubuntu 26.04.1 | Launches, systemd PID1 | Docker WSL integration needs enabling |
| Docker Desktop/CLI | Yes | CLI 29.9.3 | Engine started during setup | Ubuntu integration missing |
| Compose | Yes | 5.7.1 | Version works | Runtime validation recorded separately |
| kubectl | Yes | 1.37.3 | Client works, no context | Create local cluster |
| Minikube | Yes | 1.39.0 | No existing profile | Recommend Docker driver + Calico |
| kind/k3d/Helm | Not found on checked PATH | Unknown | Not verified | No duplicate cluster tools needed; Helm optional |
| GitHub CLI | Not found | Unknown | Not verified | Install/login to verify permissions/settings |
| Node/npm | Not found | Unknown | Not verified | Needed when frontend implementation begins |

Never dump environment variable values or credential helper contents. Audit exposed only tool paths and non-sensitive configuration. No commits exist locally, so no committed secrets exist in local history; remote history/auth still unverified. Original staged empty readme preserved in index; new files remain unstaged.

## Verified updates after setup
- Installed Python 3.12.10 alongside Python 3.1.2; created .venv; pip 25.0.1, pinned dev dependencies installed and pip check passed. requirements-dev.lock.txt records resolved versions. Ubuntu system Python remains 3.14.4 without pip/venv support; use the Windows project venv for now.
- Installed GitHub CLI 2.106.0; auth status explicitly says not logged in. Authentication, push permissions, remote settings and collaborator identity cannot yet be verified.
- Docker Desktop 4.100.1 / Engine 29.9.3; Windows and native Ubuntu Docker both work after user enabled integration. Ubuntu docker compose 5.7.1 confirmed.
- Postgres/Redis/Qdrant started and actual probes passed; stopped afterward, named volumes retained.
- Minikube idea-validator created with Calico; Kubernetes 1.37.0, node Ready, sample deployment Ready, service connectivity passed. Initial code 137 interruption recovered after retry and WSL integration restart. No definite root cause established (OOMKilled false).
- Calico enforcement proved in isolated smoke namespace: client baseline external request passed, policy applied, client external request timed out, unrestricted tools control succeeded, client-to-web service remained reachable. This proves enforcement, not completeness of final application policies.

## Completion pass (supersedes earlier missing-tool entries)
GitHub stackmussa authenticated; repository public, empty before approved bootstrap, default branch name main; owner admin/push verified; malik-nisarahmad retains push permission. No branches/workflows/issues/rulesets existed at inspection. Setup tracking issue #1 created. Git identity set repository-locally to verified name Mussa Raza and GitHub noreply email. GitHub Projects inspection unavailable because token lacks read:project; no broader scope requested.

Ubuntu now has user-local uv 0.13.10, managed CPython 3.12.16, and independent environment /home/workingnode/.venvs/scd-project with pip 26.3 and all pinned dev dependencies. pip check, config validation and ruff pass. System Python remains unchanged. WSL/Ubuntu setup is complete.

Infrastructure images updated/scanned; see SECURITY_SCAN.md. Owner explicitly approved initial push and main protection on 2026-11-29. These live settings and CI runs must be verified from GitHub after publication.
