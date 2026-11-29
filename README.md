# Enterprise Backup Operations, Incident Response & Automation Lab

End-to-end Windows & Linux backup operations homelab built for a **Junior Backup & Data Protection Operations** portfolio. Implements **3-2-1-1-0** architecture with **Veeam Backup & Replication v13.1.2.57**, a **Hardened Linux XFS Repository**, **MinIO AIStor Free S3 Object Lock** with least-privilege IAM, formal incident reporting, and Python/HTML/CSS/JS operational reporting.

## Architecture Overview

```mermaid
flowchart LR
    DC01["DC01 (192.168.74.10)<br/>Win Server 2025 AD DS + DNS<br/>Veeam Agent (VSS)"]
    LIN01["LINUX01 (192.168.74.40)<br/>Ubuntu 24.04 LTS Workload<br/>Veeam Agent for Linux"]
    VEEAM["VEEAM01 (192.168.74.20)<br/>Isolated WORKGROUP<br/>Veeam B&R v13.1.2.57"]
    REPO["REPO01 (192.168.74.30)<br/>Ubuntu 24.04 LTS (SSH Disabled)<br/>50GB Hardened XFS + 30GB MinIO S3"]

    VEEAM -->|Agent Management| DC01
    VEEAM -->|Agent Management| LIN01
    DC01 -->|6162 + 2500-3300/tcp| REPO
    LIN01 -->|6162 + 2500-3300/tcp| REPO
    VEEAM -->|HTTPS 9000/tcp + S3 IAM| REPO
```

## Documentation

- [Operational Runbook & Change Control](docs/runbook.md)
- [Infrastructure Config & Snapshot Reference](docs/config-reference.md)

## Verification Evidence (Phase 2.4)

### Least-Privilege S3 IAM Enforcement

![Veeam AccessDenied proving scoped MinIO S3 IAM policy](assets/screenshots/phase-2-backup-plane/3.1.IAM_Enforcement.png)

### Post-Lockdown Repository Resynchronization

![Post-lockdown Veeam repository resynchronize success](assets/screenshots/phase-2-backup-plane/4.2.png)
