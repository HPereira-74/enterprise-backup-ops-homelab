# Enterprise Backup Operations, Incident Response & Automation Lab

End-to-end Windows and Linux backup operations homelab built to demonstrate **Backup & Data Protection Operations** readiness. Designed under strict 16 GB host hardware constraints, this lab implements a **Zero-Trust 3-2-1-1-0** architecture using **Veeam Backup & Replication v13.1.2.57**, a **Hardened Linux XFS Repository**, **MinIO AIStor Free S3 Object Lock** with least-privilege IAM, formal incident response, and Python/HTML/CSS/JS operational reporting.

**Project Status:** Phase 3 Complete → Starting Phase 4 (Backup Chains, Veeam IAM Hardening & Timed DR Drills) | **Repository Governance:** Protected `main` branch with 4-job CI quality gate (`Gitleaks`, Runbook Structural Guardrail, `markdownlint-cli2`, offline `lychee`).

## Security & 3-2-1-1-0 Implementation

- **3 Copies / 2 Media Types:** Live workloads (`DC01`, `LINUX01`) + Primary block repository (`REPO01` 50 GB XFS `reflink=1, crc=1`) + Secondary object tier (`MinIO AIStor Free` 30 GB S3).
- **1 Isolated Logical Tier & 1 Immutable Copy:** 7-day Linux immutability (`veeamimmurepo` / `chattr +i`) on `/backups` plus S3 Object Lock on bucket `veeam-s3-copy` over TLS 1.2 (4096-bit SAN cert). *(Lab vs. Production Note: MinIO S3 is co-located on a separate virtual disk on `REPO01` to stay within the 16 GB host RAM cap; enterprise production isolates the S3 tier in a separate fault domain or cloud region.)*
- **Zero-Trust Backup Plane:** `VEEAM01` runs in an isolated `WORKGROUP` with built-in Administrator (`SID -500`) disabled; `REPO01` has `veeamrepo` revoked from `sudo`, UFW `22/tcp` removed, both `ssh.socket` and `ssh.service` permanently disabled, and MinIO Web Console bound strictly to `127.0.0.1:9001`.
- **Least-Privilege S3 IAM:** Dedicated `svc_minio_veeam` service account scoped strictly to `veeam-s3-copy` and `veeam-s3-copy/*` (bucket creation, deletion, and admin APIs explicitly denied).
- **0 Unverified Errors:** Validated via timed Granular AD Restore (`j.silva` + `GRP_Finance`) and Linux File-Level Recovery (`/srv/appdata` verified against an external read-only SHA-256 baseline manifest) in Phase 4.

## Lab Inventory & Resource Engineering

To prevent host RAM exhaustion and HDD I/O thrashing on a 16 GB host, active workloads are budgeted at **<=10 GB concurrent RAM** (powering off the idle workload VM between Windows and Linux drills) with all thin-provisioned VMDKs isolated on `D:\VMWARE\VM\`.

| Hostname | Static IP | Operating System | Role / Security Zone | vCPU / RAM | Storage Layout (Thin) |
| --- | --- | --- | --- | --- | --- |
| `DC01` | `192.168.74.10` | Windows Server 2025 Datacenter Eval | Forest Root DC + AD-Integrated DNS (`lab.internal`) | 2 vCPU / 2.5 GB | 40 GB OS |
| `VEEAM01` | `192.168.74.20` | Windows Server 2025 Standard Eval | Veeam B&R `v13.1.2.57` (`WORKGROUP`, Isolated) | 2 vCPU / 6.06 GB | 100 GB OS + 80 GB `D:` (`VeeamData`) |
| `REPO01` | `192.168.74.30` | Ubuntu 24.04 LTS Server | Hardened XFS Repo + MinIO S3 (SSH Disabled) | 2 vCPU / 1.5 GB | 20 GB OS + 50 GB XFS + 30 GB XFS |
| `LINUX01` | `192.168.74.40` | Ubuntu 26.04.1 LTS Server | Nginx + `/srv/appdata` SQLite + Veeam Agent `v13.1.2.11` | 1 vCPU / 1.5 GB | 20 GB ext4 + 1 GiB swap |

## Enterprise Platform Alignment

| Enterprise Platform | Lab Equivalent & Transferable Operational Concept |
| --- | --- |
| **Veeam Backup & Replication** | Directly deployed on `VEEAM01` managing Windows/Linux Agents, VSS application-aware processing, hardened repos, and granular Explorers. |
| **Rubrik** | Policy-driven retention, immutable backup tiers, Four-Eyes authorization, and read-only API/scripted daily health reporting. |
| **IBM Storage Protect** | Multi-tier storage pool design (primary XFS disk pool + secondary S3 copy), retention governance, and capacity threshold management. |
| **NetApp / Active IQ** | Proactive capacity telemetry, 80% utilization alerting drills, and snapshot/restore integrity verification. |
| **Kasten K10** | Planned post-application bonus expansion (Phase 7) for Kubernetes (`k3s` + PostgreSQL) namespace DR to MinIO S3. |

## Execution Roadmap

| Phase | Scope & Key Deliverables | Status |
| --- | --- | --- |
| **Phase 0** | Hypervisor network topology (`VMnet8` `192.168.74.0/24`), storage isolation, ISO staging | Complete |
| **Phase 1** | `DC01` AD DS + Forward/Reverse DNS, `LabCorp` OUs, `svc_veeam_backup`, `GRP_Finance` | Complete |
| **Phase 2** | `VEEAM01` tuning (`ServicesPipeTimeout`, Defender KB1999), `REPO01` Hardened XFS + MinIO S3 Object Lock + final SSH/sudo lock | Complete |
| **Phase 3** | `LINUX01` Nginx + SQLite workload, external SHA-256 manifest, Veeam Agent `v13.1.2.11` + `blksnap` DKMS deployment | Complete |
| **Phase 4** | Active/Incremental/Synthetic Full chains, S3 Backup Copy, Veeam MFA/RBAC/Four-Eyes, Timed Fire Drills 1–3 (Immutability, AD & Linux Restore) | Next |
| **Phase 5** | Controlled failures (Windows VSS/Creds, Linux UFW/Agent, >80% Repo Capacity), log triage, formal Incident Reports (`INC-001`–`INC-003`) | Planned |
| **Phase 6** | Read-only `veeam_viewer` Python telemetry (`backup_health_report.py`) → interactive HTML/CSS/JS `daily_backup_report.html` | Planned |
| **Phase 7** | Bonus: `k3s` + PostgreSQL + Kasten K10 S3 DR & Prometheus/Grafana storage telemetry | Bonus |

## Key Verification Highlights

Selected high-signal proof of implemented security and operational readiness. See the full curated phase-by-phase gallery in [Verification Evidence Gallery](docs/evidence.md).

### 1. Dual-Tier Immutable 3-2-1-1-0 Repositories (Veeam v13)

![All three repositories registered in Veeam v13 including Hardened XFS and MinIO S3 Immutable](assets/screenshots/phase-2-backup-plane/p2-07-veeam-3-2-1-1-0-repos.png)

### 2. Least-Privilege MinIO S3 IAM Enforcement

![Veeam receiving AccessDenied when attempting unauthorized bucket creation on MinIO S3](assets/screenshots/phase-2-backup-plane/p2-06-minio-s3-iam-denied.png)

### 3. Hardened Linux Repository Final Lock (Zero SSH Exposure)

![REPO01 ssh.socket and ssh.service disabled with only Veeam and MinIO ports listening](assets/screenshots/phase-2-backup-plane/p2-08-repo01-ssh-disabled-ports.png)

### 4. Centrally Managed Linux Agent Deployment (`PG-Linux-Production`)

![Veeam Console showing linux01.lab.internal Online with Veeam Agent v13.1.2.11 Installed](assets/screenshots/phase-3-linux01/p3-04-veeam01-pg-linux-online.png)

## Documentation & Ops-as-Code Structure

- [Operational Runbook, Change Control & DR Plan](docs/runbook.md) — End-to-end architecture, `CHG-001`–`CHG-006` log, RPO/RTO matrix, and execution notes.
- [Infrastructure Config & Snapshot Reference](docs/config-reference.md) — Exact paths, UUID mounts, systemd units, UFW rules, SHA-256 baseline hashes, and VMware cold snapshot catalog.
- [Verification Evidence Gallery](docs/evidence.md) — Curated screenshots across Phases 1–3 with per-capture technical verification notes.
- **CI Quality Gate (`.github/workflows/ci-quality-gate.yml`):** Every Pull Request into `main` must pass `Gitleaks` secret scanning, Runbook Structural Guardrails, `markdownlint-cli2`, and offline `lychee` link/image validation.
