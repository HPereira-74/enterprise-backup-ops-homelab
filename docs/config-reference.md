# Infrastructure Config, Paths, Services & Snapshot Reference (As of Phase 2.4)

> Companion technical reference for the **Enterprise Backup Operations, Incident Response & Automation Lab**. Stores exact service names, filesystem paths, certificates, repository parameters, and verified portfolio evidence omitted from the high-level Master Runbook.

## 1. VEEAM01 (`192.168.74.20` — Workgroup, Windows Server 2025 Standard Eval)

* **Installed Build & License:** Veeam Backup & Replication `13.1.2.57` (Veeam Data Platform Premium Evaluation — 27 days remaining as of `2026-11-26`).
* **Active Admin Account:** `VEEAM01\veeamadmin` (built-in `Administrator` `SID -500` disabled).
* **Custom Data Paths (Dedicated 80 GB Thin `D:` — `VeeamData`):**
  * Installation folder: `D:\Program Files\Veeam\Backup and Replication\`
  * Guest file system catalog: `D:\VBRCatalog`
  * Instant Recovery cache: `D:\IRCache`
  * Default Backup Repository: `D:\Backup` (80 GB capacity)
* **Local Name Resolution (`C:\Windows\System32\drivers\etc\hosts`):**
  * `192.168.74.30 repo01.lab.internal repo01` (keeps repository resolution working even when `DC01` is powered off).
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

## 2. REPO01 (`192.168.74.30` — Ubuntu 24.04 LTS Server, Standalone)

* **Disk Layout & Persistent UUID Mounts (`/etc/fstab`):**
  * `/dev/sda` (20 GB): Ubuntu 24.04 LTS OS (`/`).
  * `/dev/sdb1` (50 GB GPT, XFS `bsize=4096, reflink=1, crc=1`): `UUID=5b7021af-7b55-45ff-a539-9497877b2412` → `/backups` (`defaults,noatime`, owner `veeamrepo:veeamrepo`, mode `700`).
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

## 3. VMware Workstation Cold Snapshot Catalog

| VM | Snapshot Name | State Captured |
| :--- | :--- | :--- |
| `DC01` | `Phase1.1_Clean_DC01_Promoted` | Promoted `lab.internal` DC, Forward/Reverse DNS, `LabCorp` OUs/users/groups, 2.5 GB RAM |
| `REPO01` | `Phase2.2_REPO01_XFS_Ready` | Ubuntu 24.04 LTS, `/backups` 50 GB XFS (`reflink=1`), `veeamrepo` (temp `sudo`), initial UFW |
| `REPO01` | `Phase2.4_REPO01_Hardened_MinIO_Locked` | Hardened Veeam Repo + 30 GB `/mnt/minio` MinIO AIStor Free (HTTPS + Object Lock + IAM) + SSH/sudo locked |
| `VEEAM01` | `Phase2.3_VEEAM01_PreInstall_DualDisk` | Clean Win2025 Standard Eval, `veeamadmin` active (`-500` disabled), dual-disk (`C:` + 80 GB `D:`), pre-Veeam install |
| `VEEAM01` | `Phase2.4_VEEAM01_Repos_Registered` | Veeam `13.1.2.57` on `D:`, 15 plugins tuned, `ServicesPipeTimeout=180000`, both `REPO01` repos registered & rescanned, reverted to `6208 MB` RAM |

## 4. Verified Phase 2.4 Portfolio Screenshot Index

* `2.4.5_Root_Cause.png`: Windows System Event Log proving `Event ID 7009` (30,000 ms timeout), `7000`, and cascading `7001` across Veeam services.
* `2.4.6_Fix_Proof.png`: Zero stopped Automatic `*postgres*`/`Veeam*` services + `Test-NetConnection localhost -Port 9392` (`True`).
* `2.4.6_Remediation.png`: `Win32_OperatingSystem` showing `FreeRAM_MB: 1539` at idle post-tuning.
* `3.0.png`: `/dev/sdc1` GPT/XFS (`MINIO_DATA`, `bsize=4096`, `crc=1`, `reflink=1`), `df -hT` for `/backups` and `/mnt/minio`, and both UUID `/etc/fstab` entries.
* `3.1.IAM_Enforcement.png`: Veeam `13.1.2.57` (`VEEAM01\veeamadmin`) receiving `Code: AccessDenied — Failed to create bucket` on `veeam-s3-copy` (proves least-privilege S3 IAM).
* `3.2.Bck_Repos.png`: All 3 repositories registered in Veeam console (`Default Backup Repository`, `REPO01-Hardened-XFS`, `REPO01-MinIO-S3-Immutable`).
* `4.0.png`: `ssh.socket` & `ssh.service` both `inactive`/`disabled`; `ss -tulpn` confirming only `:6160`, `:6162`, `:9000` listening (no `:22`).
* `4.1.png`: `Test-NetConnection` from `192.168.74.20` to `repo01.lab.internal` (`22=False`, `6160=True`, `6162=True`, `9000=True`).
* `4.2.png`: Post-lockdown `Configuration Database Resynchronize: Success` across all 3 repositories including immutability settings sync.
