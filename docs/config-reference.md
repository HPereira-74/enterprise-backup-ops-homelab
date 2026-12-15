# Infrastructure Config, Paths, Services & Snapshot Reference (As of Phase 6)

> Companion technical reference for the **Enterprise Backup Operations, Incident Response & Automation Lab**. Stores exact service names, filesystem paths, certificates, repository parameters, and verified portfolio evidence omitted from the high-level Master Runbook.

## 0. Physical Host Tuning (Laptop 2 — Lenovo 82XM, Locked Hypervisor Host)

* **Hardware Baseline:** AMD Ryzen 7 5825U (8C/16T) | 16 GB installed / 13.84 GB usable RAM (~2.16 GB AMD Radeon iGPU hardware-reserved) | `WD PC SN5000S` 1 TB NVMe SSD (`Healthy`, `C:` `951.65 GB`, `621.85 GB` free post-migration).
* **Host Storage Layout (`C:\VMWARE\VM\`):**
  * VMs: `Windows Server VM` (`DC01`), `VEEAM01 VM` (`VEEAM01`), `REPO01 VM` (`REPO01`), `LINUX01 VM` (`LINUX01`).
  * Auxiliary: `C:\VMWARE\VM\VM ISOs`, `C:\VMWARE\VM\Reports`.
* **Docs & Git Workstation (Laptop 1):** `D:\Projects\enterprise-backup-ops-homelab` (GitHub Desktop, VS Code, documentation, and screenshot archive) + cold VM fallback under `D:\VMWARE\VM\`.
* **VMware Workstation & Host Tuning:**
  * Global Vulkan fix (`%APPDATA%\VMware\config.ini`): `mks.enableVulkanPresentation = "FALSE"` (resolves AMD Radeon `vkrSwapchain.c:371` SVGA crash).
  * Memory preferences: Reserved memory `9.5–10.0 GB`; **Allow some virtual machine memory to be swapped** enabled.
  * Guest Display & Media hygiene: **Accelerate 3D graphics** unchecked on `REPO01` and `LINUX01`; all virtual CD/DVD ISOs disconnected across all 4 VMs.
  * Windows Security exclusion: Folder exclusion added for `C:\VMWARE\VM`.
  * Virtual Network (`VMnet8` NAT): Subnet `192.168.74.0/24`, Gateway `192.168.74.2`, DHCP `192.168.74.128–192.168.74.254` (`VMnet1` unused).
* **Verified Track A Stress Baseline (~10.06 GB, 2-min concurrent load):** CPU 19% peak / 6.2% avg | RAM 12.79 GB (92.4% peak) / 26.7% commit | NVMe 42% peak / 9.5% avg, 0 queue, 170.6 MB/s peak.

## 1. VEEAM01 (`192.168.74.20` — Workgroup, Windows Server 2025 Standard Eval)

* **Installed Build & License:** Veeam Backup & Replication `13.1.2.57` (Veeam Data Platform Premium Evaluation — 27 days remaining as of `2026-11-26`).
* **Active Admin Account:** `VEEAM01\veeamadmin` (built-in `Administrator` `SID -500` disabled).
* **Custom Data Paths (Dedicated 80 GB Thin `D:` — `VeeamData`):**
  * Installation folder: `D:\Program Files\Veeam\Backup and Replication\`
  * Guest file system catalog: `D:\VBRCatalog`
  * Instant Recovery cache: `D:\IRCache`
  * Default Backup Repository: `D:\Backup` (80 GB capacity)
* **Local Name Resolution (`C:\Windows\System32\drivers\etc\hosts`):**
  * `192.168.74.30 repo01.lab.internal repo01`
  * `192.168.74.40 linux01.lab.internal linux01` *(keeps agent management working while `DC01` is powered off)*
* **Registered Protection Groups:**
  * **`PG-Linux-Production`:** Individual computers | Member: `linux01.lab.internal` (`192.168.74.40`) | Distribution Server: `VEEAM01` | Auto-install/auto-update enabled, auto-reboot disabled | Status: `Online`, Backup agent: `Installed` (`v13.1.2.11`).
* **Windows SCM & Antivirus Tuning:**
  * `HKLM:\SYSTEM\CurrentControlSet\Control\ServicesPipeTimeout` = `180000` (DWORD, milliseconds).
  * Microsoft Defender KB1999 exclusions applied via `Add-MpPreference` across `D:\Program Files\Veeam`, `D:\VBRCatalog`, `D:\IRCache`, `C:\Program Files\Veeam`, `C:\Program Files (x86)\Veeam`, `C:\Program Files\Common Files\Veeam`, `C:\Program Files (x86)\Common Files\Veeam`, `C:\Program Files\PostgreSQL`, `C:\ProgramData\Veeam`, `C:\Windows\Veeam`, `C:\Windows\Temp\VeeamBackup`, `C:\Windows\Temp\VeeamBackupTemp`; Real-Time Protection confirmed enabled.
* **15 Unused Veeam v13 Platform Services Set to `Manual`** *(note: re-enable `VeeamKastenSvc` if running Phase 7)*:
  * `VeeamAWSSvc`, `VeeamAzureSvc`, `VeeamGCPSvc`, `VeeamAHVSvc`, `VeeamHyperCoreSvc`, `VeeamHpeMorpheusVmeSvc`, `VeeamKVMSvc`, `VeeamPl9Svc`, `VeeamPVESvc`, `VeeamVrgSvc`, `VeeamXenSvc`, `VeeamBackupCdpSvc`, `VeeamCloudSvc`, `VeeamNFSSvc`, `VeeamKastenSvc`.
* **TLS Trust:**
  * Verified `VEEAM01` localhost certificate thumbprint in `Cert:\LocalMachine\My`.
  * Imported `REPO01` MinIO public cert (`C:\Temp\minio-repo01.crt`) into `Cert:\LocalMachine\Root`.
* **Registered Veeam Backup Repositories:**
  * **`REPO01-Hardened-XFS`:** Hardened Linux Repository | Host: `repo01.lab.internal` | Path: `/backups` | Capacity: `49.9 GB` | XFS Fast Clone enabled | 7-day immutability | Mount Server: `VEEAM01` (`D:\IRCache`).
  * **`REPO01-MinIO-S3-Immutable`:** S3-Compatible Object Storage (`S3-integrated`) | Endpoint: `https://repo01.lab.internal:9000` | Region: `us-east-1` | Gateway: `VEEAM01` | Credentials: `svc_minio_veeam` | Bucket: `veeam-s3-copy` (manual, Object Lock enabled) | Folder: `veam-backups` *(exact live spelling — metadata under `Veeam/Backup/veam-backups/`)* | Capacity: `29.9 GB` | 7-day immutability.

### Phase 4 Protection Groups, Backup Jobs & Configuration Backup

* **Windows Protection Group (`PG-Windows-DC`):** Manages `dc01.lab.internal` (`192.168.74.10`) using `LAB\svc_veeam_backup`; Veeam Agent for Microsoft Windows `v13.1.2.812` installed with `VeeamVolumeCT` CBT driver active and automatic reboot disabled.
* **Encrypted Configuration Backup:** AES encryption enabled on `.bco` exports with dedicated offline passphrase; verified clean execution (AWS/Azure plugin warning expected per `CHG-005`).
* **Job 1 (`Backup-Win-DC01`):** Windows Agent Backup (Server, Managed by backup server), Entire computer, target `REPO01-Hardened-XFS`, 7-day retention, Forward Incremental + Saturday Synthetic Full, Application-Aware Processing (VSS — Require successful processing + Process transaction logs), scheduled Daily at `22:00` (24h RPO).
* **Job 2 (`Backup-Lin-LINUX01`):** Linux Agent Backup (Server, Managed by backup server), Entire computer (`veeamblksnap`/`bdevfilter`), target `REPO01-Hardened-XFS`, 7-day retention, Forward Incremental + Saturday Synthetic Full, scheduled Daily at `22:30` (staggered 30m window, 24h RPO).
* **Copy Job (`Copy-Offsite-MinIO-S3`):** Immediate copy (mirroring) for `Backup-Win-DC01` and `Backup-Lin-LINUX01`, target `REPO01-MinIO-S3-Immutable` (`veeam-s3-copy` / `veam-backups`), 7-day retention, Direct transfer, continuous schedule.
* **Global Storage Alerting & Post-Phase-5 Capacity State (`2026-12-10`, `CHG-009`):**
  * Veeam Console **Options -> Notifications -> Backup storage**: `Warn me when free disk space is below` raised from `10%` to **`20%`** (aligns live console alerting with `>80%` threshold monitoring).
  * `REPO01-Hardened-XFS` (`/dev/sdb1` -> `/backups`, `50G` XFS): **`53%` used** (`23.7 GB` free of `49.9 GB` in Veeam Console).
  * `REPO01-MinIO-S3-Immutable` (`/dev/sdc1` -> `/mnt/minio`, `30G` XFS): **`84%` used** (`4.6 GB` free of `29.9 GB` after mirroring Phase 5 incrementals; `Copy-Offsite-MinIO-S3` paused post-sync to preserve 7-day `COMPLIANCE` Object Lock headroom until ~`2026-12-14`).
  * Veeam v13 PowerShell note: `Veeam.Backup.PowerShell` requires PowerShell `7.6+` (`pwsh.exe`) and enforces `KB4535` (blocks `Connect-VBRServer` for MFA-enabled `VEEAM01\veeamadmin`), validating Phase 6's read-only REST API collector architecture (`VEEAM01\veeam_viewer`).

### Control-Plane IAM Hardening (RBAC, MFA & Four-Eyes)

* **Security Group Removal:** Default local `Administrators` security group removed from Veeam **Users and Roles**.
* **Named RBAC Accounts:**
  * `VEEAM01\veeamadmin` -> **Backup Administrator** (Microsoft Authenticator TOTP MFA enrolled and verified).
  * `VEEAM01\veeam_operator` -> **Backup Operator** (standard local user; no OS `Administrators` membership).
  * `VEEAM01\veeam_sec_officer` -> **Security Administrator** (standard local user; no OS `Administrators` membership; Four-Eyes approver).
* **Authorization Policy:** Global TOTP MFA enabled; **Four-Eyes Authorization** enabled (`Require additional approval for sensitive operations`, `7`-day automatic rejection).
  * `VEEAM01\veeam_viewer` -> **Veeam Backup Viewer** (standard local user; no OS `Administrators` membership; flagged as **Service Account** and approved via `VEEAM01\veeam_sec_officer` Four-Eyes workflow for non-interactive read-only REST API telemetry while global TOTP MFA remains enforced on human accounts).

### Phase 6 Read-Only REST API & Automation Telemetry (2026-12-14, CHG-010)

* **REST API Service & Spec:** `VeeamBackupRESTSvc` (`Veeam Backup Server RESTful API Service`, `Status: Running`, `StartType: Automatic`) listening on `TCP 9419`; OpenAPI specs under `D:\Program Files\Veeam\Backup and Replication\Backup\RestApiService\specs\` supporting up to **`x-api-version: 1.3-rev1`**.
* **Scoped Firewall Rule (`VEEAM01`):** `Veeam-REST-API-9419-Jumpbox` (`Direction: Inbound`, `TCP 9419`, `RemoteAddress: 192.168.74.1`, `Action: Allow`) restricting API polling strictly to the Laptop 2 VMnet8 management host.
* **Read-Only Telemetry Endpoints Verified (`1.3-rev1`):** `POST /api/oauth2/token`, `GET /api/v1/jobs/states`, `GET /api/v1/backupInfrastructure/repositories/states`, `GET /api/v1/backupInfrastructure/repositories`, `GET /api/v1/restorePoints`, and `GET /api/v1/sessions`. Negative RBAC check (`POST /api/v1/jobs/{id}/stop`) verified **`HTTP 403 Forbidden`**.
* **Automation Stack & Live Snapshot Metrics:** Python `3.15.3` (100% standard library, zero third-party `pip` packages) in `automation/backup_health_report.py`; untracked `.env` retained exclusively on Laptop 2 (`C:\VMWARE\VM\Reports\phase6-automation\.env`, parsed with `utf-8-sig`); sanitized JSON committed at `automation/sample_telemetry.json`; standalone HTML dashboard (`23,899` bytes, zero external CDNs) deployed to `https://hpereira-74.github.io/enterprise-backup-ops-homelab/` via `.github/workflows/health-report-pages.yml` (`Ruff 0.17.7` + offline smoke test + GitHub Pages).
* **Live Captured Posture (`2026-12-14 11:52:11 UTC`):** `2/3` jobs Success (`Backup-Win-DC01`, `Backup-Lin-LINUX01`), `1` Warning/Disabled (`Copy-Offsite-MinIO-S3` in controlled pause), `REPO01-Hardened-XFS` at `52.5%` (`23.7 GB` free / `49.9 GB`, `7d` XFS `+i` + Fast Clone), `REPO01-MinIO-S3-Immutable` at `84.6%` Amber Warning (`4.6 GB` free / `29.9 GB`, `7d` S3 `COMPLIANCE`), and `18/18 Clean` restore points (`7` DC01, `11` LINUX01).

## 2. REPO01 (`192.168.74.30` — Ubuntu 24.04 LTS Server, Standalone)

* **Disk Layout & Persistent UUID Mounts (`/etc/fstab`):**
  * `/dev/sda` (20 GB): Ubuntu 24.04 LTS OS (`/`).
  * `/dev/sdb1` (50 GB GPT, XFS `bsize=4096`, `reflink=1`, `crc=1`, self-contained VMDK `C:\VMWARE\VM\REPO01 VM\REPO01-Backups-50G.vmdk` on `SCSI 0:1`): `UUID=5b7021af-7b55-45ff-a539-9497877b2412` → `/backups` (`defaults,noatime`, owner `veeamrepo:veeamrepo`, mode `700`; rebuilt under `CHG-007` with legacy snapshot tree detached to `REPO01.vmsd.bak`).
  * `/dev/sdc1` (30 GB GPT, XFS label `MINIO_DATA`, `bsize=4096, reflink=1, crc=1`): `UUID=adf92ac4-e3f7-4b0d-8cfc-728ceb1f73dd` → `/mnt/minio` (`defaults,noatime`).
  * Config backups: `/etc/fstab.bak` (Phase 2.2) and `/etc/fstab.bak.phase24` (Phase 2.4).
* **Local Name Resolution (`/etc/hosts`):**
  * `192.168.74.30 repo01.lab.internal repo01`
* **Veeam Linux Components (`v13.1.2.57`):**
  * `.deb` packages: `veeamdeployment`, `veeamtransport`.
  * Active systemd units: `veeamdeployment.service` (`:6160`), `veeamenvironment.service`, `veeamimmurepo.service`, `veeamtransport.service` (`:6162`, running in `--enable-restricted-mode`).
* **MinIO AIStor Free, TLS & S3 IAM:**
  * Official MinIO AIStor Free `.deb` + `mc` CLI (`/usr/local/bin/mc`).
  * License file: `/opt/minio/minio.license` (`chmod 600`, owned by `minio-user`).
  * 4096-bit OpenSSL SAN certificate: `/etc/minio/certs/public.crt` and `/etc/minio/certs/private.key` (`chmod 600`), SANs: `DNS:repo01.lab.internal`, `DNS:repo01`, `IP:192.168.74.30`; registered in Ubuntu CA trust via `update-ca-certificates`.
  * Environment config: `/etc/default/minio` (`chmod 640`, `root:minio-user`) — S3 API bound to `:9000`, Web Console restricted strictly to loopback (`127.0.0.1:9001`).
  * `mc` root alias config: `/root/.mc/config.json` (`chmod 600`).
  * Bucket: `veeam-s3-copy` (Versioning + Object Lock enabled).
  * Service Account & Policy: `svc_minio_veeam` bound to `veeam-s3-copy-policy` (scoped strictly to `veeam-s3-copy` and `veeam-s3-copy/*`; bucket creation/deletion, list-all-buckets, and admin APIs implicitly denied).
* **Final Hardening Lock & Verified Port Matrix:**
  * `veeamrepo` removed from `sudo` (`gpasswd -d veeamrepo sudo`).
  * UFW (`default deny incoming`, scoped to `192.168.74.0/24`): TCP `6160` (Veeam Installer), TCP `6162` (Veeam Data Mover), TCP `2500:3300` (Veeam Data Transfer), TCP `9000` (MinIO S3 API). UFW TCP `22` deleted.
  * SSH permanently disabled (Ubuntu 24.04 socket-activation hardening): both `ssh.socket` and `ssh.service` are `inactive` and `disabled`. Admin access is VMware Workstation local console only.
  * Verified from `VEEAM01` (`Test-NetConnection repo01.lab.internal`): Port `22` = `False`, `6160` = `True`, `6162` = `True`, `9000` = `True`.

## 3. LINUX01 (`192.168.74.40` — Ubuntu 26.04.1 LTS Server, Standalone)

* **Hardware, OS & Kernel:**
  * VM Path: `C:\VMWARE\VM\LINUX01 VM` | 1 vCPU, 1536 MB (1.5 GB) RAM, 20 GB thin split VMDK (`/dev/sda`).
  * OS: `Ubuntu 26.04.1 LTS` | Active Kernel: `Linux 7.0.0-44-generic` | Time Zone: `Europe/Lisbon (WET, +0000)` (NTP synced).
  * Filesystem & Swap: `/dev/sda2` `ext4` (`20G`, non-LVM, mounted at `/`) + `/swap.img` (`1.0 GiB`, `chmod 600`).
  * Local Name Resolution (`/etc/hosts`): static mappings for `dc01` (`.10`), `veeam01` (`.20`), `repo01` (`.30`), and `linux01` (`.40`) under `lab.internal`.
* **Production Workload (Nginx + `/srv/appdata`):**
  * Web Server: `nginx/1.28.3 (Ubuntu)` | Site Config: `/etc/nginx/sites-available/labcorp-portal` (enabled via `/etc/nginx/sites-enabled/labcorp-portal`; `default` removed) | Web Root: `/var/www/labcorp-portal/index.html` (`HTTP/1.1 200 OK` on `80/tcp`).
  * Protected Data Path: `/srv/appdata/{config,db,exports}` | Ownership: `sysadmin:www-data` | Permissions: directories `drwxr-s---` (`2750`, `setgid`), files `-rw-r-----` (`640`).
  * SQLite Dataset: `/srv/appdata/db/labcorp_ops.db` (`PRAGMA integrity_check` = `ok`; `protected_assets` table with 4 rows exported to `/srv/appdata/exports/protected_assets.csv`).
* **Independent SHA-256 Baseline Manifest (`/home/sysadmin/appdata_baseline.sha256`, `chmod 444`):**
  * `f488b84d9be3ec76fd1a22ddfddbc5cb18caea74747254e13fed196195039bcc  /srv/appdata/config/app.conf`
  * `34007c9e2b0d3f948e16c3bc564ff9399c1f91c65a383ad6cf94ed81597a40f5  /srv/appdata/config/retention_policy.json`
  * `6b20d99705394af8fe070b76d3c43f1ba923bb4faba944a4daf8f6ed5cdf9998  /srv/appdata/db/labcorp_ops.db`
  * `554160ef0b728f5bce18e7f6b34484963d23dd694bf4df0045b4e2e3620b3b38  /srv/appdata/exports/protected_assets.csv`
* **UFW Firewall Rules (Default Deny Incoming, Allow Outgoing):**
  * `22/tcp` from `192.168.74.0/24` (Lab SSH Admin & Veeam Push)
  * `80/tcp` from `192.168.74.0/24` (LabCorp Nginx HTTP)
  * `6160/tcp` from `192.168.74.20` (Veeam Installer Service from `VEEAM01`)
  * `6162/tcp` from `192.168.74.0/24` (Veeam Transport / Data Mover)
  * `2500:3300/tcp` from `192.168.74.0/24` (Veeam Data Transfer Channels)
* **Veeam Agent for Linux & Kernel Modules:**
  * Protection Group: `PG-Linux-Production` (`VEEAM01`) | Agent CLI Version: `v13.1.2.11`.
  * Installed `.deb` Packages: `veeam` (`13.1.2.11`), `veeam-libs` (`13.1.2.11`), `blksnap` (`13.1.2.11`), `veeamdeployment` (`13.1.2.57`), `veeamtransport` (`13.1.2.57`), plus prerequisite `linux-headers-7.0.0-44-generic`, `dkms`, `build-essential`.
  * DKMS & Modules: `blksnap/13.1.2.11` installed for `7.0.0-30-generic` and `7.0.0-44-generic` (`x86_64`); `veeamblksnap.ko.zst` and `bdevfilter.ko.zst` verified live-loaded via `modprobe`.
  * Active systemd Units & Sockets: `veeamservice.service`, `veeamdeployment.service` (`:6160`), `veeamtransport.service` (`:6162`), `veeamenvironment.service`, `veeamimmurepo.service` (`veeamnetfsmount.service` inactive/dead as expected).

## 4. DC01 (`192.168.74.10`) Backup Integration Baseline

* **VM Hardware Specs:** 1 vCPU (1 processor, 1 core), 2.5 GB RAM (`2559 MB`), 60 GB thin disk (`58.3 GB` `C:` volume), Windows Server 2025 (24H2, Build `10.0.26100`).
* **Scoped Domain Firewall Rules:** Inbound TCP `6160` restricted to `VEEAM01` (`192.168.74.20`); inbound TCP `6162` and `2500-3300` restricted to `VEEAM01` and `REPO01` (`192.168.74.30`); WMI and Remote Service Management enabled on Domain profile.
* **Service Account & Agent Services:** `LAB\svc_veeam_backup` (`PasswordNeverExpires`, `ChangePasswordAtLogon = $false`) verified via `ADMIN$`; Veeam Agent `v13.1.2.812` + `VeeamVolumeCT.sys` (`Running` / `Boot`); `VeeamDeploySvc` set to Delayed Auto-Start (`sc.exe config VeeamDeploySvc start= delayed-auto`) to avoid boot-time SCM/WMI contention with `NTDS`/`DNS` on 1 vCPU.

## 5. VMware Workstation Cold Snapshot Catalog

| VM | Snapshot Name | State Captured |
| :--- | :--- | :--- |
| `DC01` | `Phase1.1_Clean_DC01_Promoted` | Promoted `lab.internal` DC, Forward/Reverse DNS, `LabCorp` OUs/users/groups, 2.5 GB RAM |
| `REPO01` | `Phase2.4_REPO01_Hardened_PC2_Rebuilt` | Post-migration Laptop 2 baseline (`CHG-007`): Phase 2.4 locked OS (`ssh.socket`/`ssh.service` disabled, `veeamrepo` sudo revoked, UFW locked) + intact 30 GB `/mnt/minio` MinIO AIStor Free (HTTPS + Object Lock + IAM) + rebuilt self-contained 50 GB `/backups` XFS (`REPO01-Backups-50G.vmdk`, original UUID, `reflink=1`, `700`). *(Replaces retired `Phase2.2_REPO01_XFS_Ready` and `Phase2.4_REPO01_Hardened_MinIO_Locked` detached via `REPO01.vmsd.bak`.)* |
| `VEEAM01` | `Phase2.3_VEEAM01_PreInstall_DualDisk` | Clean Win2025 Standard Eval, `veeamadmin` active (`-500` disabled), dual-disk (`C:` + 80 GB `D:`), pre-Veeam install |
| `VEEAM01` | `Phase2.4_VEEAM01_Repos_Registered` | Veeam `13.1.2.57` on `D:`, 15 plugins tuned, `ServicesPipeTimeout=180000`, both `REPO01` repos registered & rescanned, reverted to `6208 MB` RAM |
| `LINUX01` | `Phase3.1_LINUX01_Base_OS` | Ubuntu 26.04.1 LTS (`7.0.0-44-generic`), `192.168.74.40`, `1.5 GB` RAM, `20 GB` `ext4` + `1 GiB` swap, NTP, `open-vm-tools`, UFW `22/tcp` |
| `LINUX01` | `Phase3_LINUX01_Agent_Deployed` | `nginx/1.28.3`, `/srv/appdata` (`sysadmin:www-data`, `setgid`), external SHA-256 manifest, UFW Veeam rules, Veeam Agent `v13.1.2.11` + `blksnap` verified |
| `VEEAM01` | `Phase3_VEEAM01_PG_Linux_Ready` | `linux01.lab.internal` added to `hosts` and `PG-Linux-Production` with Veeam Agent `v13.1.2.11` deployed (`Online`/`Installed`) |
| `DC01` | `Post-Phase4-32110-DR-Verified` | (`2026-12-07`, Cold) Agent `v13.1.2.812`, `VeeamVolumeCT` active, scoped Domain firewall rules, `VeeamDeploySvc` `delayed-auto`, Fire Drill 2 AD restore verified |
| `VEEAM01` | `Post-Phase4-32110-DR-Verified` | (`2026-12-07`, Cold) Encrypted `.bco`, 3 backup/copy jobs green, 3-tier named RBAC + Microsoft Authenticator TOTP MFA + 7-day Four-Eyes enabled |
| `REPO01` | `Post-Phase4-32110-DR-Verified` | (`2026-12-07`, Cold) `DC01` + `LINUX01` immutable XFS chains (42% used) + MinIO `COMPLIANCE` S3 copy (`31,677` objects, 64% used), Fire Drill 1 verified |
| `LINUX01` | `Post-Phase4-32110-DR-Verified` | (`2026-12-07`, Cold) `Backup-Lin-LINUX01` Active Full + CBT Incremental verified, Fire Drill 3 `/srv/appdata` FLR + `4/4 OK` SHA-256 verified |
| `VEEAM01` | `Post-Phase6-API-Automation-Verified` | (2026-12-14, Cold) `VeeamBackupRESTSvc` active on `9419/tcp` (`1.3-rev1`), `VEEAM01\veeam_viewer` Backup Viewer Service Account approved via Four-Eyes (`403` mutation proof), scoped `Veeam-REST-API-9419-Jumpbox` (`192.168.74.1`) firewall rule, global 20% storage threshold, `Copy-Offsite-MinIO-S3` paused |
| `REPO01` | `Post-Phase6-API-Automation-Verified` | (2026-12-14, Cold) Post-Phase-5/6 hardened state (`ssh.socket`/`ssh.service` disabled, zero SSH telemetry), `/backups` XFS at `52.5%` (`23.7 GB` free, `7d` `+i` intact) and `/mnt/minio` S3 at `84.6%` (`4.6 GB` free, `7d` `COMPLIANCE` lock intact) |

## 6. Verified Portfolio Screenshot Index (Phases 1–6)

All curated portfolio captures live under `assets/screenshots/` and are presented in [Verification Evidence Gallery](evidence.md). Intermediate setup captures (including `2.4.6_Remediation.png` and pre-lockdown captures) are archived locally outside Git.

### Phase 1 (`assets/screenshots/phase-1-dc01/`)

* `p1-01-dc01-dns-reverse-zone.png`: AD-integrated Forward (`lab.internal`) and Reverse (`74.168.192.in-addr.arpa`) DNS zones plus static A/PTR records.
* `p1-02-dc01-labcorp-ous.png`: `Get-ADOrganizationalUnit` confirming `LabCorp` -> `Users`, `Groups`, and `ServiceAccounts` hierarchy.
* `p1-03-dc01-backup-svc-account.png`: Dedicated `svc_veeam_backup` service account verification.
* `p1-04-dc01-security-groups.png`: `GRP_Finance` and `GRP_IT_Ops` baseline for Phase 4 granular AD restore verification.

### Phase 2 (`assets/screenshots/phase-2-backup-plane/`)

* `p2-01-repo01-xfs-ufw-ntp.png`: Initial `REPO01` `/backups` XFS (`bsize=4096`, `reflink=1`, `crc=1`), `veeamrepo` `700` ownership, UFW, and NTP sync.
* `p2-02-veeam01-workgroup-isolation.png`: `VEEAM01` running as `veeamadmin` in isolated `WORKGROUP` (`PartOfDomain: False`), static `.20`, DNS `.10`, and outbound TLS.
* `p2-03-veeam01-event7009-rca.png`: Windows System Event Log proving Event ID `7009` (30,000 ms timeout), `7000`, and cascading `7001` across Veeam services.
* `p2-04-veeam01-services-tuned.png`: Zero stopped Automatic `*postgres*`/`Veeam*` services + `Test-NetConnection localhost -Port 9392` (`True`).
* `p2-05-repo01-dual-xfs-fstab.png`: `/dev/sdc1` GPT/XFS (`MINIO_DATA`, `bsize=4096`, `crc=1`, `reflink=1`), `df -hT` for `/backups` and `/mnt/minio`, and both UUID `/etc/fstab` entries.
* `p2-06-minio-s3-iam-denied.png`: Veeam `13.1.2.57` (`VEEAM01\veeamadmin`) receiving `Code: AccessDenied` — `Failed to create bucket` on `veeam-s3-copy` (proves least-privilege S3 IAM).
* `p2-07-veeam-3-2-1-1-0-repos.png`: All 3 repositories registered in Veeam console (`Default Backup Repository`, `REPO01-Hardened-XFS`, `REPO01-MinIO-S3-Immutable`).
* `p2-08-repo01-ssh-disabled-ports.png`: `ssh.socket` & `ssh.service` both inactive/disabled; `ss -tulpn` confirming only `:6160`, `:6162`, `:9000` listening (no `:22`).
* `p2-09-veeam01-post-lock-ports.png`: `Test-NetConnection` from `192.168.74.20` to `repo01.lab.internal` (`22=False`, `6160=True`, `6162=True`, `9000=True`).
* `p2-10-veeam-post-lock-rescan.png`: Post-lockdown Configuration Database `Resynchronize: Success` across all 3 repositories including immutability settings sync.

### Phase 3 (`assets/screenshots/phase-3-linux01/`)

* `p3-01-linux01-os-ufw-baseline.png`: `linux01` identity (Ubuntu `26.04.1 LTS`, `7.0.0-44-generic`), static IP `192.168.74.40/24`, ext4 `/` at `4.5G` (25%) with `1.0Gi` swap, NTP synced (`Europe/Lisbon`), `open-vm-tools`/`ssh` active, and UFW scoped to `22/tcp`.
* `p3-02-linux01-nginx-sqlite-sha256.png`: Active `nginx/1.28.3` (`HTTP/1.1 200 OK`), `/srv/appdata` directory tree, SQLite `PRAGMA integrity_check` (`ok`, 4 rows), `4/4` `sha256sum -c` OK, UFW `22/tcp` & `80/tcp`, and `999Mi` RAM available at `1.5 GB`.
* `p3-03-linux01-agent-blksnap.png`: `sudo veeamconfig --version` (`v13.1.2.11`), DKMS `blksnap/13.1.2.11` installed for `7.0.0-44-generic`, `veeamblksnap`/`bdevfilter` loaded, active `veeam*` services, listening `:6160/:6162`, `sysadmin:www-data` (setgid) permissions, `4/4 OK` checksums, and full SHA-256 baseline manifest.
* `p3-04-veeam01-pg-linux-online.png`: Veeam Console `PG-Linux-Production` displaying `linux01.lab.internal` (`192.168.74.40`) as `Online`, `Backup agent: Installed`, and `Ubuntu 26.04.1 LTS`.

### Phase 4 (`assets/screenshots/phase-4-dr-drills/`)

| File | Description |
| :--- | :--- |
| `p4-01-dc01-pg-agent-online.png` | `PG-Windows-DC` showing `dc01.lab.internal` Online with Veeam Agent `v13.1.2.812` installed on Windows Server 2025 |
| `p4-02-dc01-backup-chain-vss.png` | `Backup-Win-DC01` CBT Incremental session confirming VSS snapshot, `[CBT]` read, and NTDS transaction log truncation |
| `p4-03a-dc01-ad-explorer-restore.png` | Fire Drill 2: Veeam Explorer for Active Directory confirming 1 object (`Joao Silva`) restored with 0 errors |
| `p4-03b-dc01-ad-powershell-verify.png` | Fire Drill 2: `DC01` PowerShell forensic sequence showing deletion (`ADIdentityNotFoundException`) through verified `j.silva` and `GRP_Finance` recovery |
| `p4-04-linux01-backup-chain.png` | `Backup-Lin-LINUX01` CBT Incremental session showing `64 MB` `sda` delta read in `0:00:01` (`4.2x` reduction) |
| `p4-05a-linux01-flr-restore.png` | Fire Drill 3: Veeam File-Level Recovery dialog confirming 16 items (`16.7 KB`) restored to `linux01.lab.internal` in `00:00:01` |
| `p4-05b-linux01-sha256-verify.png` | Fire Drill 3: `LINUX01` terminal verifying `4/4 OK` SHA-256 baseline, SQLite `ok` (4 rows), Nginx `HTTP/1.1 200 OK`, and `2750 sysadmin:www-data` |
| `p4-06a-s3-backup-copy-success.png` | `Copy-Offsite-MinIO-S3` job session showing Success (`0` errors) for both `Backup-Win-DC01` and `Backup-Lin-LINUX01` |
| `p4-06b-minio-s3-objects-verify.png` | `REPO01` local console `mc stat`, `mc du` (`31,677` objects / `18 GiB`), and `df -hT /mnt/minio` (`64%` used) |
| `p4-07a-veeam-iam-rbac-mfa.png` | `VEEAM01` Users and Roles **Security** tab showing 3 named local accounts (`veeam_operator`, `veeam_sec_officer`, `veeamadmin`) with default `Administrators` group removed |
| `p4-07b-veeam-foureyes-enabled.png` | `VEEAM01` Users and Roles **Authorization** tab confirming 7-day Four-Eyes Authorization enabled |
| `p4-08a-repo01-xfs-immutability-blocked.png` | Fire Drill 1: `REPO01` local console showing `lsattr` `i` flags on all 4 `.vbk`/`.vib` files, `sudo rm -rf` returning `Operation not permitted`, and `15G` `.vbk` intact |
| `p4-08b-minio-s3-objectlock-proof.png` | Fire Drill 1: `REPO01` local console `mc retention info` confirming active `COMPLIANCE`-mode S3 Object Lock on `veam-backups` |

### Phase 5 (`assets/screenshots/phase-5-incidents/`)

| File | Description |
| :--- | :--- |
| `p5-01-inc001-veeam-vss-failed.png` | `INC-001`: `Backup-Win-DC01` session showing `Status: Failed` (`04:47`, 3 VSS retries) with `Cannot contact the VSS engine ... Code:0x80042302` |
| `p5-02-inc001-dc01-eventviewer-rca.png` | `INC-001`: `DC01` one-screen forensic correlation showing `VSS` (`Stopped`/`Disabled`), `System` Event ID `7040`, `Application` Event IDs `8193`/`13` (`hr = 0x80070422`), and `Job.Backup.log` lines `7265`–`7268` |
| `p5-03-inc001-veeam-vss-recovered.png` | `INC-001`: `Backup-Win-DC01` post-remediation recovery session (`Status: Success`, `0` warnings/errors, `04:27`, `220 MB/s`, `524.7 MB` transferred at `6.3x`) after restoring `VSS` and clearing `KB4482` |
| `p5-04-inc002-veeam-firewall-failed.png` | `INC-002`: `Backup-Lin-LINUX01` session showing `Status: Failed` (`10:34`) after snapshot creation with `Failed to connect to the endpoint [192.168.74.30:2500]. Connection timed out` |
| `p5-05-inc002-linux01-network-rca.png` | `INC-002`: Combined `LINUX01` + `VEEAM01` diagnostics showing `ss -tulpn` (`:6160`/`:6162` listening), `ufw status numbered` (`DENY` rules `[1]`–`[5]`), `Test-NetConnection` (`6160=True`, `6162=False`), and `/var/log/veeam/.../Job.log` `system:110` timeout |
| `p5-06-inc002-veeam-recovered.png` | `INC-002`: `Backup-Lin-LINUX01` post-remediation recovery session (`Status: Success`, `0` warnings/errors, `02:37`, `5 GB` processed, `16 MB` transferred at `4.9x`) |
| `p5-07a-inc003-repo01-df-85pct.png` | `INC-003`: `REPO01` local console `df -hT /backups/` confirming `/dev/sdb1` (XFS, `50G`) pushed to `85%` (`43G` used / `7.8G` avail) via `fallocate -l 16G` |
| `p5-07b-inc003-veeam-low-space.png` | `INC-003`: Veeam Console Backup Repositories view confirming `REPO01-Hardened-XFS` at `7.7 GB` free of `49.9 GB` (`15.4%` free / `84.6%` used, breaching `20%` threshold) with `25.2 GB` Veeam `Used Space` |
| `p5-08-inc003-repo01-capacity-recovered.png` | `INC-003`: Veeam `Configuration Database Resynchronize` (`Status: Success`, immutability synced) confirming `REPO01-Hardened-XFS` restored to `23.7 GB` free of `49.9 GB` (`52.5%` used) after cleanup |

### Phase 6 (`assets/screenshots/phase-6-automation/`)

| File | Description |
| --- | --- |
| `p6-01-veeam01-rest-api-rbac-403.png` | Veeam Users & Roles showing 4 named accounts including `VEEAM01\veeam_viewer` (Backup Viewer Service Account) alongside PowerShell `POST /api/v1/jobs/{id}/stop` returning `HTTP 403 (Forbidden)` |
| `p6-02-python-live-collector-run.png` | Laptop 2 terminal confirming `utf-8-sig` `.env` parsing, `--live` telemetry export to `sample_telemetry.json`, zero secret matches via `Select-String`, and byte-identical `23,899`-byte offline `--input` parity |
| `p6-03a-dashboard-kpis-repos.png` | Live GitHub Pages dashboard (`hpereira-74.github.io/enterprise-backup-ops-homelab/`) showing 5 executive KPI cards (`66.7%` job health, `84.6%` peak repo utilization, `2/2` immutable tiers, `18` clean points) and live amber `Warning · 84.6%` bar on `REPO01-MinIO-S3-Immutable` |
| `p6-03b-dashboard-jobs-triage.png` | Standalone dashboard interactive jobs table (search, filter pills, sortable columns), `18/18 Clean` workload restore point hygiene (`dc01.lab.internal`, `linux01.lab.internal`), and Morning Shift Handover triage notes referencing `INC-001`–`INC-003` |
| `p6-04-github-actions-ruff-pages-ci.png` | GitHub Actions `health-report-pages.yml` green pipeline (`25s`, `1` artifact) confirming **Ruff Lint, Offline Smoke Test & Build** and **Deploy Interactive Dashboard to GitHub Pages** with live `github.io` URL |
