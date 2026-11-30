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

## Upcoming Evidence Sections (Phases 4–7)

Evidence sections for **Phase 4** (Backup Chains, MFA/RBAC/Four-Eyes, Timed Immutability/AD/Linux Fire Drills), **Phase 5** (Controlled Failures `INC-001`–`INC-003`), **Phase 6** (`backup_health_report.py` + `daily_backup_report.html`), and **Phase 7** (Bonus Kasten K10 / Storage Telemetry) will be appended as each phase PR merges.
