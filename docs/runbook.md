# Enterprise Backup Operations, Incident Response & Automation Lab

> **Author:**
>
> Hugo Pereira
>
> **Target Role:** Junior Backup & Data Protection Sysadmin (Windows & Linux)
>
> **Project Status:** 🔵 In Progress (Phase 5 Complete → Phase 6: Operational Automation - Python + HTML/CSS/JS Daily Health Report)
>
> **Domain:** `lab.internal` (NetBIOS: `LAB`)
>
> **Start Date:** 2026-11-21
>
> **Last Updated:** 2026-12-10

## 1. Context, Objectives & Enterprise Alignment

This document serves as the **Operational Runbook, Architecture Reference, Change Control Log, and Disaster Recovery (DR) Plan** for an end-to-end backup and data protection homelab.

Rather than running isolated tool demos, this lab simulates real day-to-day **Backup Operations** across Windows and Linux infrastructure: configuring multi-tier retention chains, hardening backup targets against ransomware, executing timed granular recoveries, analyzing real failure logs, writing formal incident reports, and automating daily operational health reporting with **Python, HTML, CSS, and JavaScript**.

### Enterprise Platform Mapping

| Platform | Lab Implementation / Architectural Equivalent |
| ----- | ----- |
| **Veeam Backup & Replication** | Directly deployed  `VEEAM01` managing Windows & Linux Agent backups, VSS application-aware processing, and granular AD/file recovery. |
| **Rubrik** | API/script-driven operational reporting, immutable backup protection, and policy-based retention (SLA-style thinking). |
| **IBM Storage Protect (Spectrum Protect)** | Strict storage-pool tiering (primary disk repository + secondary S3 offsite copy), retention governance, and capacity planning. |
| **NetApp / Active IQ** | Proactive storage capacity/health telemetry, threshold alerting (warning above 80% utilization), and snapshot/recovery validation. |
| **Kasten K10** | Planned as **Post-Application Extension (Phase 7)** for cloud-native Kubernetes stateful DR. |

## 2. Capacity Planning & Hardware Constraints

Designing reliable infrastructure within tight physical limits is a core systems administration discipline. Following the 2026-12-02–2026-12-03 host migration (`CHG-007`), all four VMs run exclusively on a dedicated NVMe SSD hypervisor host (Laptop 2), eliminating the prior mechanical HDD I/O bottleneck while Laptop 1 remains the dedicated Git/documentation workstation and cold VM fallback.

### Physical Host Specifications (Laptop 2 — Locked Hypervisor Host)

* **Host Hardware:** Lenovo `82XM` — AMD Ryzen 7 5825U with Radeon Graphics (8 Cores / 16 Threads)
* **Hypervisor:** VMware Workstation *(Note: Because VMware Workstation does not expose ESXi/vCenter APIs for hypervisor-level backups, this lab uses centrally managed **Veeam Agents for Windows and Linux**—mirroring physical servers and cloud VMs in enterprise production.)*
* **Total Host RAM:** 16 GB installed / **13.84 GB usable** (~2.16 GB hardware-reserved by integrated AMD Radeon GPU; VMware reserved memory tuned to **9.5–10.0 GB** with light NVMe swap permitted)
* **Drive `C:` (NVMe SSD):** `WD PC SN5000S` 1 TB NVMe (`951.65 GB` volume, **621.85 GB free / 34.7% used** post-migration, `Healthy`) — **Dedicated lab storage:**
  * **VMs:** `C:\VMWARE\VM\` (one dedicated subfolder per VM)
  * **ISOs:** `C:\VMWARE\VM\VM ISOs\`
  * **Reports:** `C:\VMWARE\VM\Reports\`
* **Admin & Git Workstation (Laptop 1):** Hosts `D:\Projects\enterprise-backup-ops-homelab` (GitHub Desktop, VS Code, runbook, and screenshot archive) plus untouched cold VM folders under `D:\VMWARE\VM\` as migration fallback.

### Engineering & Performance Guardrails

1. **Disk Isolation & Self-Containment:** Every VMDK, `.vmx` config, and cold snapshot resides exclusively inside its dedicated VM folder under `C:\VMWARE\VM\` (all virtual CD/DVD ISO drives disconnected post-install).
2. **NVMe & Snapshot Hygiene:** Always use **Thin Provisioned** disks split into multiple files, exclude `C:\VMWARE\VM` in Windows Defender, and take **cold snapshots** (VM powered off) to avoid RAM state bloat.
3. **RAM Budgeting (Track Isolation on 13.84 GB Usable RAM):**
   * *Track A — Windows Backup & AD Restore Drills:* `DC01` (2.5 GB) + `VEEAM01` (6.06 GB / 6208 MB) + `REPO01` (1.5 GB) = **~10.06 GB RAM** (`LINUX01` powered off; close non-essential host apps; verified at 92.4% peak host RAM / 26.7% commit / 0 disk queue)
   * *Track B — Linux Backup & File Restore Drills:* `LINUX01` (1.5 GB) + `VEEAM01` (6.06 GB / 6208 MB) + `REPO01` (1.5 GB) = **~9.06 GB RAM** (`DC01` powered off)
   * *Track C — Offsite S3 Backup Copy & Immutability Drills:* `VEEAM01` (6.06 GB / 6208 MB) + `REPO01` (1.5 GB) = **~7.56 GB RAM** (`DC01` and `LINUX01` powered off)
   * *Full 4-VM Lab Online Simultaneously:* **~11.56 GB RAM** *(prohibited for extended runs on 13.84 GB usable RAM; always power off idle workload VMs between tracks)*

## 3. Network Architecture & VM Inventory

* **Primary Lab Network:** `VMnet8 (NAT)` - `192.168.74.0/24` *(outbound internet for updates/packages + stable static internal IPs)*

* **Isolated Network (Optional):** `VMnet1 (Host-Only)` - `192.168.166.0/24` *(reserved for optional air-gapped or isolated backup traffic tests)*

* **Gateway  `VMnet8`:** `192.168.74.2` *(verified via VMware Virtual Network Editor)*

* **Static IP Allocation:** `192.168.74.10` - `192.168.74.49` *(below VMware NAT DHCP pool `.128–.254` to guarantee zero IP collisions)*

* **Internal Domain:** `lab.internal` *(chosen over `.local` to prevent mDNS/Avahi DNS resolution conflicts on Ubuntu Linux nodes)*

* **Internal DNS Server:** `192.168.74.10` `DC01` with AD-integrated Forward  `lab.internal` and Reverse  `74.168.192.in-addr.arpa` zones plus upstream forwarders  `192.168.74.2`, `1.1.1.1`

### Core Weekend Lab Inventory (4 VMs)

| Hostname | Operating System | Role / Purpose | Folder in `C:\VMWARE\VM\` | Domain / Security Zone | vCPU | RAM | Disk (Thin) | Static IP | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `DC01` | Windows Server 2025 Datacenter Eval (24H2) | AD DS + DNS — Mission-critical Windows workload (VSS & AD recovery target) | `Windows Server VM` | `lab.internal` (DC) | 1 | 2.5 GB *(4 GB setup)* | 60 GB | `192.168.74.10` | ✅ |
| `VEEAM01` | Windows Server 2025 Standard Eval | Veeam Backup & Replication v13.1.2.57 Server (Central console, scheduler, Explorers) | `VEEAM01 VM` | **WORKGROUP** *(Isolated)* | 2 | 6.06 GB *(6208 MB)* | 100 GB OS *(60 GB C: + 40 GB unallocated)* + 80 GB D: *(VeeamData)* | `192.168.74.20` | ✅ |
| `REPO01` | Ubuntu 24.04 LTS Server | Hardened Linux Backup Repo (Immutable XFS) + MinIO AIStor Free S3 (Object Lock) | `REPO01 VM` | Standalone (Linux) | 2 | 1.5 GB | 20 GB OS + 50 GB XFS (`/backups`) + 30 GB XFS (`/mnt/minio`) | `192.168.74.30` | ✅ |
| `LINUX01` | Ubuntu 26.04.1 LTS Server | Linux App/Data Workload (Nginx + `/srv/appdata` SQLite, Protected by Veeam Agent for Linux) | `LINUX01 VM` | Standalone (Linux) | 1 | 1.5 GB | 20 GB | `192.168.74.40` | ✅ |

### Security & Access-Control Architecture

**Architectural Isolation & Dual-Tier Immutability**

* **Zero-Trust Backup Plane:** `VEEAM01` is intentionally kept in an isolated **WORKGROUP** (outside `lab.internal`) with unique local credentials so a compromised *Domain Admin* account cannot log into the backup server or delete restore points.
* **Workload vs. Repository Separation:** `LINUX01` is backed up to `REPO01`—never backing up a repository onto itself.
* **Dual-Tier Immutability (3-2-1-1-0):** Primary backups land on `REPO01`'s dedicated 50 GB XFS volume (`/backups`, `Fast Clone`, 7-day Linux immutability). Secondary copies target **MinIO AIStor Free** (single-node license, replacing the archived legacy MinIO CE) with **S3 Object Lock** on an isolated 30 GB XFS volume (`/dev/sdc1` → `/mnt/minio`), served over HTTPS (TLS 1.2) using a 4096-bit OpenSSL SAN certificate (`DNS:repo01.lab.internal`, `DNS:repo01`, `IP:192.168.74.30`) trusted in `VEEAM01`'s `Cert:\LocalMachine\Root` store.
* **Lab vs. Production Trade-off Note:** Co-locating MinIO S3 on `REPO01` (on a separate virtual disk) is a deliberate 16 GB host RAM optimization to avoid running a 5th VM. In enterprise production, the secondary S3 Object Lock tier always resides in a physically separate fault domain, datacenter, or cloud region (e.g., AWS S3, Wasabi, or dedicated offsite object storage).

**Implemented IAM & Access Controls (Phases 1 – 4)**

* **Active Directory Identity Separation (`DC01`):** Separated standard users, security groups (`GRP_Finance`, `GRP_IT_Ops`), and the dedicated backup service account (`LAB\svc_veeam_backup`, `PasswordNeverExpires`, `ChangePasswordAtLogon = $false`) into structured `LabCorp` OUs.
* **Privileged Account Hardening (`VEEAM01`):** Replaced default local admin usage with `VEEAM01\veeamadmin` and disabled the built-in Windows `Administrator` (`SID -500`) account.
* **Veeam Control-Plane RBAC, MFA & Four-Eyes (`VEEAM01` — Phase 4):** Removed the default local `Administrators` security group from **Users and Roles** and enforced 3 individual named local accounts for 1:1 non-repudiation:
  * `VEEAM01\veeamadmin` (**Backup Administrator**): Dedicated backup/OS admin with global TOTP MFA enrolled via Microsoft Authenticator.
  * `VEEAM01\veeam_operator` (**Backup Operator**): Standard local user (no OS `Administrators` membership) restricted to monitoring, job execution, and restores.
  * `VEEAM01\veeam_sec_officer` (**Security Administrator**): Standard local user (no OS `Administrators` membership) dedicated to independent **Four-Eyes Authorization** approvals (`7`-day automatic rejection window).
* **Hardened Repository Access Lock (`REPO01`):** Registered `REPO01` via single-use `veeamrepo` credentials, then permanently revoked `veeamrepo` from `sudo`, deleted the UFW port `22/tcp` rule, disabled both `ssh.socket` and `ssh.service`, and restricted the MinIO Web Console strictly to loopback (`127.0.0.1:9001`).
* **S3 Object Storage IAM & WORM (`REPO01` MinIO):** Provisioned dedicated S3 service account `svc_minio_veeam` bound to least-privilege JSON IAM policy `veeam-s3-copy-policy` scoped strictly to `veeam-s3-copy` and `veeam-s3-copy/*` (bucket create/delete, list-all-buckets, and admin APIs denied—verified via `AccessDenied` on Veeam auto-provisioning), with anonymous access disabled and `COMPLIANCE`-mode Object Lock verified on `veam-backups`.

**Planned Zero-RAM IAM Controls (Phase 6)**

* **Scoped Automation Identity (`VEEAM01\veeam_viewer`):** Dedicated read-only `Veeam Backup Viewer` local account for Phase 6 automated Python telemetry reporting against the Veeam REST API (no hardcoded admin credentials).

## 4. Backup Architecture, Chain Strategy & Retention Design

### Backup Types Reference & Lab Comparison

| Backup Type | How It Works | Storage Footprint | Restore Speed | Used in This Lab? |
| ----- | ----- | ----- | ----- | ----- |
| **Active Full** | Reads all data from source and writes a complete standalone `.vbk` file. | High | Fastest (1 file) | Yes - initial seed + periodic baseline |
| **Forward Incremental** | Captures only blocks changed since the *previous* backup  `.vib`. | Lowest | Moderate  `.vbk` + `.vib` chain) | Yes - daily jobs for `DC01` & `LINUX01`|
| **Synthetic Full** | Synthesizes a new `.vbk` directly on the repository using existing blocks-zero production impact (near-instant on XFS *Fast Clone*). | Low *(with XFS Reflink)* | Fast | Yes - weekly synthetic full on `REPO01`|
| **Differential** | Captures all blocks changed since the last *Full* backup (grows daily until next Full). | Medium–High | Fast (Full + latest Diff) | Documented for comparison (classic SQL/IBM model) |

### 3-2-1-1-0 Rule Implementation

* **3** copies of data: Live workload  `DC01` / `LINUX01` + Primary Repo  `REPO01` XFS) + Offsite/Secondary Copy  `MinIO S3`.

* **2** different media/storage types: Block/XFS filesystem + S3 Object Storage.

* **1** offsite/isolated logical tier: Separate S3 bucket  `MinIO` with distinct credentials and isolated virtual disk.

* **1** immutable copy: Linux Hardened Repository  `chattr +i` managed by Veeam) + S3 Object Lock.

* **0** unverified errors: Proven via timed Granular AD Restore and Linux File-Level Recovery drills.

## 5. Phased Execution Plan

### Phase 0: Environment & Hypervisor Preparation ✅

* [x] Organized `D:\VMWARE\VM ISOs` and per-VM subfolders under `D:\VMWARE\VM\`.

* [x] Verified `VMnet8 (NAT) 192.168.74.0/24` (Gateway `.2`, DHCP `.128+` and `VMnet1 (Host-Only) 192.168.166.0/24`.

* [x] Downloaded Windows Server 2025 Eval, Ubuntu 24.04 LTS Server (replacing interim 26.10 for LTS stability), and Veeam Backup & Replication ISO.

* [x] Installed Windows Server 2025 + VMware Tools on `DC01`.

### Phase 1: Mission-Critical Windows Workload  `DC01` ✅

**Goal:** Build a clean, healthy Active Directory Domain Controller ready for Application-Aware (VSS) backups.

* [x] Configured static IP  `192.168.74.10/24`, Gateway  `192.168.74.2`, Time Zone, and hostname `DC01`.

* [x] Installed AD DS, DNS Server, and `RSAT-DNS-Server` roles; promoted `DC01` to Forest Root DC for `lab.internal` `Windows2025Forest` / `Windows2025Domain`.

* [x] Configured DNS Forwarders  `192.168.74.2`, `1.1.1.1`, AD-integrated Reverse Lookup Zone  `74.168.192.in-addr.arpa`, and static `A` / `PTR` records for `dc01`, `veeam01`, `repo01`, and `linux01`.

* [x] Validated domain & DNS health  `dcdiag /test:dns` PASS, `SYSVOL` / `NETLOGON` shares active, internal/SRV/external DNS resolution confirmed).

* [x] Populated realistic AD workload: OUs  `LabCorp`→ `Users`, `Groups`, `ServiceAccounts`, 3 users  `j.silva`, `m.costa`, `a.ferreira`, dedicated backup service account  `svc_veeam_backup`, and security groups  `GRP_Finance`, `GRP_IT_Ops`.

* [x] Scaled `DC01` RAM down to **2.5 GB**, captured verification screenshots, and took baseline snapshot  `Phase1.1_Clean_DC01_Promoted`.

### Phase 2: Isolated Backup Engine & Immutable Repositories  `REPO01`+ `VEEAM01` ✅

**Goal:** Deploy a hardened, non-domain backup infrastructure implementing 3-2-1-1-0.

* [x] **Phase 2.1:** Deployed `REPO01` (`192.168.74.30`), Ubuntu 24.04 LTS Server, 1.5 GB RAM, 20 GB OS + 50 GB dedicated backup disk) and verified remote SSH access  `sysadmin@192.168.74.30`.

* [x] **Phase 2.2:** Partitioned `/dev/sdb` (GPT), formatted `/dev/sdb1` as **XFS**  `mkfs.xfs -b size=4096 -m reflink=1,crc=1`, mounted persistently at `/backups` via UUID in `/etc/fstab` `defaults,noatime`, created least-privilege `veeamrepo` user  `chmod 700 /backups`, temporary `sudo`, enabled UFW  `22`, `6162`, `2500:3300/tcp` from  `192.168.74.0/24`, and verified NTP clock sync  `timedatectl`.

* [x] **Phase 2.3:** Took `REPO01`cold baseline snapshot  `Phase2.2_REPO01_XFS_Ready`, deployed `VEEAM01` (`192.168.74.20`), **Workgroup**, Windows Server 2025 Standard Eval, 6208 MB RAM), hardened local admin access  `veeamadmin`active, built-in `Administrator -500` disabled), added dedicated 80 GB thin `D:` `VeeamData` drive, applied Veeam KB1999 Microsoft Defender exclusions, and installed **Veeam Backup & Replication v13.1.2.57** to `D:`.

* [x] **Phase 2.4:** Registered `REPO01` in Veeam as a **Hardened Linux Repository** (Immutability: 7 days), deployed **MinIO AIStor Free** on a dedicated 30 GB thin VMDK (`/dev/sdc` → `/mnt/minio`) with an **Object Lock** bucket `veeam-s3-copy` and scoped least-privilege **S3 JSON IAM policy** (`svc_minio_veeam`), added it to Veeam, and executed the final hardening lock on `REPO01` (revoked `veeamrepo` `sudo`, deleted UFW port 22 rule, disabled `sshd`).

### Phase 3: Linux Workload  `LINUX01` ✅

**Goal:** Provision a clean Linux production workload for end-to-end Linux backup & restore validation.

* [x] Deployed `LINUX01` (`192.168.74.40`, Ubuntu 26.04.1 LTS Server, kernel `7.0.0-44-generic`, 1 vCPU, 1.5 GB RAM, 20 GB thin non-LVM `ext4` disk under `D:\VMWARE\VM\LINUX01`, `1 GiB` `/swap.img`, `open-vm-tools`, NTP synced to `Europe/Lisbon`, static `/etc/hosts`, and subnet-scoped UFW).

* [x] Deployed realistic production workload: `nginx/1.28.3` serving LabCorp Ops Portal on `80/tcp` plus `/srv/appdata/{config,db,exports}` (`sysadmin:www-data`, `setgid` `2750`/`640`) containing INI/JSON configs, a verified 4-row SQLite3 database (`labcorp_ops.db`), a CSV export, and an independent read-only SHA-256 baseline manifest (`/home/sysadmin/appdata_baseline.sha256`).

* [x] Onboarded `linux01.lab.internal` into Veeam Protection Group `PG-Linux-Production` on `VEEAM01` (keeping `DC01` and `REPO01` powered off), pushed **Veeam Agent for Linux (`v13.1.2.11`)**, verified DKMS `blksnap`/`bdevfilter` live kernel module loading and listening sockets (`:6160`, `:6162`), and captured cold snapshots `Phase3_LINUX01_Agent_Deployed` and `Phase3_VEEAM01_PG_Linux_Ready`.

### Phase 4: Backup Operations & Timed Recovery Drills ✅

**Goal:** Execute real backup chains, verify immutability, and measure actual RTO/RPO.

* [x] Created and ran **Job 1 (`Backup-Win-DC01`)** via `PG-Windows-DC` (Veeam Agent for Windows `v13.1.2.812`, `VeeamVolumeCT` CBT, scoped Domain firewall rules, `VeeamDeploySvc` `delayed-auto`, encrypted `.bco` config backup): Forward Incremental + Weekly Synthetic Full with **Application-Aware Processing (VSS)** (`NTDS` + log truncation) targeting `REPO01-Hardened-XFS`.

* [x] Created and ran **Job 2 (`Backup-Lin-LINUX01`)**: Entire-computer block backup (`veeamblksnap`/`bdevfilter`) targeting `REPO01-Hardened-XFS` across Active Full and CBT Incremental runs.

* [x] Configured and ran **Immediate Backup Copy Job (`Copy-Offsite-MinIO-S3`)** mirroring both workloads to `REPO01-MinIO-S3-Immutable` (`31,677` objects / `18 GiB` under `veeam-s3-copy/Veeam/Backup/veam-backups` with `COMPLIANCE` Object Lock).

* [x] Configured **Veeam IAM Hardening**: removed default `Administrators` group, enforced 3-tier named RBAC (`VEEAM01\veeamadmin`, `veeam_operator`, `veeam_sec_officer`), enrolled Microsoft Authenticator TOTP MFA on `veeamadmin`, and enabled **Four-Eyes Authorization** (`7-day` auto-reject).

* [x] **Fire Drill 1 (Immutability Proof):** Verified `i` attributes via `lsattr` on all 4 `.vbk`/`.vib` files in `/backups`, confirmed explicit single-quoted `sudo rm -rf` returned `Operation not permitted` (`0s` blocked), and verified `COMPLIANCE`-mode S3 Object Lock via `mc retention info`.

* [x] **Fire Drill 2 (Windows Granular AD Restore):** Deleted `j.silva` (`GRP_Finance`) via `Remove-ADUser` on `DC01`, restored online via **Veeam Explorer for Active Directory** (`ntds.dit` mount) in **`3 min 30 sec`**, and verified `Enabled: True`, UPN, and `GRP_Finance` membership in PowerShell.

* [x] **Fire Drill 3 (Linux File-Level Recovery):** Deleted `/srv/appdata` on `LINUX01`, restored all 16 items (`16.7 KB`, 0 errors) via Veeam FLR in **`3 min 20 sec`**, and verified `4/4 OK` SHA-256 baseline, SQLite `PRAGMA integrity_check` (`ok`, 4 rows), Nginx `HTTP/1.1 200 OK`, and `2750 sysadmin:www-data` permissions.

### Phase 5: Controlled Failure, Log Analysis & Formal Incident Reports ✅

**Goal:** Prove L1/L2 backup troubleshooting discipline, log reading, and escalation judgment.

* [x] **Incident 1 (`INC-001` — Windows VSS Failure on `DC01`, Track A):** Disabled `VSS` on `DC01` → triggered `Backup-Win-DC01` (`Code:0x80042302` after 3 retries) → correlated `C:\ProgramData\Veeam\Endpoint\Backup-Win-DC01\Job.Backup.log` with Windows `System` Event ID `7040` and `Application` Event IDs `8193`/`13` (`0x80070422`) → remediated `VSS` to `Manual`/Running (writers `[1] Stable`), resolved organic `KB4482` repository time-shift lock on `REPO01`, verified zero-warning rerun (`04:27`, `524.7 MB` transferred) and recursive `lsattr` `i` flags, and documented L2/Windows escalation criteria in Section 7 and `incidents/INC-001.md`.

* [x] **Incident 2 (`INC-002` — Linux Firewall / Transport Block on `LINUX01`, Track B):** Blocked Veeam transport (`6162/tcp`) and data-transfer (`2500:3300/tcp`) paths via top-priority `ufw` rules on `LINUX01` → triggered `Backup-Lin-LINUX01` (`Failed to connect to the endpoint [192.168.74.30:2500]. Connection timed out`) → correlated `/var/log/veeam/` (`system:110`), `ss -tulpn`, `ufw status numbered`, and `VEEAM01` `Test-NetConnection` (`6160=True`, `6162=False`) → removed temporary rules, verified clean rerun (`02:37`, `16 MB` transferred), and documented L2/Network escalation criteria in Section 7 and `incidents/INC-002.md`.

* [x] **Incident 3 (`INC-003` — Repository Capacity Threshold Simulation >80% on `REPO01`, Track C):** Set Veeam low-space warning threshold to `20%` free (`80%` used) → used `fallocate -l 16G` via `REPO01` local console (SSH permanently disabled) to push `/backups` (`/dev/sdb1`) to `85%` (`7.8G` avail / Veeam `7.7 GB` free of `49.9 GB`) → removed test file cleanly (`53%` used / Veeam `23.7 GB` free after clean rescan) → re-enabled `Copy-Offsite-MinIO-S3` (confirming live `20%` warning on `/mnt/minio` at `84%` / `4.6 GB` free) and paused copy mirroring to preserve S3 `COMPLIANCE` headroom ahead of Phase 6.

### Phase 6: Operational Automation - Python + HTML/CSS/JS Daily Health Report

**Goal:** Directly demonstrate the coding & standardization skills requested in the job posting.

* [ ] Build a **Python** script  `backup_health_report.py` that collects:

  * Authenticate using a dedicated read-only `veeam_viewer`  (Veeam Backup Viewer) account (no hardcoded admin credentials).

  * Latest Veeam job statuses, durations, backup sizes, and restore points (via Veeam REST API or scheduled PowerShell JSON export).

  * Collect `REPO01` capacity and immutability status natively via Veeam REST API / PowerShell (veeam_viewer) so SSH stays permanently disabled on `REPO01`.

* [ ] Output a clean, standalone **HTML/CSS/JavaScript Daily Operational Report**  `daily_backup_report.html` featuring:

  * Summary KPI cards (Success Rate, Failed/Warning Jobs, Repository Free Space %, Oldest/Newest Restore Point).

  * Interactive filter/search table of jobs (JS) with automatic red/amber/green status badges (e.g., warning when repo utilization exceeds 80%).

  * Timestamp and actionable triage notes for the morning shift handover.

### Phase 7 (Post-Application Bonus): Cloud-Native & Enterprise Storage Expansion

* [ ] **Kasten K10 Lab:** Single-VM `k3s` + PostgreSQL + Kasten K10 Free Edition exporting to MinIO S3 (Namespace Delete + Restore drill).

* [ ] **Storage Telemetry (Active IQ Style):** TrueNAS Scale or NetApp ONTAP Eval + Prometheus/Grafana capacity & latency dashboard.

## 6. Execution Log, Change Control & DR Metrics *(Fill In As You Go)*

### Change Control Log

> Tracks every controlled infrastructure modification with rollback planning-mirroring enterprise change-management policies.

| Change ID | Date | Target VM | Change Description | Rollback Plan | Status |
| ----- | ----- | ----- | ----- | ----- | ----- |
| `CHG-001`| `2026-11-22`| `DC01`| Assign static IP `192.168.74.10`, rename to `DC01`, install AD DS + DNS + RSAT, promote to `lab.internal`Root DC | Revert to clean OS install | ✅ Complete |
| `CHG-002`| `2026-11-22`| `DC01`| Create `LabCorp`OU structure, test users, `svc_veeam_backup`, security groups, Reverse DNS zone  `74.168.192.in-addr.arpa`, and static `A`/`PTR`records; reduce RAM to 2.5 GB | Revert to `Phase1.1_Clean_DC01_Promoted`snapshot | ✅ Complete |
| `CHG-003`| `2026-11-22`| `REPO01`| Deploy Ubuntu 24.04 LTS  `192.168.74.30`, GPT-partition `/dev/sdb`, format `/dev/sdb1`XFS  `bsize=4096, reflink=1, crc=1`, mount via UUID at `/backups` `noatime`, create `veeamrepo` `chmod 700`, temp `sudo`, enable UFW  `22`, `6162`, `2500:3300/tcp`, verify NTP sync | Restore `/etc/fstab.bak`or revert to `Phase2.2_REPO01_XFS_Ready`snapshot | ✅ Complete |
| `CHG-004` | `2026-11-23` | `VEEAM01` | Deploy Windows Server 2025 Standard Eval in isolated Workgroup (`192.168.74.20`, 6208 MB RAM), harden admin (`veeamadmin` active, `-500` disabled), add 80 GB thin `D:` (`VeeamData`), apply Defender KB1999 exclusions, and install Veeam B&R v13.1.2.57 on `D:` | Executed once: reverted to `Phase2.3_VEEAM01_PreInstall_DualDisk` after host crash | ✅ Complete |
| `CHG-005` | `2026-11-26` | `REPO01` & `VEEAM01` | Tune `VEEAM01` (`ServicesPipeTimeout=180000`, 15 unused Veeam v13 plugins set to `Manual`, temp 8 GB→6208 MB RAM reset, local `hosts` & Root CA trust); register `REPO01-Hardened-XFS` (7-day immutability, XFS Fast Clone, UFW `6160/tcp`); attach 30 GB thin `/dev/sdc`→`/mnt/minio` (XFS via UUID), deploy MinIO AIStor Free (HTTPS SAN TLS, Object Lock bucket `veeam-s3-copy`, scoped JSON IAM policy `veeam-s3-copy-policy` for `svc_minio_veeam`, UFW `9000/tcp`) and register `REPO01-MinIO-S3-Immutable`; execute final hardening lock (revoke `veeamrepo` `sudo`, delete UFW port `22`, disable `ssh.socket` + `ssh.service`) | VMware local console / `/etc/fstab.bak.phase24` / revert to `Phase2.2_REPO01_XFS_Ready` & `Phase2.3` snapshots | ✅ Complete |
| `CHG-006` | `2026-11-29` | `LINUX01` & `VEEAM01` | Deploy `LINUX01` (`192.168.74.40`, Ubuntu 26.04.1 LTS, kernel `7.0.0-44-generic`, 1 vCPU, 1.5 GB RAM, 20 GB thin `ext4`, `1 GiB` `/swap.img`, static `/etc/hosts`, NTP, UFW); configure `nginx/1.28.3` + `/srv/appdata` (`sysadmin:www-data`, `setgid`, SQLite DB + configs + external `444` SHA-256 manifest); pre-install kernel headers/DKMS and open UFW ports (`80`, `6160` from `VEEAM01`, `6162`, `2500:3300/tcp`); add `linux01.lab.internal` to `VEEAM01` `hosts` and `PG-Linux-Production`, push Veeam Agent for Linux `v13.1.2.11`, verify `blksnap`/`bdevfilter` live load, and capture Phase 3 cold snapshots | Revert to `Phase3.1_LINUX01_Base_OS` & `Phase2.4_VEEAM01_Repos_Registered` snapshots | ✅ Complete |
| `CHG-007` | `2026-12-03` | All 4 VMs (Host Migration) | Cold-migrated all 4 VMs from Laptop 1 mechanical HDD (`D:\VMWARE\VM\`) to Laptop 2 NVMe SSD (`Lenovo 82XM`, Ryzen 7 5825U, 13.84 GB usable RAM, `WD PC SN5000S` 1 TB NVMe under `C:\VMWARE\VM\`) via temporary read-only SMB + `robocopy` (cleaned up post-transfer); matched `VMnet8` (`192.168.74.0/24`), disconnected all virtual ISO paths, applied Defender exclusion, VMware reserved RAM (9.5–10.0 GB), and `mks.enableVulkanPresentation = "FALSE"`; rebuilt deleted `REPO01` 50 GB `/backups` VMDK (`REPO01-Backups-50G.vmdk`) with exact XFS Fast Clone UUID `5b7021af-7b55-45ff-a539-9497877b2412` and fresh cold snapshot `Phase2.4_REPO01_Hardened_PC2_Rebuilt`; validated Track A 2-min stress test (19% peak CPU, 9.5% avg NVMe, 0 queue, 170.6 MB/s peak) and Track B `LINUX01` runtime parity | Cold VM folders preserved untouched on Laptop 1 `D:\VMWARE\VM\` as fallback; per-VM cold snapshots verified on Laptop 2 (`Phase2.4_REPO01_Hardened_PC2_Rebuilt` on `REPO01`) | ✅ Complete |
| `CHG-008` | `2026-12-07` | `DC01`, `LINUX01`, `VEEAM01`, `REPO01` | Executed Phase 4 end-to-end 3-2-1-1-0 backup operations: encrypted `.bco` config backup; deployed `PG-Windows-DC` Agent `v13.1.2.812` + scoped `DC01` firewall rules + `VeeamDeploySvc` `delayed-auto`; ran `Backup-Win-DC01` (VSS/CBT), `Backup-Lin-LINUX01` (`veeamblksnap`), and `Copy-Offsite-MinIO-S3`; hardened `VEEAM01` with 3-tier named RBAC, TOTP MFA, and 7-day Four-Eyes Authorization; passed Fire Drills 1–3 (`0s` / `3m 30s` / `3m 20s`); captured `Post-Phase4-32110-DR-Verified` cold snapshots across all 4 VMs | Revert affected VMs to pre-Phase-4 cold snapshots; delete created backup jobs and test markers | ✅ Complete |
| `CHG-009` | `2026-12-10` | `DC01`, `LINUX01`, `REPO01`, `VEEAM01` | Executed Phase 5 controlled failure drills (`INC-001` Windows `VSS` disabled on `DC01`, `INC-002` UFW transport/data-mover block on `LINUX01`, `INC-003` `fallocate` >80% capacity simulation on `REPO01` `/backups`); resolved organic `KB4482` repository time-shift lock (`retainLock`) on `REPO01` local console; raised Veeam global low-space warning threshold to 20% (`Options -> Notifications`); archived 9 forensic screenshots (`p5-01`–`p5-08`) and formal reports (`incidents/INC-001.md`–`INC-003.md`); paused `Copy-Offsite-MinIO-S3` post-sync (`/mnt/minio` at 84% / 4.6 GB free) to preserve 7-day WORM headroom for Phase 6 | Revert `VSS`, UFW rules, or `/backups` test files; revert VMs to `Post-Phase4-32110-DR-Verified` cold snapshots if required | ✅ Complete |

| Recovery Drill | Target Workload | Backup Type Used | Target RPO | Measured RTO | Verification Method | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Fire Drill 1:** Immutability Tamper Test | `REPO01` (`/backups` & MinIO S3) | Hardened XFS (`chattr +i`) + S3 `COMPLIANCE` Object Lock | `24h` | **`0s` (Blocked)** | `sudo lsattr` `i` flag on all 4 `.vbk`/`.vib` files; explicit `sudo rm -rf` returned `Operation not permitted`; `mc retention info` confirmed `COMPLIANCE` WORM on `veam-backups` | ✅ PASS |
| **Fire Drill 2:** Granular AD User Restore (`j.silva`) | `DC01` (`lab.internal`) | App-Aware (VSS) CBT Incremental (`ntds.dit`) | `24h` | **`3 min 30 sec`** | Deleted via `Remove-ADUser`; restored online via Veeam Explorer for AD; PowerShell verified `Enabled: True`, `j.silva@lab.internal`, and `GRP_Finance` membership | ✅ PASS |
| **Fire Drill 3:** Linux File-Level Recovery (`/srv/appdata`) | `LINUX01` (`/srv/appdata`) | Veeam Agent for Linux (`veeamblksnap`) FLR | `24h` | **`3 min 20 sec`** | `rm -rf /srv/appdata` (`4/4 FAILED`); FLR restored 16 items (`16.7 KB`, 0 errors); verified `4/4 OK` SHA-256, SQLite `ok` (4 rows), Nginx `HTTP/1.1 200 OK`, and `2750 sysadmin:www-data` | ✅ PASS |

### Phase 4 Backup Job Telemetry (2026-12-07)

| Job Name | Target Repository | Run Type | Duration | Read | Transferred (Reduction) | On-Disk Size | Key Verification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Backup-Win-DC01` | `REPO01-Hardened-XFS` | Active Full (`.vbk`) | 10:30 | 25.0 GB | 13.8 GB (1.8x) | 15 GB | VSS App-Aware (`NTDS`), 166 MB/s avg (227 MB/s peak), Proxy bottleneck |
| `Backup-Win-DC01` | `REPO01-Hardened-XFS` | Incremental (`.vib`) | 04:27 | 7.5 GB | 2.2 GB (3.4x) | 2.3 GB | `VeeamVolumeCT` CBT (6.8 GB of 58.3 GB on `C:`), NTDS log truncation, 273 MB/s peak |
| `Backup-Lin-LINUX01` | `REPO01-Hardened-XFS` | Active Full (`.vbk`) | 02:29 | 6.9 GB | 2.7 GB (2.5x) | 2.7 GB | `veeamblksnap`/`bdevfilter` snapshot, 179.7 MB/s `sda` read (295 MB/s peak) |
| `Backup-Lin-LINUX01` | `REPO01-Hardened-XFS` | Incremental (`.vib`) | 02:23 | 64 MB | 15.3 MB (4.2x) | 18 MB | `sda` delta read in 0:00:01 (104.6 MB/s), zero corrupted blocks |
| `Copy-Offsite-MinIO-S3` | `REPO01-MinIO-S3-Immutable` | Immediate S3 Copy | 31:59 (`DC01`) / 16:43 (`LINUX01`) | 30.0 GB | 17.2 GB (1.7x) | 18 GiB (31,677 objects) | Versioning enabled, Anonymous disabled, `COMPLIANCE` Object Lock active |

Post-Phase-4 `REPO01` storage capacity: `/backups` (XFS, 50 GB LUN) at **42% used** (`30 GB` free); `/mnt/minio` (XFS, 30 GB LUN) at **64% used** (`11 GB` free).

### Phase Execution Notes

* **Phase 0  `2026-11-21`:** Folder layout confirmed  `D:\VMWARE\VM ISOs`, `D:\VMWARE\VM\`. `VMnet8` Gateway `192.168.74.2` & DHCP `.128+` verified. Ubuntu 26.10 replaced with Ubuntu 24.04 LTS Server for enterprise stability. `DC01` OS & VMware Tools installed.

* **Phase 1  `2026-11-22`:** `DC01`promoted to `lab.internal` `Windows2025Forest` / `Windows2025Domain`. Resolved missing `RSAT-DNS-Server`and `DNS`Server role post-promotion; confirmed AD-integrated zones, `SYSVOL`/`NETLOGON`shares, and `dcdiag /test:dns`PASS. Populated `LabCorp` OUs, users  `j.silva`, `m.costa`, `a.ferreira`, `svc_veeam_backup`, groups  `GRP_Finance`, `GRP_IT_Ops`, and Reverse DNS  `74.168.192.in-addr.arpa` + static `A`/`PTR`records. Verification screenshots captured; RAM scaled to 2.5 GB; snapshot taken.

* **Phase 2.1 & 2.2  `2026-11-22`:** `REPO01`deployed with Ubuntu 24.04 LTS Server at `192.168.74.30` 20 GB OS disk `/dev/sda`+ 50 GB dedicated backup disk `/dev/sdb`. Installed `xfsprogs`and `parted`; created GPT partition `/dev/sdb1`, formatted as XFS  `-b size=4096 -m reflink=1,crc=1`, backed up `/etc/fstab` to `/etc/fstab.bak`, and mounted persistently via UUID at `/backups` `defaults,noatime`. Verified `df -hT /backups`and `xfs_info /backups`. Created `veeamrepo` with temporary `sudo` membership and strict `700` ownership on `/backups`. Enabled UFW  `default deny incoming` permitting `22`, `6162`, and `2500:3300/tcp` from `192.168.74.0/24`; verified NTP synchronization via `timedatectl`. All 5 verification screenshots captured. Pending: `Phase2.2_REPO01_XFS_Ready` snapshot, `VEEAM01` deployment (Phase 2.3), Veeam registration + MinIO S3 `/dev/sdc` + final SSH/sudo lock (Phase 2.4).

* **Phase 2.3 (`2026-11-23`):** Verified `REPO01` `/backups` UUID persistence after physical host relocation and captured `Phase2.2_REPO01_XFS_Ready` snapshot. Deployed `VEEAM01` (Windows Server 2025 Standard Eval, Workgroup, 6208 MB RAM). Hardened local administration by switching to `veeamadmin` and disabling built-in `Administrator` (`-500`). Resolved Veeam v13.1.2.57 48.67 GB installer space requirement by adding an 80 GB thin `D:` drive (`VeeamData`) and redirecting installation, catalog (`D:\VBRCatalog`), and cache (`D:\IRCache`) paths. Executed `CHG-004` rollback to `Phase2.3_VEEAM01_PreInstall_DualDisk` after a host sleep freeze interrupted Step 7/7, then completed clean reinstall after applying Veeam KB1999 Defender exclusions and terminating Microsoft Edge to clear a 92% RAM bottleneck on `VeeamVrgSvc`. Confirmed Microsoft Defender Real-Time Protection re-enabled post-install.

* **Phase 2.4 (`2026-11-24` – `2026-11-26`):** Cold-attached a dedicated 30 GB thin VMDK (`/dev/sdc` under `D:\VMWARE\VM\REPO01\`) and configured static `hosts` entries (`repo01.lab.internal -> 192.168.74.30`) on both `VEEAM01` and `REPO01` to maintain name resolution while `DC01` is powered off. Resolved `VEEAM01` boot service timeouts (`Event ID 7009`) by setting 15 unused Veeam v13 platform plugins to `Manual` (restoring 1,539 MB of free physical RAM at idle) and raising `ServicesPipeTimeout` to `180000` ms; temporarily ran `VEEAM01` at `8192 MB` RAM for deployment (staying at 9.5 GB total with `REPO01`). Opened UFW `6160/tcp` (`Veeam Installer Service`) and registered `REPO01-Hardened-XFS` (`49.9 GB`, `/backups`, XFS Fast Clone, 7-day immutability) using single-use `veeamrepo` credentials, confirming `veeamdeployment` and `veeamtransport` (`v13.1.2.57`, `--enable-restricted-mode`) plus `veeamimmurepo` active on ports `6160`/`6162`. Partitioned `/dev/sdc1` (GPT/XFS, label `MINIO_DATA`) mounted via UUID at `/mnt/minio` (`noatime`). Pivoted from archived MinIO CE to **MinIO AIStor Free** with a 4096-bit SAN TLS cert (`repo01.lab.internal` + `192.168.74.30`), loopback-only console (`127.0.0.1:9001`), UFW `9000/tcp`, Object Lock bucket `veeam-s3-copy`, and least-privilege JSON IAM policy `veeam-s3-copy-policy` bound to `svc_minio_veeam` (verified `Access Denied` on unauthorized bucket creation via both `mc mb` and Veeam auto-provisioning). Imported `public.crt` into `VEEAM01` `Cert:\LocalMachine\Root`, validated HTTPS `200 OK`, and registered `REPO01-MinIO-S3-Immutable` (7-day immutability; confirmed Veeam metadata written to `Veeam/Backup/veam-backups/`). Executed final hardening lock via VMware local console: revoked `veeamrepo` `sudo`, removed UFW `22/tcp`, disabled both `ssh.socket` and `ssh.service`, confirmed post-lock port matrix (`22=False`, `6160/6162/9000=True`), and verified clean Veeam rescans on both repositories. Reverted `VEEAM01` RAM to `6208 MB` and captured cold snapshots `Phase2.4_REPO01_Hardened_MinIO_Locked` and `Phase2.4_VEEAM01_Repos_Registered`.

* **Phase 3 (`2026-11-29`):** Provisioned `LINUX01` (`192.168.74.40`) under `D:\VMWARE\VM\LINUX01` with Ubuntu 26.04.1 LTS Server (`7.0.0-44-generic`), non-LVM `20 GB` thin `ext4` root (`/dev/sda2`), `open-vm-tools`, static `/etc/hosts`, `Europe/Lisbon` NTP sync, and subnet-scoped UFW. Resized oversized initial `/swap.img` (`3.8 GiB` -> `1.0 GiB`, reducing `/` usage from `7.3G / 40%` to `4.5G / 25%`) and right-sized RAM to `1536 MB` (`1.5 GB`, keeping the 3-VM Linux stack at `9.06 GB`) after an early-boot OOM kernel panic at `1024 MB`; replaced `Phase3.1_LINUX01_Base_OS` cold snapshot. Deployed `nginx/1.28.3` (`HTTP/1.1 200 OK` on `80/tcp`) and `/srv/appdata/{config,db,exports}` (`sysadmin:www-data` with `setgid`, mode `2750`/`640`) hosting `app.conf`, `retention_policy.json`, `labcorp_ops.db` (SQLite `PRAGMA integrity_check` = `ok`, 4 asset rows), and `protected_assets.csv`, anchored by read-only `/home/sysadmin/appdata_baseline.sha256` (4/4 `OK`). Installed `linux-headers-7.0.0-44-generic`, `dkms`, and `build-essential`, opened UFW `6160/tcp` (strictly from `192.168.74.20`), `6162/tcp`, and `2500:3300/tcp` from `192.168.74.0/24`, added `linux01.lab.internal` to `VEEAM01` `hosts`, and pushed Veeam Agent for Linux `v13.1.2.11` via `PG-Linux-Production` (`DC01` and `REPO01` off). Verified `veeamservice`, `veeamdeployment` (`:6160`), `veeamtransport` (`:6162`), DKMS `blksnap/13.1.2.11` compilation, and live `modprobe veeamblksnap` (`bdevfilter` bound). Captured screenshots `3.1`–`3.4` and cold snapshots `Phase3_LINUX01_Agent_Deployed` and `Phase3_VEEAM01_PG_Linux_Ready`.

* **Host Migration — Laptop 1 HDD to Laptop 2 NVMe (`2026-12-02` – `2026-12-03`, `CHG-007`):** Cold-migrated all four VMs (`Windows Server VM`, `VEEAM01 VM`, `REPO01 VM`, `LINUX01 VM`) via temporary read-only SMB + `robocopy` to `C:\VMWARE\VM\` on Laptop 2 (`Lenovo 82XM`, AMD Ryzen 7 5825U, 13.84 GB usable RAM, `WD PC SN5000S` 1 TB NVMe with 621.85 GB free), then tore down the temporary share (`net use Z: /delete` and `Remove-SmbShare`). Matched `VMnet8` (`192.168.74.0/24`, Gateway `.2`, DHCP `.128–.254`), verified all virtual CD/DVD ISOs disconnected, applied Windows Defender exclusion on `C:\VMWARE\VM`, tuned VMware reserved memory to 9.5–10.0 GB, disabled 3D acceleration on Linux VMs, and applied `mks.enableVulkanPresentation = "FALSE"` in `%APPDATA%\VMware\config.ini` to resolve the AMD Radeon SVGA crash. Rebuilt the permanently deleted `REPO01` 50 GB `/backups` base disk (`D:\VMWARE\VM ISOs\REPO01-Data.vmdk`) as a self-contained thin split VMDK (`C:\VMWARE\VM\REPO01 VM\REPO01-Backups-50G.vmdk`), detached broken snapshot metadata (`REPO01.vmsd.bak`), restored `/dev/sdb1` XFS (`bsize=4096, reflink=1, crc=1`) with the exact original `/etc/fstab` UUID (`5b7021af-7b55-45ff-a539-9497877b2412`), reapplied `veeamrepo:veeamrepo` (`700`), and captured cold snapshot `Phase2.4_REPO01_Hardened_PC2_Rebuilt`. Passed Track A (~10.06 GB) 2-minute concurrent stress test (CPU 19% peak / 6.2% avg; RAM 12.79 GB / 92.4% peak with 26.7% commit; NVMe 42% peak / 9.5% avg, 0 disk queue, 170.6 MB/s peak) with `DC01` VSS Stable & ports `445/135=True`, `REPO01` hardening intact (`22=False`, `6160/6162/9000=True`, both XFS and MinIO S3 Veeam rescans clean), and `VEEAM01` 0 stopped Automatic services. Verified Track B `LINUX01` parity (`I Moved It`, `192.168.74.40/24`, Nginx `200 OK`, `4/4` `/srv/appdata` SHA-256 OK, active services, and `PG-Linux-Production` Online). Laptop 1 remains the dedicated Git/documentation workstation.

* **Phase 4 (`2026-12-07`):** Completed end-to-end 3-2-1-1-0 backup operations across Windows (`DC01`), Linux (`LINUX01`), Hardened XFS (`REPO01`), and MinIO S3 Object Lock (`CHG-008`). Hardened `VEEAM01` with 3-tier named RBAC, Microsoft Authenticator TOTP MFA, and 7-day Four-Eyes Authorization; passed Fire Drills 1–3 (`0s` blocked, `3 min 30 sec` AD restore, `3 min 20 sec` Linux FLR); archived all 13 verified screenshots (`p4-01` through `p4-08b`) and captured cold snapshots named `Post-Phase4-32110-DR-Verified` across all 4 VMs (`DC01`, `VEEAM01`, `REPO01`, `LINUX01`).

* **Phase 5 (`2026-12-10`):** Executed three controlled failure drills under strict Track A/B/C RAM isolation (`Copy-Offsite-MinIO-S3` disabled during drills to protect `/mnt/minio` WORM headroom) and resolved four organic operational issues (`CHG-009`). Completed `INC-001` (Windows `VSS` disabled on `DC01`, `0x80042302` / `0x80070422` RCA across `Job.Backup.log` and Event IDs `7040`/`8193`/`13`), cleared an organic `KB4482` repository time-shift lock on `REPO01` local console (`chattr -i /etc/veeam/immureposvc/retainLock` + `veeamtransport.service` restart), and verified clean `Backup-Win-DC01` recovery (`04:27`, `524.7 MB` transferred, `i` flags confirmed recursively). Completed `INC-002` (UFW rules blocking `6162/tcp` and `2500:3300/tcp` on `LINUX01`, `system:110` timeout against `192.168.74.30:2500`, `ss -tulpn` / `ufw` / `Test-NetConnection` correlation, clean rerun in `02:37`). Completed `INC-003` (raised Veeam repository warning threshold to `20%` free, pushed `/backups` to `85%` / `7.7 GB` free via local-console `fallocate -l 16G`, cleaned back to `53%` / `23.7 GB` free). Post-drill S3 copy sync pushed `/mnt/minio` to `84%` (`4.6 GB` free), firing Veeam's live `20%` low-space alert; paused `Copy-Offsite-MinIO-S3` until Phase 4 7-day `COMPLIANCE` lock rolls off (`~2026-12-14`). Archived 9 screenshots (`p5-01`–`p5-08`) and standalone incident reports (`incidents/INC-001.md`–`INC-003.md`).

* **Phase 6  `[YYYY-MM-DD]`:** `[Record Python version, data collection method, and link/screenshot of daily_backup_report.html]`

## 7. Formal Incident Reports & Troubleshooting Log

> Document both **real accidental errors** encountered during setup and the **controlled failures** executed in Phase 5.

### Incident Report - INC-001 *(Controlled Failure: Windows VSS Service Disabled)*

* **Date / Severity:** `2026-12-10` | **Severity:** P2 (Tier-0 Domain Controller Backup Job Failure)

* **Affected System:** `DC01` (`192.168.74.10`) — Job `Backup-Win-DC01` | Full Report: [INC-001](../incidents/INC-001.md)

* **Symptom:** `Backup-Win-DC01` queued at `12:55:00 PM`, attempted 3 automatic VSS snapshot retries, and failed at `12:59:17 PM` (`04:47`, `Errors: 1`): `Failed to create snapshot: Backup job failed. Cannot contact the VSS engine. Cannot initialize the backup components metadata in preparation for backup. VSS error: . Code:0x80042302`.

* **Log Analysis Performed:**
  * *Veeam Endpoint Logs (`C:\ProgramData\Veeam\Endpoint\Backup-Win-DC01\Job.Backup.log`, lines 7202–7268):* `[10.12.2026 12:58:56.659] Error (1) VSS error: . Code:0x80042302 at Veeam.EndPoint.SysUtils.CEpSnapshotHolder.WaitForSnapshotCreation()`.
  * *Windows Event Viewer (`System` / `Application` on `DC01`):* `System` Event ID `7040` (`Service Control Manager`, `12:52:42 PM`) logged `The start type of the Volume Shadow Copy service was changed from demand start to disabled`; `Application` Event IDs `8193` and `13` (`VSS`, `12:58:51 PM`) logged `CoCreateInstance` / `IVssCoordinatorEx2` failure with `hr = 0x80070422` (`The service cannot be started, either because it is disabled...`).

* **Root Cause:** The Windows `Volume Shadow Copy` (`VSS`) service on `DC01` was set to `Disabled`, blocking SCM demand-start when Veeam Agent initiated Application-Aware Processing (`Require successful processing` prevented unsafe crash-consistent fallback on `ntds.dit`).

* **Resolution Applied:** Restored `VSS` via `Set-Service -Name VSS -StartupType Manual` and `Start-Service -Name VSS`, confirmed `NTDS`, `System Writer`, and `ASR Writer` in `[1] Stable` state (`vssadmin list writers`), cleared an organic `KB4482` repository time-shift lock on `REPO01`, and reran `Backup-Win-DC01` to clean `Success` (`0` warnings/errors, `04:27`, `220 MB/s`, `26.8 GB` processed, `524.7 MB` transferred at `6.3x`, `i` flags confirmed recursively).

* **Escalation Criteria (When to Escalate to L2/Systems Team):** Escalate to Windows/AD Systems Engineering if `NTDS`, `System Writer`, or `ASR Writer` remain in `[8]`/`[9] Failed` state after service restart, if remediation requires restarting `NTDS` or rebooting a Domain Controller outside a maintenance window, if Event ID `7040` shows a GPO/security policy repeatedly disabling `VSS`, or if `vssadmin list shadowstorage` indicates shadow storage exhaustion / disk I/O errors (`0x8004230f`/`0x8004231f`).

### Incident Report - INC-002 *(Controlled Failure: Linux Firewall / Transport Block)*

* **Date / Severity:** `2026-12-10` | **Severity:** P2 (Production Linux Backup Job Failure)

* **Affected System:** `LINUX01` (`192.168.74.40`) — Job `Backup-Lin-LINUX01` | Full Report: [INC-002](../incidents/INC-002.md)

* **Symptom:** `Backup-Lin-LINUX01` queued at `4:59:54 PM`, created the local `veeamblksnap` volume snapshot cleanly, and failed at `5:07:05 PM` (`10:34`, `Errors: 1`): `Failed to perform managed backup` / `Failed to connect to the endpoint [192.168.74.30:2500]. Connection timed out`.

* **Log Analysis Performed:**
  * *Linux Agent Logs (`/var/log/veeam/Backup/Backup-Lin-LINUX01 - linux01.lab.internal/Session_20261210_165958_{282cdba3-509e-429d-b85d-9ae3cab34841}/Job.log`, lines 687–704):* `IP endpoints: [192.168.74.30:6162:...; 192.168.74.30:2500]`, `Connection status: system:110 ( Connection timed out )`, and `ERR |Failed to connect to the endpoint [192.168.74.30:2500]. Connection timed out`.
  * *Network/Firewall Diagnostics (`ss`, `ufw`, `Test-NetConnection`):* `ss -tulpn` confirmed `veeamtransport` (`:6162`, PID `1150`) and `veeamdeployment` (`:6160`, PID `1296`) actively listening; `ufw status numbered` exposed five top-priority `DENY` rules (`[ 1]`–`[ 5]`) blocking `6162/tcp` and `2500:3300/tcp` above the baseline `ALLOW IN` rules (`[ 6]`–`[10]`); `VEEAM01` `Test-NetConnection linux01.lab.internal` returned `6160 = True` and `6162 = False`.

* **Root Cause:** Top-priority `ufw` rules on `LINUX01` silently dropped TCP SYN packets on both Veeam transport (`6162/tcp`) and dynamic data-mover (`2500:3300/tcp`) paths, severing the data-plane handshake to `REPO01` (`192.168.74.30:2500`) after local snapshot creation.

* **Resolution Applied:** Deleted all five temporary `INC-002` `DENY` rules by exact rule specification (`sudo ufw delete ...`), restored the 5-rule Phase 3 baseline (`22`, `80`, `6160`, `6162`, `2500:3300/tcp`), confirmed `REPO01:6162` open and `Test-NetConnection` `6162 = True`, and reran `Backup-Lin-LINUX01` to `Success` (`0` warnings/errors, `02:37`, `5 GB` processed, `79 MB` read, `16 MB` transferred at `4.9x`).

* **Escalation Criteria (When to Escalate to Network/Security Team):** Escalate to Network/Security Engineering if TCP connections time out while host firewall rules are open and daemons are listening (indicating an upstream perimeter firewall, NSG, or inter-VLAN ACL drop), if configuration management/EDR repeatedly re-injects `DENY` rules, or if asymmetric routing/MTU/TLS inspection disrupts backup streams.

### Incident Report - INC-003 *(Controlled Failure: Repository Capacity Threshold >80%)*

* **Date / Severity:** `2026-12-10` | **Severity:** P3 (Storage Capacity Warning — >80% Utilization Threshold Breached)

* **Affected System:** `REPO01` (`192.168.74.30`) — `/backups` (`/dev/sdb1`, 50 GB XFS) / Repository `REPO01-Hardened-XFS` | Full Report: [INC-003](../incidents/INC-003.md)

* **Symptom:** `REPO01-Hardened-XFS` free capacity dropped to `7.7 GB` of `49.9 GB` (`15.4%` free / `84.6%` used), breaching Veeam's `20%` free-space warning threshold (`Options -> Notifications`) while Veeam-tracked `Used Space` remained `25.2 GB` (exposing ~`17 GB` of unmanaged consumption on the LUN).

* **Log Analysis Performed:**
  * *`REPO01` Local Console Storage Audit (`df -hT /backups/`):* Confirmed `/dev/sdb1` (XFS, `50G`) at `43G` used / `7.8G` avail (`85%` utilization) driven by `16G` non-backup allocation `/backups/.inc003_captest/capacity_sim.bin`; existing `chattr +i` backup chains remained untouched.
  * *Veeam Repository Rescan (`VEEAM01` Console):* Confirmed `REPO01-Hardened-XFS` updated live to `7.7 GB` free (`15.4%`) after setting `chmod 755`/`644` so `veeamrepo` could traverse the root-owned test folder cleanly (`REPO01-MinIO-S3-Immutable` stayed isolated at `11.9 GB` free during the drill).

* **Root Cause:** A `16 GB` unmanaged file (`fallocate -l 16G`) allocated on `/dev/sdb1` pushed the `50 GB` XFS repository past the `80%` capacity threshold; because production chains on `/backups` carry 7-day `chattr +i` immutability, only non-immutable/orphaned files can be reclaimed without LUN expansion.

* **Resolution Applied:** Removed `/backups/.inc003_captest` via `REPO01` VMware local console (`sudo rm -rf /backups/.inc003_captest`, keeping SSH permanently disabled), verified `df -hT /backups` returned to `53%` used, and executed a clean Veeam `Configuration Database Resynchronize` (`6:56:25 PM`–`6:56:39 PM`, `Status: Success`) confirming `23.7 GB` free of `49.9 GB` (`52.5%` used). Re-enabled `Copy-Offsite-MinIO-S3`, confirmed live `20%` warning on `/mnt/minio` (`84%` / `4.6 GB` free post-sync), and paused copy mirroring to preserve S3 WORM headroom.

* **Escalation Criteria (When to Escalate to L2/Storage Team):** Escalate to Storage/Infrastructure Engineering if repository utilization remains above `80%` after validating retention pruning and removing orphaned non-backup files (immutable WORM blocks cannot be deleted early, requiring online VMDK/LUN expansion via `growpart` + `xfs_growfs` or adding a SOBR extent), or escalate jointly to SOC if sudden growth reflects ransomware-driven incremental bloat.

### Organic Troubleshooting Log (Real Issues Hit During Lab Build)

| Date | Phase / VM | Symptom / Error | Root Cause | Fix Applied | Lesson Learned |
| ----- | ----- | ----- | ----- | ----- | ----- |
| `2026-11-22`| Phase 1 / `DC01`| `Add-DnsServerForwarder`not recognized as a cmdlet | `RSAT-DNS-Server`management tools were not installed alongside `AD-Domain-Services`| Installed via `Install-WindowsFeature -Name RSAT-DNS-Server`| Always verify RSAT management modules separately when scripting Windows Server roles. |
| `2026-11-22`| Phase 1 / `DC01`| `WIN32 1722`(RPC server unavailable) when querying DNS forwarders | `DNS`Server role was missing  `Available`instead of `Installed` after promotion | Ran `Install-WindowsFeature -Name DNS`; confirmed AD-integrated `lab.internal`and `_msdcs.lab.internal`zones loaded automatically | `WIN32 1722`on local management cmdlets indicates the underlying service is stopped, missing, or unreachable via RPC-always check `Get-WindowsFeature`and `Get-Service`first. |
| `2026-11-22`| Phase 1 / `DC01`| `dcdiag /q`reported `DC01 failed test DFSREvent`| One-time startup warning (Event ID `6016`, Error `1355` logged before the DNS Server role was installed | Checked `net share` `SYSVOL`/`NETLOGON`present), inspected `DFS Replication`event log timestamp, and ran `dcdiag /test:dns`(all PASS) | Never panic on a `dcdiag`alert without checking event timestamps-transient boot errors stay flagged in `DFSREvent`for 24 hours even after full recovery. |
| `2026-11-23` | Phase 1 / `DC01` | Realized `DC01` was installed with Windows Server 2025 **Datacenter** Eval instead of Standard Eval | Selected Datacenter Eval during initial ISO setup | Verified full functional parity for AD DS, DNS, VSS, and Veeam Agent backups; retained `DC01` without rebuild and updated inventory | Standard vs. Datacenter Eval differs in hypervisor VM licensing density, not core AD/VSS backup behavior-verify impact before rebuilding healthy systems. |
| `2026-11-23` | Phase 2.3 / `VEEAM01` | Two administrator accounts appeared on sign-in screen (`Administrator` and `administrator`) | Typo local account `administratror` (`SID -1000`) existed alongside built-in `Administrator` (`SID -500`), both in local `Administrators` | Audited via `Get-LocalUser`/`Get-LocalGroupMember`, switched to dedicated `veeamadmin`, verified admin login, and disabled built-in `Administrator` (`-500`) | Windows usernames are case-insensitive; always inspect `Name`, `FullName`, and `SID` in PowerShell, and disable the well-known `-500` account as a hardening control. |
| `2026-11-23` | Phase 2.3 / `VEEAM01` | Veeam v13.1.2.57 installer blocked: `48.67 GB` required on `C:`, only `44.43 GB` available (40 GB expanded on Disk 0 was blocked by Recovery Partition) | Major-version installer space exceeded 60 GB OS partition; Windows Recovery Partition blocked contiguous `C:` extension | Deleted pre-install snapshot to consolidate disk, attached dedicated 80 GB thin `D:` (`VeeamData`) on host `D:\VMWARE\VM\Veeam VM`, took `Phase2.3_VEEAM01_PreInstall_DualDisk` snapshot, and redirected Veeam install/catalog/IRCache paths to `D:` | Separating Windows OS (`C:`) from Veeam binaries/catalog/cache (`D:`) prevents backup metadata from filling `C:` and avoids Recovery Partition resizing friction. |
| `2026-11-23` | Phase 2.3 / Host + `VEEAM01` | Host laptop black-screened with max fans (unresponsive, required hard reset) during Veeam install Step 7/7 | Host attempted sleep under high CPU/disk load, interrupting PostgreSQL and service initialization mid-write | Rejected booting the half-installed VM; executed `CHG-004` rollback (`Go To` `Phase2.3_VEEAM01_PreInstall_DualDisk` snapshot) and performed a clean reinstall | Never salvage an interrupted database/backup-server installation-rely on pre-change snapshots to guarantee a clean, uncorrupted baseline. |
| `2026-11-23` | Phase 2.3 / `VEEAM01` | Clean reinstall failed at Step 7/7: `Failed to start VeeamVrgSvc service` | `VEEAM01` hit 92% RAM utilization (6208 MB allocated) due to Microsoft Defender (`MsMpEng.exe`) real-time scanning plus Microsoft Edge overhead, starving service startup | Applied official Veeam KB1999 Defender exclusions (`Add-MpPreference`), terminated MS Edge in Task Manager, clicked **Retry** (completed cleanly), and verified Defender Real-Time Protection re-enabled | Always stage vendor AV/EDR exclusions (Veeam KB1999) before deployment and monitor RAM/process contention when services time out during install. |
| `2026-11-24` | Phase 2.4 / `VEEAM01` | 8 Veeam services showed red (Stopped) in Server Manager; Veeam Console failed to connect to `localhost` | Windows SCM killed slow-starting services at 30 s (`Event ID 7009`, cascading `7001` on `VeeamWebSvc`) due to 15 unused Veeam v13 cloud/hypervisor plugins contending for 6208 MB RAM and mechanical HDD I/O | Switched 15 unused plugins to `Manual` (restoring 1,539 MB of free physical RAM at idle), set `ServicesPipeTimeout` DWORD to `180000` ms, rebooted cleanly, and verified 0 failed Automatic services + TCP `9392` open | Right-sizing unused vendor plugins and tuning `ServicesPipeTimeout` eliminates boot-storm timeouts on constrained storage without affecting core backup services. |
| `2026-11-26` | Phase 2.4 / `VEEAM01` | First Veeam Console login prompted `Untrusted server certificate` on `localhost` | Expected Veeam v13 Trust-On-First-Use (TOFU) enforcement for self-signed server certificates in an isolated Workgroup | Verified exact thumbprint against `Cert:\LocalMachine\My` in PowerShell before accepting trust | Never blindly click through TLS warnings-always validate thumbprints (and deploy Enterprise PKI/AD CS certificates in production). |
| `2026-11-26` | Phase 2.4 / `REPO01` | `Unit veeamtransport.service could not be found` and `/backups` empty after initial check | Veeam deployment had not pushed Linux packages yet, and UFW lacked TCP port `6160` (`Veeam Installer Service`) alongside `6162` | Audited `dpkg -l`, `ss -tulpn`, and `/var/log/auth.log`; opened `6160/tcp` from `192.168.74.0/24` in UFW; completed Hardened Repo wizard and verified all 4 `veeam*` units (`13.1.2.57`) and TCP `6160`/`6162` | BYO Linux repositories require both `6160/tcp` and `6162/tcp`; always confirm deployment at the OS/socket/auth-log layer rather than relying on GUI status alone. |
| `2026-11-26` | Phase 2.4 / `REPO01` | Executed `mc` setup inside a `sudo su` root shell, writing `local` alias to `/root/.mc/config.json` | Root shell defaulted `$HOME` to `/root` rather than `/home/sysadmin` | Audited file ownership on `/mnt/minio` and `/etc/minio/certs`, locked `/root/.mc/config.json` to `chmod 600`, exited root shell, and validated `svc_minio_veeam` IAM denial separately | Linux `root` does not bypass S3 IAM, and keeping S3 root aliases under `/root` (`600`) actually tightens credential exposure-though per-command `sudo` preserves cleaner `auth.log` auditing. |
| `2026-11-26` | Phase 2.4 / `REPO01` → `VEEAM01` | `scp` failed with `/etc/minio/certs/public.crt: No such file or directory` when copying TLS cert to `VEEAM01` | Restrictive `minio-user` permissions on `/etc/minio/certs` (protecting `private.key`) blocked unprivileged `sysadmin` SFTP traversal | Preserved `/etc/minio/certs` permissions, staged a temporary `644` copy of only `public.crt` in `/tmp/minio-repo01.crt`, transferred via `scp`, imported to `Cert:\LocalMachine\Root`, verified HTTPS `200 OK`, and deleted `/tmp` copy | Never loosen directory permissions around TLS private keys; stage only the public certificate temporarily and clean up immediately. |
| `2026-11-26` | Phase 2.4 / `VEEAM01` + `REPO01` | Veeam S3 wizard threw `AccessDenied: Failed to create bucket (Unable to use automatic bucket provisioning)` | Intentional enforcement of least-privilege JSON IAM policy (`veeam-s3-copy-policy`), which denies `s3:CreateBucket`, `s3:DeleteBucket`, and `s3:ListAllMyBuckets` | Captured dialog as portfolio IAM proof, clicked **Yes** to disable automatic bucket provisioning, manually entered pre-created Object Lock bucket `veeam-s3-copy`, and verified metadata creation via `mc ls` | Least-privilege S3 policies intentionally reject automatic bucket creation to preserve separation of duties between Storage Engineering and Backup Operations. |
| `2026-11-29` | Phase 3 / `LINUX01` | Initial OS baseline showed `3.3 GiB` RAM allocated, `3.8 GiB` `/swap.img` consuming `7.3G (40%)` of `/`, and installer ISO still attached (`sr0`) | VM was created above the `1 GB` RAM budget, triggering Subiquity's proportional swap sizing and risking a `10.86 GB` 3-VM RAM overshoot | Disabled and deleted `/swap.img`, recreated a contiguous `1 GiB` swapfile via `dd` (`chmod 600`), detached the ISO, and reduced VM memory; `/` usage dropped to `4.5G (25%)` | Audit `free -h`, `df -hT`, and `lsblk` before snapshotting—oversized RAM at install time silently inflates swapfiles and wastes thin-disk capacity. |
| `2026-11-29` | Phase 3 / `LINUX01` | Booting after the `1024 MB` cold snapshot hit `Kernel panic - not syncing: System is deadlocked on memory` | On Ubuntu 26.04.1 LTS (`7.0.0-44-generic`), `1024 MB` (`907 MiB` usable) exhausted physical RAM while unpacking `initramfs` and starting early `systemd` units before `/swap.img` mounted | Hard-powered off VM, raised RAM to `1536 MB` (`1.5 GB`, keeping 3-VM Linux drills at `9.06 GB` under the `10 GB` ceiling), verified clean boot (`systemctl is-system-running` = `running`, `985 MiB` available), and replaced the stale `1024 MB` `Phase3.1_LINUX01_Base_OS` snapshot | Always replace VMware snapshots after changing hardware specs (snapshots store `.vmx` RAM values) and leave early-boot headroom above `initramfs` expansion size. |
| `2026-11-29` | Phase 3 / `LINUX01` | Workload files inside `/srv/appdata/{config,db,exports}` inherited `sysadmin:sysadmin` (`-rw-r-----`) instead of `sysadmin:www-data` | Recursive `chown -R sysadmin:www-data` was executed before file creation without setting the directory `setgid` bit, blocking Nginx group read access | Ran `sudo chgrp -R www-data /srv/appdata` and `sudo chmod g+s` on `/srv/appdata` and subdirectories; re-verified `sha256sum -c` (4/4 `OK` unchanged) | Apply `setgid` (`g+s`) on shared Linux service directories so newly created files automatically inherit the service group without altering file hashes. |
| `2026-11-29` | Phase 3 / `LINUX01` | `veeamconfig --version` returned `Permission denied` on `veeamservice.sock`, and initial `lsmod` showed no `blksnap` module loaded | `/var/tmp/veeam/socket/veeamservice.sock` is root-restricted by design, and Veeam v13 loads `veeamblksnap`/`bdevfilter` on demand rather than immediately after push | Verified CLI via `sudo veeamconfig --version` (`v13.1.2.11`), confirmed `blksnap/13.1.2.11` installed in `dkms status` for `7.0.0-44-generic`, and validated live loading via `sudo modprobe veeamblksnap` (`bdevfilter` bound, refcount `1`) | Proactively test DKMS compilation and `modprobe` before scheduling the first Linux backup job rather than discovering kernel-module mismatches during a live backup window. |
| `2026-12-02` | Host Migration / Laptop 2 + `REPO01` | VMware Workstation froze during boot with `unrecoverable error: (svga) VERIFY bora\mks\backends\vulkan\vkrSwapchain.c:371` | Known VMware Workstation Vulkan swapchain presentation crash on AMD Radeon integrated GPU drivers (`Lenovo 82XM` Ryzen 7 5825U) | Force-closed hung VMware processes, cleared stale `.lck` folders, added `mks.enableVulkanPresentation = "FALSE"` globally to `%APPDATA%\VMware\config.ini`, and unchecked 3D acceleration on Linux server VMs | Apply global `config.ini` graphics workarounds when migrating VMs across different host GPU vendors and disable 3D acceleration on headless server guests. |
| `2026-12-02` | Host Migration / `REPO01` | Power-on blocked with `File not found: D:\VMWARE\VM ISOs\REPO01-Data.vmdk` (broken snapshot parent chain) | Original 50 GB `/backups` base VMDK was stored outside the VM folder inside Laptop 1 `VM ISOs` and permanently deleted; `scsi0:1` delta (`REPO01-Data-000002.vmdk`) and `REPO01.vmsd` still referenced it | Backed up `REPO01.vmx`, stripped `scsi0:1.*`, detached broken snapshot tree (`REPO01.vmsd` → `REPO01.vmsd.bak`), attached self-contained 50 GB thin split `REPO01-Backups-50G.vmdk` on `SCSI 0:1`, booted once via GRUB `systemd.mask=backups.mount`, partitioned GPT `/dev/sdb1`, formatted XFS (`bsize=4096, reflink=1, crc=1`) with exact `/etc/fstab` UUID `5b7021af-7b55-45ff-a539-9497877b2412`, verified clean reboot auto-mount, reapplied `veeamrepo:veeamrepo` (`700`), verified Veeam rescan, and took fresh cold snapshot `Phase2.4_REPO01_Hardened_PC2_Rebuilt` | Keep all secondary VMDKs strictly inside their parent VM directory, and document filesystem UUIDs in `config-reference.md` so empty backup LUNs can be rebuilt cleanly without editing `/etc/fstab` or breaking SSH/sudo hardening locks. |
| 2026-12-07 | Phase 4 / `VEEAM01` | Configuration Backup failed with `Cannot create config backup without encryption enabled`. | Veeam v13 blocks unencrypted `.bco` exports by default because configuration backups store credential references and infrastructure metadata. | Enabled AES backup file encryption with a dedicated passphrase and verified clean `.bco` execution (confirmed AWS/Azure plugin warning is an expected side effect of `CHG-005` service tuning). | Always enable configuration backup encryption during initial baseline and store the recovery passphrase offline separately from the backup server. |
| 2026-12-07 | Phase 4 / `DC01` | `PG-Windows-DC` agent push failed (`failed to connect to remote components`); `net use \\dc01.lab.internal\ADMIN$` returned `System error 1326`. | `DC01` Domain firewall blocked WMI, Remote Service Management, and Veeam deployment/transport ports (`6160`, `6162`, `2500-3300/tcp`), and `LAB\svc_veeam_backup` failed SMB authentication. | Created least-privilege Domain firewall rules (`6160/tcp` from `VEEAM01`; `6162` and `2500-3300/tcp` from `VEEAM01`/`REPO01`), enabled WMI and Remote Service Management, reset `LAB\svc_veeam_backup` (`PasswordNeverExpires`, `ChangePasswordAtLogon = $false`), proved `ADMIN$` via `net use`, and updated Veeam Credential Manager. | Isolate Workgroup-to-Domain deployment failures layer by layer (SMB `ADMIN$` auth first, then firewall rules) before debugging the Veeam installer. |
| 2026-12-07 | Phase 4 / `DC01` | `VeeamDeploySvc` hung in `StartPending` after `VeeamVolumeCT` reboot; TCP `6160` not listening; `taskkill` failed on zombie PID `2576` while `sc.exe start` returned error `1056`. | `C:\ProgramData\Veeam\Backup\Svc.VeeamInstaller.log` stalled 1 second after boot (`Checking for service 'VeeamDeploySvc' dependency updates`) because `AUTO_START` collided with `NTDS`, `DNS`, and `Winmgmt` during early boot on a 1-vCPU DC, wedging the SCM handle. | Switched `VeeamDeploySvc` to Automatic (Delayed Start) via `sc.exe config VeeamDeploySvc start= delayed-auto` and performed one controlled reboot to flush the zombie SCM handle. | Configure non-core agent installer services on constrained Domain Controllers as Delayed Auto-Start so AD DS and WMI finish booting first. |
| 2026-12-07 | Phase 4 / `VEEAM01` | Enabling global MFA failed with an error stating security groups cannot be used with MFA. | Default local `Administrators` security group remained in **Users and Roles**; Veeam v13 requires 1:1 named user accounts for TOTP secret binding and audit non-repudiation. | Created standard local accounts (`veeam_operator`, `veeam_sec_officer`), added all 3 named users (`veeamadmin`, `veeam_operator`, `veeam_sec_officer`) before removing the `Administrators` group, enrolled Microsoft Authenticator TOTP on `veeamadmin`, and enabled 7-day Four-Eyes Authorization. | Always register individual named Backup Administrator accounts before removing default security groups to avoid locking out the backup console. |
| 2026-12-07 | Phase 4 / `REPO01` | `sudo rm -rf /backups/Backup-Win-DC01/dc01.lab.internal/*.vbk` exited silently without printing `Operation not permitted`. | Unprivileged `sysadmin` Bash expanded the `*.vbk` glob inside the `chmod 700` `veeamrepo`-owned directory prior to `sudo` elevation, passing literal `*.vbk` to `rm -rf` where `-f` ignored the nonexistent filename. | Targeted the exact single-quoted `.vbk` file path under `sudo rm -rf`, confirming genuine Linux kernel enforcement (`Operation not permitted` in `0s`). | Never rely on unquoted shell wildcards inside `chmod 700` directories when validating immutability under `sudo`; verify explicit kernel rejection output. |
| 2026-12-10 | Phase 5 / REPO01 | `Backup-Win-DC01` finished with warning: `A problem occurred during setting the immutable flag: repository time shift detected, immutability flag cannot be set. Please refer to KB4482`; `lsattr /backups/Backup-Win-DC01/` showed all dashes. | `REPO01` was powered off for ~3 days since Phase 4 (`2026-12-07`), exceeding `veeamimmurepo`'s 24-hour (`86400s`) anti-tamper `timeLog` delta and creating an immutable `/etc/veeam/immureposvc/retainLock` file; `lsattr` without recursion also only inspects subdirectories/metadata rather than nested `.vbk`/`.vib` files. | Verified NTP sync (`timedatectl status`), cleared `retainLock` on `REPO01` local console (`sudo chattr -i /etc/veeam/immureposvc/retainLock && sudo rm -f /etc/veeam/immureposvc/retainLock`), restarted `veeamtransport.service` to refresh `timeLog`, reran `Backup-Win-DC01` (`0` warnings/errors), and confirmed `i` flags on all 4 `.vbk`/`.vib` files via `sudo find ... -exec lsattr {} +`. | Hardened Linux Repository time-shift locks protect against ransomware clock-skew attacks—verify NTP integrity and clear `retainLock` via local console rather than disabling Time Shift Protection, and always inspect immutability recursively on `.vbk`/`.vib` files. |
| 2026-12-10 | Phase 5 / LINUX01 | `ufw insert 1 deny from 192.168.74.0/24 ... port 6162` printed `Skipping inserting existing rule`, and blocking only `6162/tcp` or only `2500:3300/tcp` still allowed `Backup-Lin-LINUX01` to succeed. | UFW deduplicates rules by identical source/port tuple regardless of `ALLOW`/`DENY`, and Veeam Agent v13 automatically fails over between dynamic data channels (`2500:3300/tcp`) and single-port transport (`6162/tcp`) while using outbound `VEEAM01:10006` for control. | Scoped host rules distinctly (`192.168.74.20` and `192.168.74.30`) and blocked both `6162/tcp` and `2500:3300/tcp` simultaneously to trigger deterministic `system:110` timeout on `192.168.74.30:2500`, then deleted all 5 temporary rules cleanly. | Understand UFW tuple deduplication and Veeam v13's multi-channel transport failover (`10006` control, `6162` transport, `2500:3300` data mover) before diagnosing partial firewall drops. |
| 2026-12-10 | Phase 5 / REPO01 & VEEAM01 | `REPO01-Hardened-XFS` rescan warned `Failed to synchronize REPO01-Hardened-XFS Details: Permission denied`; `Get-VBRBackupRepository` failed in PowerShell 5.1 (`requires minimum version 7.6`), and `Connect-VBRServer` failed in PowerShell 7 (`Unable to connect to mfa enabled user account`). | `chmod 700` on root-owned `/backups/.inc003_captest` blocked unprivileged `veeamrepo` traversal during rescan; Veeam v13 moved `Veeam.Backup.PowerShell` to PowerShell 7.6+ and enforces KB4535 blocking scripted PowerShell auth for MFA-enabled accounts (`veeamadmin`). | Adjusted test directory permissions to `chmod 755`/`644` (rescan returned green `Success`), validated capacity natively via Veeam Console + `REPO01` `df -hT`, and retained MFA without exemptions—confirming Phase 6 automation must authenticate via read-only `VEEAM01\veeam_viewer` against the Veeam REST API. | Never weaken MFA on `Backup Administrator` accounts to force legacy PowerShell connections; separate interactive MFA admin access from read-only REST API telemetry accounts. |
| 2026-12-10 | Phase 5 / REPO01 & VEEAM01 | Re-enabling `Copy-Offsite-MinIO-S3` post-Phase-5 triggered live Veeam warning: `Backup repository is getting low on free space 4.6GB`. | Mirroring ~`5.6 GB` of Phase 5 incrementals pushed `/mnt/minio` (`/dev/sdc1`, 30 GB XFS) from `64%` (`11.9 GB` free) to `84%` (`4.6 GB` free / `15.4%`), crossing Veeam's newly raised `20%` (`6.0 GB`) warning threshold while Phase 4 `COMPLIANCE` Object Lock prevents early deletion. | Verified live threshold detection (`df -hT /mnt/minio` = `84%`), kept the `20%` alert policy active for Phase 6 dashboard visibility, and paused `Copy-Offsite-MinIO-S3` until Phase 4 7-day WORM retention expires (`~2026-12-14`). | Immutable S3 `COMPLIANCE` buckets amplify capacity pressure during ad-hoc test runs—monitor free headroom closely and pause copy jobs during non-production drills. |
