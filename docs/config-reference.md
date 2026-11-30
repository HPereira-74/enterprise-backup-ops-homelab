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

## 3. LINUX01 (`192.168.74.40` — Ubuntu 26.04.1 LTS Server, Standalone)

* **Hardware, OS & Kernel:**
  * VM Path: `D:\VMWARE\VM\LINUX01` | `1 vCPU`, `1536 MB` (`1.5 GB`) RAM, `20 GB` thin split VMDK (`/dev/sda`).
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

## 4. VMware Workstation Cold Snapshot Catalog

| VM | Snapshot Name | State Captured |
| :--- | :--- | :--- |
| `DC01` | `Phase1.1_Clean_DC01_Promoted` | Promoted `lab.internal` DC, Forward/Reverse DNS, `LabCorp` OUs/users/groups, 2.5 GB RAM |
| `REPO01` | `Phase2.2_REPO01_XFS_Ready` | Ubuntu 24.04 LTS, `/backups` 50 GB XFS (`reflink=1`), `veeamrepo` (temp `sudo`), initial UFW |
| `REPO01` | `Phase2.4_REPO01_Hardened_MinIO_Locked` | Hardened Veeam Repo + 30 GB `/mnt/minio` MinIO AIStor Free (HTTPS + Object Lock + IAM) + SSH/sudo locked |
| `VEEAM01` | `Phase2.3_VEEAM01_PreInstall_DualDisk` | Clean Win2025 Standard Eval, `veeamadmin` active (`-500` disabled), dual-disk (`C:` + 80 GB `D:`), pre-Veeam install |
| `VEEAM01` | `Phase2.4_VEEAM01_Repos_Registered` | Veeam `13.1.2.57` on `D:`, 15 plugins tuned, `ServicesPipeTimeout=180000`, both `REPO01` repos registered & rescanned, reverted to `6208 MB` RAM |
| `LINUX01` | `Phase3.1_LINUX01_Base_OS` | Ubuntu 26.04.1 LTS (`7.0.0-44-generic`), `192.168.74.40`, `1.5 GB` RAM, `20 GB` `ext4` + `1 GiB` swap, NTP, `open-vm-tools`, UFW `22/tcp` |
| `LINUX01` | `Phase3_LINUX01_Agent_Deployed` | `nginx/1.28.3`, `/srv/appdata` (`sysadmin:www-data`, `setgid`), external SHA-256 manifest, UFW Veeam rules, Veeam Agent `v13.1.2.11` + `blksnap` verified |
| `VEEAM01` | `Phase3_VEEAM01_PG_Linux_Ready` | `linux01.lab.internal` added to `hosts` and `PG-Linux-Production` with Veeam Agent `v13.1.2.11` deployed (`Online`/`Installed`) |

## 5. Verified Portfolio Screenshot Index (Phases 1–3)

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
