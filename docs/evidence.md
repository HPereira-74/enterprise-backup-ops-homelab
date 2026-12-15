# Verification Evidence Gallery

Curated operational proof across completed lab phases. Each capture pairs an engineering control with its live verification output.

**Navigation:** [Project Overview](../README.md) | [Operational Runbook](runbook.md) | [Infrastructure Config Reference](config-reference.md)

## Phase 1: Mission-Critical Windows Workload (`DC01`)

<details>
<summary>Expand Phase 1 Evidence (4 Captures — AD DS, Forward/Reverse DNS, OU & Identity Separation)</summary>

### 1.1 AD-Integrated Forward & Reverse DNS Zones

- **Verification Goal:** Confirm `lab.internal` forward resolution, `74.168.192.in-addr.arpa` reverse lookup zone, and static A/PTR records across `DC01`, `VEEAM01`, `REPO01`, and `LINUX01`.
- **Why It Matters:** Backup agents, Kerberos/VSS application-aware processing, and TLS SAN certificates depend on deterministic forward and reverse name resolution.

![DC01 AD-integrated Reverse DNS zone and static A/PTR records](../assets/screenshots/phase-1-dc01/p1-01-dc01-dns-reverse-zone.png)

### 1.2 Structured `LabCorp` OU Hierarchy

- **Verification Goal:** Confirm organizational separation of `Users`, `Groups`, and `ServiceAccounts` under `OU=LabCorp,DC=lab,DC=internal`.

![PowerShell Get-ADOrganizationalUnit confirming LabCorp OU hierarchy](../assets/screenshots/phase-1-dc01/p1-02-dc01-labcorp-ous.png)

### 1.3 Dedicated Backup Service Account (`svc_veeam_backup`)

- **Verification Goal:** Confirm isolated service identity provisioned for Application-Aware (VSS) Windows backups rather than reusing interactive Domain Admin credentials.

![Active Directory verification of dedicated svc_veeam_backup service account](../assets/screenshots/phase-1-dc01/p1-03-dc01-backup-svc-account.png)

### 1.4 Security Group Baseline (`GRP_Finance`, `GRP_IT_Ops`)

- **Verification Goal:** Establish pre-drill AD group membership baseline (`j.silva` in `GRP_Finance`) for Phase 4 Granular AD Object Recovery validation.

![Active Directory security groups GRP_Finance and GRP_IT_Ops membership baseline](../assets/screenshots/phase-1-dc01/p1-04-dc01-security-groups.png)

</details>

## Phase 2: Zero-Trust Backup Plane & Dual-Tier Immutable Repositories (`REPO01` + `VEEAM01`)

<details open>
<summary>Expand Phase 2 Evidence (10 Captures — Hardened XFS, Event 7009 RCA, MinIO S3 IAM & SSH Lockdown)</summary>

### 2.1 `REPO01` Initial XFS Fast Clone, UFW & NTP Baseline

- **Verification Goal:** Confirm `/backups` formatted with XFS (`bsize=4096`, `reflink=1`, `crc=1`), `veeamrepo` strict `700` ownership, subnet-scoped UFW rules, and synchronized NTP clock.

![REPO01 XFS reflink formatting, permissions, UFW rules, and NTP synchronization check](../assets/screenshots/phase-2-backup-plane/p2-01-repo01-xfs-ufw-ntp.png)

### 2.2 `VEEAM01` Zero-Trust Workgroup Isolation

- **Verification Goal:** Confirm `VEEAM01` runs as `veeamadmin` in an isolated `WORKGROUP` (`PartOfDomain: False`) on static `192.168.74.20` with verified DNS and outbound TLS connectivity.
- **Why It Matters:** Separating the backup management plane from Active Directory prevents a compromised Domain Admin identity from logging into the Veeam server to wipe restore points.

![VEEAM01 Workgroup isolation, static IPv4 config, outbound TLS, and timezone alignment](../assets/screenshots/phase-2-backup-plane/p2-02-veeam01-workgroup-isolation.png)

### 2.3 Real Incident RCA: `VEEAM01` Boot Service Timeouts (Event ID `7009`)

- **Verification Goal:** Capture Windows System Event Log evidence of `Event ID 7009` (30,000 ms SCM timeout), `7000`, and cascading `7001` failures caused by 15 unused Veeam v13 platform plugins competing for HDD I/O and RAM at boot.

![Windows System Event Log proving Event ID 7009 timeout cascade across Veeam services](../assets/screenshots/phase-2-backup-plane/p2-03-veeam01-event7009-rca.png)

### 2.4 Remediation Proof: Tuned Services & Healthy Console Port

- **Verification Goal:** Confirm zero stopped Automatic `PostgreSQL`/`Veeam*` services and active `localhost:9392` after setting 15 unused plugins to Manual and raising `ServicesPipeTimeout` to `180000` ms.

![Post-tuning verification showing all Automatic Veeam and PostgreSQL services running and port 9392 open](../assets/screenshots/phase-2-backup-plane/p2-04-veeam01-services-tuned.png)

### 2.5 Dual Dedicated XFS Volumes & Persistent UUID `/etc/fstab`

- **Verification Goal:** Confirm `/dev/sdb1` (`/backups`, 50 GB) and `/dev/sdc1` (`/mnt/minio`, 30 GB `MINIO_DATA`) both run XFS (`bsize=4096`, `crc=1`, `reflink=1`) mounted persistently via UUID (`defaults,noatime`).

![REPO01 dual XFS volumes /backups and /mnt/minio with persistent UUID fstab entries](../assets/screenshots/phase-2-backup-plane/p2-05-repo01-dual-xfs-fstab.png)

### 2.6 Least-Privilege MinIO S3 IAM Enforcement

- **Verification Goal:** Prove `svc_minio_veeam` is strictly confined to `veeam-s3-copy` and `veeam-s3-copy/*` by capturing Veeam v13 receiving `Code: AccessDenied` when attempting unauthorized bucket auto-provisioning.

![Veeam receiving AccessDenied when attempting unauthorized bucket creation on MinIO S3](../assets/screenshots/phase-2-backup-plane/p2-06-minio-s3-iam-denied.png)

### 2.7 Registered 3-2-1-1-0 Backup Repositories (Veeam v13)

- **Verification Goal:** Confirm all three repositories active in the Veeam console: `Default Backup Repository` (`D:\Backup`), `REPO01-Hardened-XFS` (7-day immutability), and `REPO01-MinIO-S3-Immutable` (7-day Object Lock).

![Veeam Console showing Default, REPO01-Hardened-XFS, and REPO01-MinIO-S3-Immutable repositories](../assets/screenshots/phase-2-backup-plane/p2-07-veeam-3-2-1-1-0-repos.png)

### 2.8 Final Hardening Lock: Zero SSH Exposure on `REPO01`

- **Verification Goal:** Confirm both `ssh.socket` and `ssh.service` (Ubuntu 24.04 socket-activation hardening) are `inactive` and `disabled`, with `ss -tulpn` showing only `:6160`, `:6162`, and `:9000` listening.

![REPO01 ssh.socket and ssh.service disabled with only Veeam and MinIO ports listening](../assets/screenshots/phase-2-backup-plane/p2-08-repo01-ssh-disabled-ports.png)

### 2.9 Cross-Host Post-Lockdown Port Matrix (`VEEAM01` -> `REPO01`)

- **Verification Goal:** Confirm from `192.168.74.20` via `Test-NetConnection` that TCP `22` returns `False` while required data/management ports (`6160`, `6162`, `9000`) return `True`.

![VEEAM01 Test-NetConnection proving port 22 blocked and ports 6160, 6162, and 9000 reachable](../assets/screenshots/phase-2-backup-plane/p2-09-veeam01-post-lock-ports.png)

### 2.10 Post-Lockdown Repository Resynchronization

- **Verification Goal:** Prove Veeam maintains full repository health and immutability metadata synchronization across all three repositories with SSH and `sudo` permanently removed from `REPO01`.

![Post-lockdown Veeam Configuration Database Resynchronize Success across all repositories](../assets/screenshots/phase-2-backup-plane/p2-10-veeam-post-lock-rescan.png)

</details>

## Phase 3: Linux Production Workload & Agent Deployment (`LINUX01`)

<details>
<summary>Expand Phase 3 Evidence (4 Captures — OS Hardening, Nginx/SQLite Workload, DKMS blksnap & Veeam Console)</summary>

### 3.1 `LINUX01` Base OS, Swap Right-Sizing & UFW Baseline

- **Verification Goal:** Confirm Ubuntu `26.04.1 LTS` (`7.0.0-44-generic`), static `192.168.74.40/24`, right-sized `1.0 GiB` `/swap.img` (`/` at 25%), NTP sync (`Europe/Lisbon`), and subnet-scoped UFW.

![LINUX01 Ubuntu 26.04.1 LTS baseline IP, disk, swap, NTP, and UFW verification](../assets/screenshots/phase-3-linux01/p3-01-linux01-os-ufw-baseline.png)

### 3.2 Production Workload & Independent SHA-256 Baseline

- **Verification Goal:** Confirm `nginx/1.28.3` serving `HTTP/1.1 200 OK` on `80/tcp`, `/srv/appdata` tree, SQLite `PRAGMA integrity_check` (`ok`, 4 rows), `4/4 OK` checksums, and healthy RAM headroom at `1.5 GB`.

![LINUX01 Nginx HTTP 200 OK, SQLite integrity check, and 4/4 SHA-256 baseline verification](../assets/screenshots/phase-3-linux01/p3-02-linux01-nginx-sqlite-sha256.png)

### 3.3 Veeam Agent for Linux (`v13.1.2.11`) & Live `blksnap` Kernel Modules

- **Verification Goal:** Confirm `veeamconfig --version` (`v13.1.2.11`), DKMS `blksnap/13.1.2.11` built for `7.0.0-44-generic`, live `veeamblksnap`/`bdevfilter` kernel modules, active `veeam*` units on `:6160/:6162`, and `sysadmin:www-data` setgid permissions.

![LINUX01 Veeam Agent v13.1.2.11, DKMS blksnap kernel modules, active units, and SHA-256 manifest](../assets/screenshots/phase-3-linux01/p3-03-linux01-agent-blksnap.png)

### 3.4 Central Protection Group Verification (`PG-Linux-Production`)

- **Verification Goal:** Confirm `linux01.lab.internal` (`192.168.74.40`) managed centrally in `VEEAM01` under `PG-Linux-Production` with status `Online` and `Backup agent: Installed`.

![Veeam Console PG-Linux-Production showing linux01.lab.internal Online and agent Installed](../assets/screenshots/phase-3-linux01/p3-04-veeam01-pg-linux-online.png)

</details>

## Phase 4: Backup Operations, IAM Hardening & Timed DR Fire Drills

<details>
<summary>Expand Phase 4 Evidence (13 Captures — DC01 VSS, AD Restore, LINUX01 FLR, MinIO S3 Copy, IAM/MFA & Dual Immutability)</summary>

### 4.1 `DC01` Protection Group & Windows Agent Onboarding (`PG-Windows-DC`)

- **Verification Goal:** Confirm `dc01.lab.internal` (`192.168.74.10`) is `Online` inside `PG-Windows-DC` with Veeam Agent for Microsoft Windows `v13.1.2.812` installed on Windows Server 2025 (24H2, 64-bit) following scoped firewall rules and `VeeamDeploySvc` Delayed Auto-Start remediation.

![PG-Windows-DC inventory showing dc01.lab.internal Online with Veeam Agent v13.1.2.812 installed on Windows Server 2025](../assets/screenshots/phase-4-dr-drills/p4-01-dc01-pg-agent-online.png)

### 4.2 Windows Domain Controller VSS & CBT Incremental Chain (`Backup-Win-DC01`)

- **Verification Goal:** Confirm `Backup-Win-DC01` completed with `Success` (`0` warnings/errors) to `REPO01-Hardened-XFS`, proving Application-Aware VSS snapshot creation, `VeeamVolumeCT` `[CBT]` read (`6.8 GB` of `58.3 GB` on `C:`, `2.2 GB` transferred / `3.4x` in `04:27`), NTDS transaction log truncation, and zero corrupted blocks.

![Backup-Win-DC01 CBT Incremental session showing VSS snapshot creation, CBT read, NTDS log truncation, and zero errors](../assets/screenshots/phase-4-dr-drills/p4-02-dc01-backup-chain-vss.png)

### 4.3 Fire Drill 2: Timed Granular Active Directory Restore (`j.silva` — `3 min 30 sec`)

- **Verification Goal:** Prove zero-downtime granular AD recovery from VSS-consistent `ntds.dit` via Veeam Explorer for Active Directory after `Remove-ADUser -Identity j.silva`, verifying full restoration of `Joao Silva` (`Enabled: True`, `j.silva@lab.internal`) and `GRP_Finance` membership in `3 min 30 sec`.

![Veeam Explorer for Microsoft Active Directory restore summary confirming 1 object restored for Joao Silva](../assets/screenshots/phase-4-dr-drills/p4-03a-dc01-ad-explorer-restore.png)

![DC01 PowerShell forensic audit showing pre-deletion baseline, ADIdentityNotFoundException, and post-restore j.silva and GRP_Finance verification](../assets/screenshots/phase-4-dr-drills/p4-03b-dc01-ad-powershell-verify.png)

### 4.4 Linux Block-Level Snapshot & CBT Incremental Chain (`Backup-Lin-LINUX01`)

- **Verification Goal:** Confirm `Backup-Lin-LINUX01` executed via `veeamblksnap`/`bdevfilter` to `REPO01-Hardened-XFS` with `Success` (`0` warnings/errors), reading only `64 MB` from `/dev/sda` in `0:00:01` (`104.6 MB/s`, `15.3 MB` transferred / `4.2x` reduction) with zero corrupted blocks.

![Backup-Lin-LINUX01 CBT Incremental session showing 64 MB sda delta read in 1 second with 4.2x data reduction](../assets/screenshots/phase-4-dr-drills/p4-04-linux01-backup-chain.png)

### 4.5 Fire Drill 3: Timed Linux File-Level Recovery (`/srv/appdata` — `3 min 20 sec`)

- **Verification Goal:** Prove granular Linux FLR after `rm -rf /srv/appdata`, confirming `16` items (`16.7 KB`, `0` errors) restored to `linux01.lab.internal`, `4/4 OK` SHA-256 baseline verification, SQLite `PRAGMA integrity_check` (`ok`, `4` rows), Nginx `HTTP/1.1 200 OK`, and preserved `2750 sysadmin:www-data` setgid permissions in `3 min 20 sec`.

![Veeam File-Level Recovery dialog confirming 16 items restored to linux01.lab.internal with zero errors](../assets/screenshots/phase-4-dr-drills/p4-05a-linux01-flr-restore.png)

![LINUX01 terminal verifying 4/4 OK SHA-256 baseline, SQLite integrity check, Nginx HTTP 200 OK, and 2750 sysadmin:www-data permissions](../assets/screenshots/phase-4-dr-drills/p4-05b-linux01-sha256-verify.png)

### 4.6 Offsite Immutable S3 Backup Copy (`Copy-Offsite-MinIO-S3`)

- **Verification Goal:** Confirm 3-2-1-1-0 offsite replication of both `Backup-Win-DC01` (`14.5 GB` in `31:59`) and `Backup-Lin-LINUX01` (`2.7 GB` in `16:43`; `30.0 GB` read -> `17.2 GB` transferred / `1.7x`) to `REPO01-MinIO-S3-Immutable`, with `Versioning: Enabled`, `Anonymous: Disabled`, `31,677` objects (`18 GiB`) under `veeam-s3-copy/Veeam/Backup/veam-backups`, and `11 GB` free on `/mnt/minio` (`64%` used).

![Copy-Offsite-MinIO-S3 immediate backup copy session showing Success for both Backup-Win-DC01 and Backup-Lin-LINUX01](../assets/screenshots/phase-4-dr-drills/p4-06a-s3-backup-copy-success.png)

![REPO01 local console mc stat, mc du showing 31677 objects totaling 18 GiB, and df -hT confirming 64 percent usage on /mnt/minio](../assets/screenshots/phase-4-dr-drills/p4-06b-minio-s3-objects-verify.png)

### 4.7 Control-Plane IAM Hardening: 3-Tier Named RBAC, TOTP MFA & Four-Eyes (`VEEAM01`)

- **Verification Goal:** Confirm removal of the default local `Administrators` security group, enforcement of 3 named local accounts (`veeam_operator` Backup Operator, `veeam_sec_officer` Security Administrator, `veeamadmin` Backup Administrator with Microsoft Authenticator TOTP MFA), and enabled 7-day Four-Eyes Authorization.

![VEEAM01 Users and Roles Security tab showing three individual named RBAC accounts with default Administrators group removed](../assets/screenshots/phase-4-dr-drills/p4-07a-veeam-iam-rbac-mfa.png)

![VEEAM01 Users and Roles Authorization tab confirming 7-day Four-Eyes Authorization enabled for sensitive operations](../assets/screenshots/phase-4-dr-drills/p4-07b-veeam-foureyes-enabled.png)

### 4.8 Fire Drill 1: Dual-Layer Immutability Tamper Proof (`0s` Blocked)

- **Verification Goal:** Prove ransomware deletion resistance across both immutable tiers on `REPO01`'s local console: Linux `lsattr` confirming `i` flags on all 4 `.vbk`/`.vib` files with `sudo rm -rf` blocked (`Operation not permitted`) while the `15G` `.vbk` survives intact, and `mc retention info` confirming active `COMPLIANCE`-mode S3 Object Lock on `veam-backups`.

![REPO01 local console showing lsattr immutable i flags, sudo rm -rf returning Operation not permitted, and intact 15G vbk file](../assets/screenshots/phase-4-dr-drills/p4-08a-repo01-xfs-immutability-blocked.png)

![REPO01 local console mc retention info confirming active COMPLIANCE-mode S3 Object Lock on BackupInfo and CloudStg data blocks](../assets/screenshots/phase-4-dr-drills/p4-08b-minio-s3-objectlock-proof.png)

</details>

## Phase 5: Controlled Failure, Log Analysis & Formal Incident Reports

<details open>
<summary>Expand Phase 5 Evidence (9 Captures — INC-001 Windows VSS, INC-002 Linux Firewall & INC-003 Capacity Threshold)</summary>

### 5.1 INC-001: Windows VSS Job Failure (`Backup-Win-DC01`)

- **Verification Goal:** Confirm Application-Aware Processing (`Require successful processing`) aborts cleanly after 3 retries (`Code:0x80042302`) when `VSS` is disabled on `DC01`, preventing an unsafe crash-consistent `ntds.dit` snapshot.

![INC-001 Veeam VSS Failure](../assets/screenshots/phase-5-incidents/p5-01-inc001-veeam-vss-failed.png)

### 5.2 INC-001: Cross-Layer Forensic Correlation (`DC01` Event Viewer + Agent Log)

- **Verification Goal:** Link `VSS` (`Stopped`/`Disabled`) to `System` Event ID `7040` (`12:52:42 PM`), `Application` Event IDs `8193`/`13` (`hr = 0x80070422`), and `C:\ProgramData\Veeam\Endpoint\Backup-Win-DC01\Job.Backup.log` lines `7265`–`7268` (`0x80042302`).

![INC-001 DC01 Event Viewer and Log RCA](../assets/screenshots/phase-5-incidents/p5-02-inc001-dc01-eventviewer-rca.png)

### 5.3 INC-001: Verified Recovery After VSS & `KB4482` Remediation

- **Verification Goal:** Confirm `Backup-Win-DC01` completes with `Success` (`0` warnings/errors, `04:27`, `220 MB/s`, `524.7 MB` transferred at `6.3x`) after restoring `VSS` to `Manual`/Running and clearing the organic `KB4482` time-shift lock on `REPO01`.

![INC-001 Backup-Win-DC01 Recovered](../assets/screenshots/phase-5-incidents/p5-03-inc001-veeam-vss-recovered.png)

### 5.4 INC-002: Linux Transport Firewall Failure (`Backup-Lin-LINUX01`)

- **Verification Goal:** Confirm `Backup-Lin-LINUX01` creates the local `veeamblksnap` snapshot cleanly but terminates with `Failed to connect to the endpoint [192.168.74.30:2500]. Connection timed out` when `ufw` drops Veeam transport and data-mover traffic.

![INC-002 Veeam Linux Firewall Failure](../assets/screenshots/phase-5-incidents/p5-04-inc002-veeam-firewall-failed.png)

### 5.5 INC-002: Linux Socket, Firewall, Probe & Agent Log RCA

- **Verification Goal:** Prove local daemons remain healthy (`ss -tulpn` `:6160`/`:6162` listening) while top-priority `ufw` rules `[1]`–`[5]` drop packets (`Test-NetConnection` `6160=True`, `6162=False`), matching `system:110 ( Connection timed out )` in `/var/log/veeam/`.

![INC-002 LINUX01 Network and Log RCA](../assets/screenshots/phase-5-incidents/p5-05-inc002-linux01-network-rca.png)

### 5.6 INC-002: Verified Linux Backup Recovery (`Backup-Lin-LINUX01`)

- **Verification Goal:** Confirm `Backup-Lin-LINUX01` returns to `Success` (`0` warnings/errors, `02:37`, `5 GB` processed, `79 MB` read, `16 MB` transferred at `4.9x`) after deleting the temporary `INC-002` UFW rules.

![INC-002 Backup-Lin-LINUX01 Recovered](../assets/screenshots/phase-5-incidents/p5-06-inc002-veeam-recovered.png)

### 5.7 INC-003: Repository Capacity Threshold Breach Above 80% (`REPO01`)

- **Verification Goal:** Confirm `fallocate -l 16G` via `REPO01` local console pushes `/dev/sdb1` (`/backups`) to `85%` (`7.8G` avail), and Veeam Console rescan detects `7.7 GB` free of `49.9 GB` (`15.4%` free, breaching the `20%` warning threshold) while `Used Space` (`25.2 GB`) exposes unmanaged disk consumption.

![INC-003 REPO01 df 85 Percent](../assets/screenshots/phase-5-incidents/p5-07a-inc003-repo01-df-85pct.png)

![INC-003 Veeam Low Free Space](../assets/screenshots/phase-5-incidents/p5-07b-inc003-veeam-low-space.png)

### 5.8 INC-003: Safe Cleanup & Repository Capacity Recovery

- **Verification Goal:** Confirm `REPO01-Hardened-XFS` recovers to `23.7 GB` free of `49.9 GB` (`52.5%` used) with a clean `Configuration Database Resynchronize` (`Status: Success`, immutability settings synchronized) after removing `/backups/.inc003_captest`.

![INC-003 Repository Capacity Recovered](../assets/screenshots/phase-5-incidents/p5-08-inc003-repo01-capacity-recovered.png)

</details>

## Phase 6: Operational Automation — Python Collector, Dashboard & GitHub Pages CI

<details open>
<summary>Expand Phase 6 Evidence (5 Captures — Read-Only REST RBAC 403, Live/Offline Collector Parity, Live Dashboard & Pages CI)</summary>

### 6.1 Least-Privilege REST API Identity & Negative RBAC Proof (`VEEAM01\veeam_viewer`)

- **Verification Goal:** Confirm `VEEAM01\veeam_viewer` is enrolled as a Four-Eyes-approved **Veeam Backup Viewer** Service Account alongside MFA-protected human admins, and prove read-only enforcement via `POST /api/v1/jobs/{id}/stop` returning `HTTP 403 (Forbidden)`.
- **Why It Matters:** Decoupling telemetry onto a non-interactive read-only API identity preserves TOTP MFA on `veeamadmin`, keeps SSH permanently disabled on `REPO01`, and guarantees zero blast radius if monitoring credentials are exposed.

![Veeam Users and Roles showing veeam_viewer Service Account and HTTP 403 Forbidden negative RBAC test](../assets/screenshots/phase-6-automation/p6-01-veeam01-rest-api-rbac-403.png)

### 6.2 Python Dual-Mode Telemetry Collector & Sanitization Check (`--live` & `--input`)

- **Verification Goal:** Confirm zero-dependency `backup_health_report.py` authenticates to `VEEAM01:9419` (`1.3-rev1`) via `utf-8-sig` `.env`, exports sanitized `sample_telemetry.json` with zero `password|Bearer|token|secret` hits, and produces byte-identical `23,899`-byte HTML in both `--live` and offline `--input` modes.
- **Why It Matters:** Deterministic offline rendering from sanitized JSON lets GitHub Actions CI smoke-test and publish the live portfolio dashboard without requiring network exposure into the private homelab.

![PowerShell terminal verifying live Veeam REST collection, zero-secret sanitization check, and byte-identical offline HTML generation](../assets/screenshots/phase-6-automation/p6-02-python-live-collector-run.png)

### 6.3 Standalone Interactive Health Dashboard (GitHub Pages)

- **Verification Goal:** Confirm the live zero-CDN dashboard at `hpereira-74.github.io/enterprise-backup-ops-homelab/` surfaces `66.7%` job health (`2/3`), live amber `Warning · 84.6%` capacity breach on `REPO01-MinIO-S3-Immutable` (`4.6 / 29.9 GB` free), `52.5%` healthy headroom on `REPO01-Hardened-XFS`, `2/2` 7-day immutable tiers, and `18` restore points.
- **Why It Matters:** Mirrors enterprise monitoring planes (Rubrik Security Cloud / NetApp Active IQ) by uniting capacity threshold visibility, immutability governance, and alert triage in a single morning handover view.

![Live GitHub Pages interactive backup health dashboard showing KPI cards and 84.6 percent MinIO warning](../assets/screenshots/phase-6-automation/p6-03a-dashboard-kpis-repos.png)

### 6.4 Interactive Job Filtering, Restore Point Hygiene & Shift Handover Triage

- **Verification Goal:** Confirm working real-time search, status filter pills (`All`, `Success`, `Warning`, `Failed`), sortable columns, `18/18 Clean` malware-scanned restore points across `dc01.lab.internal` and `linux01.lab.internal`, and dynamic Morning Shift Handover notes linking `/mnt/minio` watch to `INC-001`–`INC-003`.
- **Why It Matters:** Translates raw API payloads into actionable L1 shift-handover instructions and direct escalation playbook references.

![Backup health dashboard showing interactive job filter table, 18 of 18 clean restore points, and morning shift handover triage notes](../assets/screenshots/phase-6-automation/p6-03b-dashboard-jobs-triage.png)

### 6.5 Automated Ruff Lint, Smoke Test & GitHub Pages CI Pipeline

- **Verification Goal:** Confirm `.github/workflows/health-report-pages.yml` passes both **Ruff Lint, Offline Smoke Test & Build** (`8s`) and **Deploy Interactive Dashboard to GitHub Pages** (`10s`, `25s` total) on `main`, publishing the live `github.io` endpoint automatically.
- **Why It Matters:** Demonstrates ops-as-code discipline with automated Python linting, HTML output validation, least-privilege workflow permissions, and gated `main`-only production publishing.

![GitHub Actions health-report-pages.yml green workflow graph deploying interactive backup report to GitHub Pages](../assets/screenshots/phase-6-automation/p6-04-github-actions-ruff-pages-ci.png)

</details>

## Upcoming Evidence Sections (Phase 7 Bonus)

Optional **Phase 7** bonus evidence (`k3s` + PostgreSQL + Kasten K10 S3 DR & Prometheus/Grafana telemetry) will be appended if executed as a future expansion PR.
