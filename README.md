# Enterprise Backup Operations, Incident Response & Automation Lab

End-to-end Windows and Linux backup operations homelab built to demonstrate **Backup & Data Protection Operations** readiness. Designed under strict 16 GB host hardware constraints, this lab implements a **Zero-Trust 3-2-1-1-0** architecture using **Veeam Backup & Replication v13.1.2.57**, a **Hardened Linux XFS Repository**, **MinIO AIStor Free S3 Object Lock** with least-privilege IAM, formal incident response, and Python/HTML/CSS/JS operational reporting.

**Project Status:** Phase 5 Complete → Starting Phase 6 (Operational Automation — Python + HTML/CSS/JS Daily Health Report) | **Repository Governance:** Protected `main` branch with 4-job CI quality gate (`Gitleaks`, Runbook Structural Guardrail, `markdownlint-cli2`, offline `lychee`).

## Proof of Operational Readiness

| Metric | Verified Result | Evidence |
| --- | --- | --- |
| **Ransomware Immutability (`Fire Drill 1`)** | Blocked (`Operation not permitted` + S3 `COMPLIANCE` Lock) | [Phase 4 Evidence](docs/evidence.md#48-fire-drill-1-dual-layer-immutability-tamper-proof-0s-blocked) |
| **Granular AD Restore (`Fire Drill 2`)** | `3 min 30 sec` RTO (`j.silva` + `GRP_Finance` from VSS `ntds.dit`) | [Phase 4 Evidence](docs/evidence.md#43-fire-drill-2-timed-granular-active-directory-restore-jsilva--3-min-30-sec) |
| **Linux File-Level Recovery (`Fire Drill 3`)** | `3 min 20 sec` RTO (`16` items, `4/4` SHA-256 `OK`, SQLite + Nginx verified) | [Phase 4 Evidence](docs/evidence.md#45-fire-drill-3-timed-linux-file-level-recovery-srvappdata--3-min-20-sec) |
| **Controlled Failure RCA (`Phase 5`)** | `3/3` Resolved (`VSS`, `ufw` Transport, `>80%` Repo Capacity) + L2 Escalation | [INC-001](incidents/INC-001.md) \| [INC-002](incidents/INC-002.md) \| [INC-003](incidents/INC-003.md) |
| **Read-Only Telemetry & Live CI (`Phase 6`)** | `VEEAM01\veeam_viewer` (`403` RBAC verified) + Live Zero-CDN Dashboard (`84.6%` S3 Amber Alert) | [Live Dashboard](https://hpereira-74.github.io/enterprise-backup-ops-homelab/) \| [Phase 6 Evidence](docs/evidence.md#63-standalone-interactive-health-dashboard-github-pages) |

| Dual-Layer Immutability Blocked | Granular AD User Recovery (`3m 30s`) |
| :---: | :---: |
| ![Fire Drill 1 XFS chattr +i tamper blocked on REPO01](assets/screenshots/phase-4-dr-drills/p4-08a-repo01-xfs-immutability-blocked.png) | ![Fire Drill 2 Veeam Explorer for Active Directory granular restore](assets/screenshots/phase-4-dr-drills/p4-03a-dc01-ad-explorer-restore.png) |
| *`sudo rm -rf` blocked by Linux kernel `i` flags on `/backups` (+ S3 Object Lock)* | *Deleted AD user `j.silva` restored online with `0` errors from VSS `ntds.dit`* |

| Linux FLR + SHA-256 & SQLite Proof (`3m 20s`) | Cross-Layer Incident RCA (`INC-002`) |
| :---: | :---: |
| ![Fire Drill 3 LINUX01 SHA-256 SQLite and Nginx verification](assets/screenshots/phase-4-dr-drills/p4-05b-linux01-sha256-verify.png) | ![INC-002 LINUX01 ss ufw Test-NetConnection and Veeam log RCA](assets/screenshots/phase-5-incidents/p5-05-inc002-linux01-network-rca.png) |
| *`4/4 OK` SHA-256, SQLite `ok`, Nginx `200 OK` & `2750` setgid preserved* | *Correlating `ss -tulpn`, `ufw`, `Test-NetConnection` & `/var/log/veeam/`* |

See all **45 curated verification captures** across Phases 1–6 in [Verification Evidence Gallery](docs/evidence.md).

## Architecture Topology (3-2-1-1-0)

```mermaid
flowchart LR
  subgraph PROD["Production Workloads (192.168.74.0/24)"]
    DC01["DC01 (.10)<br/>Win2025 AD DS / DNS<br/>VSS + CBT Agent"]
    LIN01["LINUX01 (.40)<br/>Ubuntu 26.04 Nginx + SQLite<br/>veeamblksnap Agent"]
  end

  subgraph MGMT["Isolated Management Plane (WORKGROUP)"]
    VBR["VEEAM01 (.20)<br/>Veeam B&R v13.1.2.57<br/>3-Tier RBAC + TOTP MFA + Four-Eyes"]
  end

  subgraph REPO["Hardened Storage Plane — REPO01 (.30, SSH Permanently Disabled)"]
    XFS["Tier 1: REPO01-Hardened-XFS<br/>/backups (50 GB XFS Reflink)<br/>7-Day chattr +i Immutability"]
    S3["Tier 2: REPO01-MinIO-S3-Immutable<br/>/mnt/minio (30 GB MinIO AIStor)<br/>HTTPS TLS + 7-Day COMPLIANCE Lock"]
  end

  VBR -. "Control / Orchestration<br/>(TCP 6160 / 6162 / 10006)" .-> DC01
  VBR -. "Control / Orchestration<br/>(TCP 6160 / 6162 / 10006)" .-> LIN01
  DC01 -- "App-Aware VSS Backup<br/>(TCP 6162 / 2500-3300)" --> XFS
  LIN01 -- "Block Snapshot Backup<br/>(TCP 6162 / 2500-3300)" --> XFS
  XFS -- "Immediate Offsite Copy<br/>(HTTPS 9000, Least-Privilege IAM)" --> S3
  ```

## Security & 3-2-1-1-0 Implementation

- **3 Copies / 2 Media Types:** Live workloads (`DC01`, `LINUX01`) + Primary block repository (`REPO01` 50 GB XFS `reflink=1, crc=1`) + Secondary object tier (`MinIO AIStor Free` 30 GB S3).
- **1 Isolated Logical Tier & 1 Immutable Copy:** 7-day Linux immutability (`veeamimmurepo` / `chattr +i`) on `/backups` plus S3 Object Lock on bucket `veeam-s3-copy` over TLS 1.2 (4096-bit SAN cert). *(Lab vs. Production Note: MinIO S3 is co-located on a separate virtual disk on `REPO01` to stay within the 16 GB host RAM cap; enterprise production isolates the S3 tier in a separate fault domain or cloud region.)*
- **Zero-Trust Backup Plane:** `VEEAM01` runs in an isolated `WORKGROUP` with built-in Administrator (`SID -500`) disabled, default local `Administrators` removed from Veeam, 4-tier named RBAC (`veeamadmin`, `veeam_operator`, `veeam_sec_officer`, and Four-Eyes-approved read-only Service Account `veeam_viewer` for REST API `1.3-rev1` telemetry), global Microsoft Authenticator TOTP MFA, and 7-day **Four-Eyes Authorization**. `REPO01` has `veeamrepo` revoked from `sudo`, UFW `22/tcp` removed, both `ssh.socket` and `ssh.service` permanently disabled, and MinIO Web Console bound strictly to `127.0.0.1:9001`.
- **Least-Privilege S3 IAM:** Dedicated `svc_minio_veeam` service account scoped strictly to `veeam-s3-copy` and `veeam-s3-copy/*` (bucket creation, deletion, and admin APIs explicitly denied).
- **0 Unverified Errors:** Proven via timed recovery fire drills—`0s` immutability tamper block (`Fire Drill 1`), `3 min 30 sec` Granular AD Restore (`j.silva` + `GRP_Finance`, `Fire Drill 2`), and `3 min 20 sec` Linux File-Level Recovery (`/srv/appdata` verified `4/4 OK` against an external read-only SHA-256 baseline manifest, `Fire Drill 3`).

## Lab Inventory & Resource Engineering

All four VMs run on a dedicated NVMe hypervisor host (**Laptop 2:** Ryzen 7 5825U, `13.84 GB` usable RAM, 1 TB NVMe under `C:\VMWARE\VM\`), while **Laptop 1** (`D:\Projects\enterprise-backup-ops-homelab`) serves as the Git/documentation workstation. Concurrent execution is strictly isolated into **Track A** (Windows/AD, `~10.06 GB`), **Track B** (Linux/FLR, `~9.06 GB`), and **Track C** (Storage/S3, `~7.56 GB`) so host RAM never saturates.

| Hostname | Static IP | Operating System | Role / Security Zone | vCPU / RAM | Storage Layout (Thin) |
| --- | --- | --- | --- | --- | --- |
| `DC01` | `192.168.74.10` | Windows Server 2025 Datacenter Eval (24H2) | Forest Root DC + AD-Integrated DNS (`lab.internal`) | 1 vCPU / 2.5 GB | 60 GB OS |
| `VEEAM01` | `192.168.74.20` | Windows Server 2025 Standard Eval | Veeam B&R `v13.1.2.57` (`WORKGROUP`, MFA + Four-Eyes) | 2 vCPU / 6.06 GB | 100 GB OS + 80 GB `D:` (`VeeamData`) |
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
| **Phase 4** | Active/Incremental/Synthetic Full chains, S3 Backup Copy, Veeam MFA/RBAC/Four-Eyes, Timed Fire Drills 1–3 (Immutability, AD & Linux Restore) | Complete |
| **Phase 5** | Controlled failures (Windows `VSS` disabled, Linux `ufw` transport block, `>80%` Repo Capacity), log triage, formal Incident Reports ([INC-001](incidents/INC-001.md) \| [INC-002](incidents/INC-002.md) \| [INC-003](incidents/INC-003.md)) | Complete |
| **Phase 6** | Operational automation: zero-dependency Python REST API collector (`VEEAM01\veeam_viewer`), sanitized JSON snapshot, standalone HTML/CSS/JS [Live Dashboard](https://hpereira-74.github.io/enterprise-backup-ops-homelab/), `Ruff` lint & GitHub Pages CI | Complete |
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

### 5. Automated Read-Only Health Dashboard (Live on GitHub Pages)

Interact with the live deployment at [hpereira-74.github.io/enterprise-backup-ops-homelab](https://hpereira-74.github.io/enterprise-backup-ops-homelab/) — generated deterministically by `automation/backup_health_report.py` from sanitized `VEEAM01\veeam_viewer` (`1.3-rev1`) telemetry with zero SSH access to `REPO01`.

![Live GitHub Pages interactive backup health dashboard showing KPI cards and 84.6 percent MinIO S3 capacity warning](assets/screenshots/phase-6-automation/p6-03a-dashboard-kpis-repos.png)

## Documentation & Ops-as-Code Structure

- [Operational Runbook, Change Control & DR Plan](docs/runbook.md) — End-to-end architecture, `CHG-001`–`CHG-010` log, measured RPO/RTO matrix, backup telemetry, and troubleshooting log.
- [Infrastructure Config & Snapshot Reference](docs/config-reference.md) — Exact paths, UUID mounts, systemd units, UFW rules, REST API (`1.3-rev1`) baseline, SHA-256 hashes, and VMware cold snapshot catalog.
- [Verification Evidence Gallery](docs/evidence.md) — 45 curated screenshots across Phases 1–6 with per-capture technical verification notes.
- [Formal Incident Reports](incidents/INC-001.md) — Root-cause analysis, log correlation, and L2 escalation criteria ([INC-001](incidents/INC-001.md) | [INC-002](incidents/INC-002.md) | [INC-003](incidents/INC-003.md)).
- [Operational Automation (`automation/`)](automation/backup_health_report.py) — Zero-dependency Python 3 REST API collector (`--live` / `--input`), sanitized telemetry snapshot (`automation/sample_telemetry.json`), and standalone zero-CDN HTML/CSS/JS report published live via [GitHub Pages](https://hpereira-74.github.io/enterprise-backup-ops-homelab/).
- **CI/CD Quality & Publishing Gates:** Every Pull Request into `main` runs `.github/workflows/ci-quality-gate.yml` (`Gitleaks`, Runbook Structural Guardrails, `markdownlint-cli2`, offline `lychee`) alongside `.github/workflows/health-report-pages.yml` (`Ruff` linting, offline HTML smoke test, and automated GitHub Pages deployment on merge).
