#!/usr/bin/env python3
"""Enterprise Backup Health Telemetry Collector & Interactive Dashboard Generator.

Collects read-only backup job, repository capacity, immutability, restore point,
and recent session telemetry from Veeam Backup & Replication v13.1 REST API
(x-api-version: 1.3-rev1) using a least-privilege Backup Viewer identity.

Modes:
  --live   Authenticate to VEEAM01 via environment variables / .env, export a
           sanitized JSON telemetry snapshot (zero tokens or secrets), and
           render the standalone HTML/CSS/JS operational report.
  --input  Deterministically render the standalone HTML/CSS/JS report offline
           from a sanitized JSON telemetry snapshot (for CI/CD & GitHub Pages).
"""

from __future__ import annotations

import argparse
import html
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_API_VERSION = "1.3-rev1"
WARN_UTILIZATION_PCT = 80.0
CRIT_UTILIZATION_PCT = 90.0


def load_dotenv(env_path: Path) -> None:
    """Load KEY=VALUE pairs from a local .env file without overriding os.environ."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def parse_bool_env(name: str, default: bool = False) -> bool:
    """Parse a boolean environment variable safely."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def format_bytes(num_bytes: int | float | None) -> str:
    """Format raw byte counts into human-readable IEC units."""
    if not num_bytes or num_bytes <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(num_bytes)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{value:.1f} TB"


def parse_iso_utc(ts: str | None) -> datetime | None:
    """Parse an ISO-8601 timestamp string into a timezone-aware UTC datetime."""
    if not ts:
        return None
    normalized = ts.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(
            tzinfo=timezone.utc
        )
    except ValueError:
        return None


def format_timestamp_pair(dt_utc: datetime) -> tuple[str, str]:
    """Return formatted UTC and Europe/Lisbon (WET/WEST) timestamp strings."""
    utc_str = dt_utc.strftime("%Y-%m-%d %H:%M:%S UTC")
    try:
        lisbon_tz = ZoneInfo("Europe/Lisbon")
        local_dt = dt_utc.astimezone(lisbon_tz)
        tz_label = local_dt.tzname() or "WET"
        local_str = f"{local_dt.strftime('%Y-%m-%d %H:%M:%S')} {tz_label}"
    except Exception:
        local_str = dt_utc.strftime("%Y-%m-%d %H:%M:%S WET")
    return utc_str, local_str


class VeeamRestClient:
    """Read-only HTTPS client for Veeam Backup & Replication v13 REST API."""

    def __init__(
        self,
        base_url: str,
        api_version: str = DEFAULT_API_VERSION,
        verify_ssl: bool = False,
        timeout: int = 20,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_version = api_version
        self.timeout = timeout
        self._token: str | None = None
        if verify_ssl:
            self._ssl_ctx = ssl.create_default_context()
        else:
            # Homelab uses VEEAM01's self-signed TLS cert; set VEEAM_VERIFY_SSL=true
            # when validating against an enterprise internal CA.
            self._ssl_ctx = ssl._create_unverified_context()

    def authenticate(self, username: str, password: str) -> int:
        """Obtain an OAuth2 bearer token; never logs or persists credentials."""
        payload = urllib.parse.urlencode(
            {
                "grant_type": "password",
                "username": username,
                "password": password,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url=f"{self.base_url}/api/oauth2/token",
            data=payload,
            method="POST",
            headers={
                "accept": "application/json",
                "x-api-version": self.api_version,
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        try:
            with urllib.request.urlopen(
                req, context=self._ssl_ctx, timeout=self.timeout
            ) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"OAuth2 authentication failed: HTTP {exc.code} {exc.reason}"
            ) from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(
                f"Cannot reach Veeam REST API at {self.base_url}: {exc.reason}"
            ) from exc

        token = data.get("access_token")
        if not token:
            raise RuntimeError("OAuth2 response did not include an access_token.")
        self._token = str(token)
        return int(data.get("expires_in", 0))

    def get_json(self, endpoint: str) -> dict[str, Any]:
        """Perform an authenticated read-only GET request."""
        if not self._token:
            raise RuntimeError("Client is not authenticated.")
        req = urllib.request.Request(
            url=f"{self.base_url}{endpoint}",
            method="GET",
            headers={
                "Authorization": f"Bearer {self._token}",
                "accept": "application/json",
                "x-api-version": self.api_version,
            },
        )
        try:
            with urllib.request.urlopen(
                req, context=self._ssl_ctx, timeout=self.timeout
            ) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"GET {endpoint} failed: HTTP {exc.code} {exc.reason}"
            ) from exc


def sanitize_jobs(raw_jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract safe, structured job metrics from /api/v1/jobs/states."""
    cleaned: list[dict[str, Any]] = []
    for item in raw_jobs:
        progress = item.get("sessionProgress") or {}
        cleaned.append(
            {
                "name": str(item.get("name", "Unknown")),
                "type": str(item.get("type", "Unknown")),
                "workload": str(item.get("workload", "Unknown")),
                "status": str(item.get("status", "Unknown")),
                "last_result": str(item.get("lastResult", "None")),
                "description": str(item.get("description", "")),
                "repository_name": str(item.get("repositoryName", "N/A")),
                "objects_count": int(item.get("objectsCount", 0) or 0),
                "last_run": item.get("lastRun"),
                "next_run_policy": str(item.get("nextRunPolicy", "N/A")),
                "duration": str(progress.get("duration", "00:00:00")),
                "processing_rate": str(progress.get("processingRate", "N/A")),
                "processed_bytes": int(progress.get("processedSize", 0) or 0),
                "read_bytes": int(progress.get("readSize", 0) or 0),
                "transferred_bytes": int(progress.get("transferredSize", 0) or 0),
                "bottleneck": str(progress.get("bottleneck", "NotDefined")),
            }
        )
    return sorted(cleaned, key=lambda row: row["name"].lower())


def sanitize_repositories(
    raw_states: list[dict[str, Any]], raw_configs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Merge repository capacity states with immutability and Fast Clone metadata."""
    cfg_by_name = {str(cfg.get("name", "")): cfg for cfg in raw_configs}
    cleaned: list[dict[str, Any]] = []

    for state in raw_states:
        name = str(state.get("name", "Unknown"))
        repo_type = str(state.get("type", "Unknown"))
        cfg = cfg_by_name.get(name, {})
        repo_cfg = cfg.get("repository") or {}
        bucket_cfg = cfg.get("bucket") or {}
        s3_immu = bucket_cfg.get("immutability") or {}

        immutability_enabled = False
        immutability_days = 0
        immutability_mode = "None"
        fast_clone = bool(repo_cfg.get("useFastCloningOnXFSVolumes", False))

        if repo_type == "LinuxHardened":
            immutability_days = int(
                repo_cfg.get("makeRecentBackupsImmutableDays", 0) or 0
            )
            immutability_enabled = immutability_days > 0
            immutability_mode = "Linux XFS Immutable (+i)" if immutability_enabled else "None"
        elif repo_type == "SmartObjectS3":
            immutability_enabled = bool(s3_immu.get("isEnabled", False))
            immutability_days = int(s3_immu.get("daysCount", 0) or 0)
            immutability_mode = (
                "S3 Object Lock (COMPLIANCE)" if immutability_enabled else "None"
            )

        capacity_gb = float(state.get("capacityGB", 0.0) or 0.0)
        free_gb = float(state.get("freeGB", 0.0) or 0.0)
        veeam_used_gb = float(state.get("usedSpaceGB", 0.0) or 0.0)
        volume_used_gb = max(capacity_gb - free_gb, 0.0)
        utilization_pct = (
            round((volume_used_gb / capacity_gb) * 100.0, 1) if capacity_gb > 0 else 0.0
        )
        free_pct = round((free_gb / capacity_gb) * 100.0, 1) if capacity_gb > 0 else 0.0

        if utilization_pct >= CRIT_UTILIZATION_PCT:
            capacity_severity = "Critical"
        elif utilization_pct >= WARN_UTILIZATION_PCT:
            capacity_severity = "Warning"
        else:
            capacity_severity = "Healthy"

        cleaned.append(
            {
                "name": name,
                "type": repo_type,
                "host_name": str(state.get("hostName", "N/A")),
                "path": str(state.get("path", "N/A")),
                "capacity_gb": round(capacity_gb, 1),
                "free_gb": round(free_gb, 1),
                "volume_used_gb": round(volume_used_gb, 1),
                "veeam_used_gb": round(veeam_used_gb, 1),
                "utilization_pct": utilization_pct,
                "free_pct": free_pct,
                "capacity_severity": capacity_severity,
                "is_online": bool(state.get("isOnline", False)),
                "is_out_of_date": bool(state.get("isOutOfDate", False)),
                "fast_clone": fast_clone,
                "immutability_enabled": immutability_enabled,
                "immutability_days": immutability_days,
                "immutability_mode": immutability_mode,
            }
        )
    return cleaned


def sanitize_restore_points(raw_points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract safe restore point inventory metadata."""
    cleaned: list[dict[str, Any]] = []
    for pt in raw_points:
        cleaned.append(
            {
                "workload": str(pt.get("name", "Unknown")),
                "platform": str(pt.get("platformName", "Unknown")),
                "guest_os": str(pt.get("guestOsFamily", "Unknown")),
                "point_type": str(pt.get("type", "Unknown")),
                "malware_status": str(pt.get("malwareStatus", "Unknown")),
                "creation_time": pt.get("creationTime"),
                "original_bytes": int(pt.get("originalSize", 0) or 0),
            }
        )
    return cleaned


def sanitize_sessions(raw_sessions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract concise recent operational session events."""
    cleaned: list[dict[str, Any]] = []
    for sess in raw_sessions[:10]:
        res = sess.get("result") or {}
        cleaned.append(
            {
                "name": str(sess.get("name", "Unknown")),
                "session_type": str(sess.get("sessionType", "Unknown")),
                "state": str(sess.get("state", "Unknown")),
                "result": str(res.get("result", "None")),
                "creation_time": sess.get("creationTime"),
                "end_time": sess.get("endTime"),
            }
        )
    return cleaned


def collect_live_telemetry() -> dict[str, Any]:
    """Authenticate to VEEAM01 using environment variables and build sanitized snapshot."""
    api_url = os.environ.get("VEEAM_API_URL", "").strip()
    username = os.environ.get("VEEAM_USERNAME", "").strip()
    password = os.environ.get("VEEAM_PASSWORD", "")
    api_version = os.environ.get("VEEAM_API_VERSION", DEFAULT_API_VERSION).strip()
    verify_ssl = parse_bool_env("VEEAM_VERIFY_SSL", default=False)

    missing = [
        name
        for name, val in [
            ("VEEAM_API_URL", api_url),
            ("VEEAM_USERNAME", username),
            ("VEEAM_PASSWORD", password),
        ]
        if not val
    ]
    if missing:
        raise RuntimeError(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            "Configure them in your shell or a local untracked .env file."
        )

    client = VeeamRestClient(
        base_url=api_url,
        api_version=api_version,
        verify_ssl=verify_ssl,
    )
    client.authenticate(username=username, password=password)

    jobs_resp = client.get_json("/api/v1/jobs/states")
    repo_states_resp = client.get_json(
        "/api/v1/backupInfrastructure/repositories/states"
    )
    repo_cfgs_resp = client.get_json("/api/v1/backupInfrastructure/repositories")
    rp_resp = client.get_json(
        "/api/v1/restorePoints?limit=100&orderColumn=CreationTime&orderAsc=false"
    )
    sessions_resp = client.get_json(
        "/api/v1/sessions?limit=15&orderColumn=CreationTime&orderAsc=false"
    )

    now_utc = datetime.now(timezone.utc)
    return {
        "schema_version": "1.0",
        "collected_at_utc": now_utc.isoformat(),
        "environment": {
            "platform": "Veeam Backup & Replication 13.1.2.57",
            "server": "VEEAM01 (Workgroup Zero-Trust Control Plane)",
            "api_version": api_version,
            "collector_identity": f"{username} (Veeam Backup Viewer — Read-Only)",
            "repo01_ssh_status": "Permanently Disabled (Zero-SSH REST Telemetry)",
            "warn_threshold_pct": WARN_UTILIZATION_PCT,
            "critical_threshold_pct": CRIT_UTILIZATION_PCT,
        },
        "jobs": sanitize_jobs(jobs_resp.get("data", [])),
        "repositories": sanitize_repositories(
            repo_states_resp.get("data", []),
            repo_cfgs_resp.get("data", []),
        ),
        "restore_points": sanitize_restore_points(rp_resp.get("data", [])),
        "recent_sessions": sanitize_sessions(sessions_resp.get("data", [])),
    }


def compute_summary_metrics(telemetry: dict[str, Any]) -> dict[str, Any]:
    """Derive executive KPI metrics and dynamic morning shift handover notes."""
    jobs = telemetry.get("jobs", [])
    repos = telemetry.get("repositories", [])
    points = telemetry.get("restore_points", [])

    total_jobs = len(jobs)
    success_jobs = sum(
        1 for j in jobs if j.get("last_result", "").lower() == "success"
    )
    warning_jobs = sum(
        1 for j in jobs if j.get("last_result", "").lower() == "warning"
    )
    failed_jobs = sum(
        1 for j in jobs if j.get("last_result", "").lower() == "failed"
    )
    disabled_jobs = sum(
        1 for j in jobs if j.get("status", "").lower() == "disabled"
    )
    success_rate = (
        round((success_jobs / total_jobs) * 100.0, 1) if total_jobs > 0 else 0.0
    )

    hot_repos = [
        r for r in repos if float(r.get("utilization_pct", 0.0)) >= WARN_UTILIZATION_PCT
    ]
    crit_repos = [
        r for r in repos if float(r.get("utilization_pct", 0.0)) >= CRIT_UTILIZATION_PCT
    ]
    peak_repo = max(
        repos,
        key=lambda r: float(r.get("utilization_pct", 0.0)),
        default=None,
    )
    immutable_repos = [r for r in repos if r.get("immutability_enabled")]
    prod_repos = [r for r in repos if r.get("type") != "WinLocal"]

    parsed_pts: list[datetime] = [
        dt
        for p in points
        if (dt := parse_iso_utc(p.get("creation_time"))) is not None
    ]
    newest_pt = max(parsed_pts) if parsed_pts else None
    oldest_pt = min(parsed_pts) if parsed_pts else None
    clean_pts = sum(
        1 for p in points if str(p.get("malware_status", "")).lower() == "clean"
    )

    ref_time = parse_iso_utc(telemetry.get("collected_at_utc")) or datetime.now(
        timezone.utc
    )

    def age_label(dt: datetime | None) -> str:
        if dt is None:
            return "N/A"
        delta = max(ref_time - dt, ref_time - ref_time)
        hours = delta.total_seconds() / 3600.0
        if hours < 24:
            return f"{hours:.1f}h ago"
        return f"{hours / 24.0:.1f}d ago"

    handover_notes: list[dict[str, str]] = []
    for repo in hot_repos:
        sev = (
            "critical"
            if repo["utilization_pct"] >= CRIT_UTILIZATION_PCT
            else "warning"
        )
        handover_notes.append(
            {
                "severity": sev,
                "title": (
                    f"Capacity Watch — {repo['name']} at "
                    f"{repo['utilization_pct']:.1f}% ({repo['free_gb']:.1f} GB free)"
                ),
                "detail": (
                    f"Breaches the {WARN_UTILIZATION_PCT:.0f}% operational threshold "
                    f"(20% free disk alert). Keep Copy-Offsite-MinIO-S3 paused until "
                    f"the 7-day {repo['immutability_mode']} window rolls off so WORM "
                    f"headroom is preserved. Escalation playbook: INC-003."
                ),
            }
        )

    for job in jobs:
        if job.get("status", "").lower() == "disabled":
            handover_notes.append(
                {
                    "severity": "info",
                    "title": f"Controlled Pause Active — {job['name']}",
                    "detail": (
                        f"Status is Disabled (last result: {job['last_result']}). "
                        f"Intentionally paused post-Phase 5 sync to protect /mnt/minio "
                        f"WORM free space; resume once S3 retention expires."
                    ),
                }
            )
        elif job.get("last_result", "").lower() == "failed":
            playbook = (
                "INC-001 (Windows VSS / Event ID 8193)"
                if "Win" in job.get("type", "")
                else "INC-002 (Linux Transport / UFW 6162 & 2500:3300)"
            )
            handover_notes.append(
                {
                    "severity": "critical",
                    "title": f"Immediate Triage Required — {job['name']} Failed",
                    "detail": (
                        f"Verify agent logs and target transport path immediately. "
                        f"Follow escalation playbook: {playbook}."
                    ),
                }
            )

    if failed_jobs == 0 and not crit_repos:
        handover_notes.append(
            {
                "severity": "success",
                "title": "Primary 3-2-1-1-0 Protection Posture Intact",
                "detail": (
                    f"{success_jobs}/{total_jobs} jobs succeeded with 0 hard failures, "
                    f"{len(immutable_repos)}/{len(prod_repos)} production tiers locked "
                    f"with 7-day immutability (XFS +i & S3 COMPLIANCE), and "
                    f"{clean_pts}/{len(points)} restore points verified Clean."
                ),
            }
        )

    return {
        "total_jobs": total_jobs,
        "success_jobs": success_jobs,
        "warning_jobs": warning_jobs,
        "failed_jobs": failed_jobs,
        "disabled_jobs": disabled_jobs,
        "success_rate_pct": success_rate,
        "peak_repo": peak_repo,
        "hot_repo_count": len(hot_repos),
        "crit_repo_count": len(crit_repos),
        "immutable_repo_count": len(immutable_repos),
        "prod_repo_count": len(prod_repos),
        "restore_point_count": len(points),
        "clean_restore_points": clean_pts,
        "newest_rp_utc": (
            newest_pt.strftime("%Y-%m-%d %H:%M UTC") if newest_pt else "N/A"
        ),
        "newest_rp_age": age_label(newest_pt),
        "oldest_rp_utc": (
            oldest_pt.strftime("%Y-%m-%d %H:%M UTC") if oldest_pt else "N/A"
        ),
        "oldest_rp_age": age_label(oldest_pt),
        "handover_notes": handover_notes,
    }


def build_workload_rp_summary(
    restore_points: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aggregate restore points per protected workload for concise display."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for pt in restore_points:
        grouped.setdefault(pt["workload"], []).append(pt)

    rows: list[dict[str, Any]] = []
    for workload, pts in sorted(grouped.items()):
        times: list[datetime] = [
            dt
            for p in pts
            if (dt := parse_iso_utc(p.get("creation_time"))) is not None
        ]
        newest = max(times).strftime("%Y-%m-%d %H:%M UTC") if times else "N/A"
        oldest = min(times).strftime("%Y-%m-%d %H:%M UTC") if times else "N/A"
        statuses = {p.get("malware_status", "Unknown") for p in pts}
        malware = "Clean" if statuses == {"Clean"} else ", ".join(sorted(statuses))
        types = sorted({p.get("point_type", "Unknown") for p in pts})
        rows.append(
            {
                "workload": workload,
                "platform": pts[0].get("platform", "Unknown"),
                "count": len(pts),
                "types": " + ".join(types),
                "newest": newest,
                "oldest": oldest,
                "malware_status": malware,
                "original_size": format_bytes(pts[0].get("original_bytes", 0)),
            }
        )
    return rows


def render_html_report(telemetry: dict[str, Any]) -> str:
    """Render a zero-CDN, standalone interactive HTML/CSS/JS health dashboard."""
    summary = compute_summary_metrics(telemetry)
    env = telemetry.get("environment", {})
    collected_dt = parse_iso_utc(telemetry.get("collected_at_utc")) or datetime.now(
        timezone.utc
    )
    utc_str, wet_str = format_timestamp_pair(collected_dt)
    workload_rps = build_workload_rp_summary(telemetry.get("restore_points", []))

    peak_repo = summary["peak_repo"]
    peak_pct = peak_repo["utilization_pct"] if peak_repo else 0.0
    peak_name = peak_repo["name"] if peak_repo else "N/A"
    peak_free = peak_repo["free_gb"] if peak_repo else 0.0
    peak_cap = peak_repo["capacity_gb"] if peak_repo else 0.0
    peak_tone = (
        "crit"
        if peak_pct >= CRIT_UTILIZATION_PCT
        else ("warn" if peak_pct >= WARN_UTILIZATION_PCT else "ok")
    )

    alert_tone = (
        "crit"
        if summary["failed_jobs"] > 0
        else ("warn" if summary["warning_jobs"] > 0 else "ok")
    )
    success_tone = (
        "ok"
        if summary["failed_jobs"] == 0 and summary["warning_jobs"] == 0
        else ("warn" if summary["failed_jobs"] == 0 else "crit")
    )

    # Render repository cards
    repo_cards_html: list[str] = []
    for repo in telemetry.get("repositories", []):
        pct = float(repo["utilization_pct"])
        tone = (
            "crit"
            if pct >= CRIT_UTILIZATION_PCT
            else ("warn" if pct >= WARN_UTILIZATION_PCT else "ok")
        )
        sev_label = html.escape(str(repo["capacity_severity"]))
        immu_badge = (
            f'<span class="pill pill-ok">Immutable: {repo["immutability_days"]}d '
            f'({html.escape(repo["immutability_mode"])})</span>'
            if repo["immutability_enabled"]
            else '<span class="pill pill-muted">Non-Immutable (Staging/Default)</span>'
        )
        fc_badge = (
            '<span class="pill pill-info">XFS Fast Clone</span>'
            if repo.get("fast_clone")
            else ""
        )
        online_badge = (
            '<span class="pill pill-ok">Online</span>'
            if repo.get("is_online")
            else '<span class="pill pill-crit">Offline</span>'
        )
        repo_cards_html.append(
            f"""
            <article class="repo-card repo-{tone}">
              <div class="repo-header">
                <div>
                  <h3>{html.escape(repo["name"])}</h3>
                  <p class="mono muted">{html.escape(repo["type"])} · {html.escape(repo["path"])}</p>
                </div>
                <span class="badge badge-{tone}">{sev_label} · {pct:.1f}%</span>
              </div>
              <div class="progress-track" role="progressbar" aria-valuenow="{pct:.1f}" aria-valuemin="0" aria-valuemax="100">
                <div class="progress-fill fill-{tone}" style="width: {min(pct, 100.0):.1f}%"></div>
              </div>
              <div class="repo-metrics">
                <span><strong>Volume Used:</strong> {repo["volume_used_gb"]:.1f} / {repo["capacity_gb"]:.1f} GB</span>
                <span><strong>Free:</strong> {repo["free_gb"]:.1f} GB ({repo["free_pct"]:.1f}%)</span>
                <span><strong>Veeam Data:</strong> {repo["veeam_used_gb"]:.1f} GB</span>
              </div>
              <div class="pill-row">
                {online_badge}
                {immu_badge}
                {fc_badge}
              </div>
            </article>
            """
        )

    # Render workload restore point rows
    rp_rows_html: list[str] = []
    for row in workload_rps:
        m_tone = "ok" if row["malware_status"] == "Clean" else "warn"
        rp_rows_html.append(
            f"""
            <tr>
              <td class="mono strong">{html.escape(row["workload"])}</td>
              <td>{html.escape(row["platform"])}</td>
              <td>{row["count"]} ({html.escape(row["types"])})</td>
              <td>{html.escape(row["original_size"])}</td>
              <td class="mono">{html.escape(row["newest"])}</td>
              <td class="mono">{html.escape(row["oldest"])}</td>
              <td><span class="badge badge-{m_tone}">{html.escape(row["malware_status"])}</span></td>
            </tr>
            """
        )

    # Render shift handover notes
    notes_html: list[str] = []
    for note in summary["handover_notes"]:
        sev = note["severity"]
        tone_map = {
            "critical": "crit",
            "warning": "warn",
            "success": "ok",
            "info": "info",
        }
        tone = tone_map.get(sev, "info")
        notes_html.append(
            f"""
            <div class="triage-item triage-{tone}">
              <div class="triage-title">{html.escape(note["title"])}</div>
              <p>{html.escape(note["detail"])}</p>
            </div>
            """
        )

    # Embed sanitized job records safely for vanilla JS filtering/sorting
    jobs_payload = []
    for job in telemetry.get("jobs", []):
        last_dt = parse_iso_utc(job.get("last_run"))
        jobs_payload.append(
            {
                "name": job["name"],
                "type": job["type"],
                "status": job["status"],
                "last_result": job["last_result"],
                "repository_name": job["repository_name"],
                "description": job["description"],
                "duration": job["duration"],
                "processing_rate": job["processing_rate"],
                "processed_human": format_bytes(job["processed_bytes"]),
                "transferred_human": format_bytes(job["transferred_bytes"]),
                "transferred_bytes": job["transferred_bytes"],
                "last_run_display": (
                    last_dt.strftime("%Y-%m-%d %H:%M UTC") if last_dt else "N/A"
                ),
                "last_run_iso": job.get("last_run") or "",
                "next_run_policy": job["next_run_policy"],
            }
        )
    safe_jobs_json = json.dumps(jobs_payload).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Daily Backup Operations Health Report — VEEAM01</title>
  <style>
    :root {{
      --bg: #0b1120;
      --surface: #111827;
      --surface-alt: #172033;
      --border: #243047;
      --text: #e5edf7;
      --muted: #94a3b8;
      --ok: #10b981;
      --ok-bg: rgba(16, 185, 129, 0.14);
      --warn: #f59e0b;
      --warn-bg: rgba(245, 158, 11, 0.16);
      --crit: #ef4444;
      --crit-bg: rgba(239, 68, 68, 0.16);
      --info: #38bdf8;
      --info-bg: rgba(56, 189, 248, 0.14);
      --accent: #60a5fa;
      --radius: 12px;
      --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: var(--font-sans);
      background: linear-gradient(180deg, #080d1a 0%, var(--bg) 100%);
      color: var(--text);
      line-height: 1.5;
    }}
    .container {{
      max-width: 1240px;
      margin: 0 auto;
      padding: 28px 20px 52px;
    }}
    header.hero {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      padding: 22px 24px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      margin-bottom: 22px;
    }}
    .hero h1 {{
      margin: 0 0 6px;
      font-size: 1.45rem;
      letter-spacing: -0.02em;
    }}
    .hero-sub {{
      margin: 0;
      color: var(--muted);
      font-size: 0.9rem;
    }}
    .meta-stack {{
      text-align: right;
      font-size: 0.82rem;
      color: var(--muted);
      font-family: var(--font-mono);
    }}
    .meta-stack div {{ margin-bottom: 2px; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(215px, 1fr));
      gap: 14px;
      margin-bottom: 24px;
    }}
    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 3px solid var(--border);
      border-radius: var(--radius);
      padding: 16px 18px;
    }}
    .kpi-ok {{ border-top-color: var(--ok); }}
    .kpi-warn {{ border-top-color: var(--warn); }}
    .kpi-crit {{ border-top-color: var(--crit); }}
    .kpi-info {{ border-top-color: var(--info); }}
    .kpi-label {{
      font-size: 0.78rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      margin-bottom: 8px;
    }}
    .kpi-value {{
      font-size: 1.7rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      margin-bottom: 4px;
    }}
    .kpi-foot {{
      font-size: 0.8rem;
      color: var(--muted);
    }}
    section.panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px 22px;
      margin-bottom: 22px;
    }}
    .panel-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 16px;
    }}
    .panel-head h2 {{
      margin: 0;
      font-size: 1.08rem;
      letter-spacing: -0.01em;
    }}
    .repo-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
      gap: 14px;
    }}
    .repo-card {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 15px 16px;
    }}
    .repo-warn {{ border-color: rgba(245, 158, 11, 0.55); }}
    .repo-crit {{ border-color: rgba(239, 68, 68, 0.65); }}
    .repo-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 10px;
      margin-bottom: 10px;
    }}
    .repo-header h3 {{ margin: 0 0 3px; font-size: 0.98rem; }}
    .repo-header p {{ margin: 0; font-size: 0.78rem; }}
    .progress-track {{
      height: 10px;
      width: 100%;
      background: #0a101d;
      border-radius: 999px;
      overflow: hidden;
      margin-bottom: 10px;
      border: 1px solid #1e293b;
    }}
    .progress-fill {{ height: 100%; border-radius: 999px; }}
    .fill-ok {{ background: var(--ok); }}
    .fill-warn {{ background: var(--warn); }}
    .fill-crit {{ background: var(--crit); }}
    .repo-metrics {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px 16px;
      font-size: 0.82rem;
      color: var(--muted);
      margin-bottom: 10px;
    }}
    .repo-metrics strong {{ color: var(--text); }}
    .pill-row {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .pill, .badge {{
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 600;
      white-space: nowrap;
    }}
    .badge-ok, .pill-ok {{ background: var(--ok-bg); color: #34d399; border: 1px solid rgba(16,185,129,0.35); }}
    .badge-warn, .pill-warn {{ background: var(--warn-bg); color: #fbbf24; border: 1px solid rgba(245,158,11,0.4); }}
    .badge-crit, .pill-crit {{ background: var(--crit-bg); color: #f87171; border: 1px solid rgba(239,68,68,0.4); }}
    .badge-info, .pill-info {{ background: var(--info-bg); color: #7dd3fc; border: 1px solid rgba(56,189,248,0.35); }}
    .pill-muted {{ background: rgba(148,163,184,0.12); color: var(--muted); border: 1px solid rgba(148,163,184,0.25); }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }}
    .search-input {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 8px 12px;
      border-radius: 8px;
      font-size: 0.86rem;
      min-width: 240px;
      outline: none;
    }}
    .search-input:focus {{ border-color: var(--accent); }}
    .filter-group {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .filter-btn {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      color: var(--muted);
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
    }}
    .filter-btn.active {{
      background: rgba(96, 165, 250, 0.18);
      border-color: var(--accent);
      color: var(--text);
    }}
    .table-wrap {{ overflow-x: auto; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.86rem;
    }}
    th, td {{
      padding: 11px 12px;
      text-align: left;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
    }}
    th {{
      color: var(--muted);
      font-size: 0.76rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      user-select: none;
    }}
    th.sortable {{ cursor: pointer; }}
    th.sortable:hover {{ color: var(--text); }}
    tbody tr:hover {{ background: rgba(255, 255, 255, 0.025); }}
    .mono {{ font-family: var(--font-mono); font-size: 0.82rem; }}
    .muted {{ color: var(--muted); }}
    .strong {{ font-weight: 600; }}
    .subtext {{ font-size: 0.76rem; color: var(--muted); margin-top: 2px; }}
    .triage-list {{ display: grid; gap: 10px; }}
    .triage-item {{
      padding: 12px 15px;
      border-radius: 9px;
      border-left: 4px solid var(--info);
      background: var(--surface-alt);
    }}
    .triage-warn {{ border-left-color: var(--warn); }}
    .triage-crit {{ border-left-color: var(--crit); }}
    .triage-ok {{ border-left-color: var(--ok); }}
    .triage-title {{ font-weight: 600; margin-bottom: 4px; font-size: 0.9rem; }}
    .triage-item p {{ margin: 0; font-size: 0.84rem; color: var(--muted); }}
    footer {{
      text-align: center;
      font-size: 0.78rem;
      color: var(--muted);
      margin-top: 26px;
    }}
    @media (max-width: 720px) {{
      .meta-stack {{ text-align: left; }}
      .search-input {{ width: 100%; }}
    }}
  </style>
</head>
<body>
  <div class="container">
    <header class="hero">
      <div>
        <h1>Enterprise Backup Operations — Daily Health Report</h1>
        <p class="hero-sub">
          {html.escape(str(env.get("platform", "Veeam B&R v13")))} ·
          {html.escape(str(env.get("server", "VEEAM01")))} ·
          Zero-Trust Read-Only REST Telemetry ({html.escape(str(env.get("api_version", DEFAULT_API_VERSION)))})
        </p>
      </div>
      <div class="meta-stack">
        <div>Generated: {html.escape(utc_str)}</div>
        <div>Local Shift: {html.escape(wet_str)}</div>
        <div>Identity: {html.escape(str(env.get("collector_identity", "VEEAM01\\veeam_viewer")))}</div>
        <div>REPO01 SSH: {html.escape(str(env.get("repo01_ssh_status", "Disabled")))}</div>
      </div>
    </header>

    <div class="kpi-grid">
      <div class="kpi-card kpi-{success_tone}">
        <div class="kpi-label">Job Success Rate</div>
        <div class="kpi-value">{summary["success_rate_pct"]:.1f}%</div>
        <div class="kpi-foot">{summary["success_jobs"]} of {summary["total_jobs"]} jobs healthy</div>
      </div>
      <div class="kpi-card kpi-{alert_tone}">
        <div class="kpi-label">Active Alerts (Warn / Fail)</div>
        <div class="kpi-value">{summary["warning_jobs"]} / {summary["failed_jobs"]}</div>
        <div class="kpi-foot">{summary["disabled_jobs"]} job(s) in controlled pause</div>
      </div>
      <div class="kpi-card kpi-{peak_tone}">
        <div class="kpi-label">Peak Repo Utilization</div>
        <div class="kpi-value">{peak_pct:.1f}%</div>
        <div class="kpi-foot">{html.escape(peak_name)} ({peak_free:.1f} / {peak_cap:.1f} GB free)</div>
      </div>
      <div class="kpi-card kpi-ok">
        <div class="kpi-label">Immutability Coverage</div>
        <div class="kpi-value">{summary["immutable_repo_count"]}/{summary["prod_repo_count"]} Tiers</div>
        <div class="kpi-foot">7-day XFS (+i) &amp; S3 COMPLIANCE Lock</div>
      </div>
      <div class="kpi-card kpi-info">
        <div class="kpi-label">Restore Point Window</div>
        <div class="kpi-value">{summary["restore_point_count"]} Points</div>
        <div class="kpi-foot">Newest: {html.escape(summary["newest_rp_age"])} · Oldest: {html.escape(summary["oldest_rp_age"])}</div>
      </div>
    </div>

    <section class="panel">
      <div class="panel-head">
        <h2>Storage Repository Capacity &amp; Immutability Posture</h2>
        <span class="pill pill-muted">Thresholds: Amber &ge; {WARN_UTILIZATION_PCT:.0f}% · Red &ge; {CRIT_UTILIZATION_PCT:.0f}%</span>
      </div>
      <div class="repo-grid">
        {"".join(repo_cards_html)}
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>Backup &amp; Offsite Copy Jobs</h2>
        <div class="controls">
          <input id="jobSearch" class="search-input" type="search" placeholder="Search job, type, repository..." aria-label="Search backup jobs">
          <div class="filter-group" role="group" aria-label="Filter jobs by status">
            <button type="button" class="filter-btn active" data-filter="All">All ({summary["total_jobs"]})</button>
            <button type="button" class="filter-btn" data-filter="Success">Success ({summary["success_jobs"]})</button>
            <button type="button" class="filter-btn" data-filter="Warning">Warning ({summary["warning_jobs"]})</button>
            <button type="button" class="filter-btn" data-filter="Failed">Failed ({summary["failed_jobs"]})</button>
          </div>
        </div>
      </div>
      <div class="table-wrap">
        <table id="jobsTable">
          <thead>
            <tr>
              <th class="sortable" data-key="name">Job Name <span class="sort-ind"></span></th>
              <th class="sortable" data-key="type">Type <span class="sort-ind"></span></th>
              <th class="sortable" data-key="last_result">Result / State <span class="sort-ind"></span></th>
              <th class="sortable" data-key="repository_name">Repository <span class="sort-ind"></span></th>
              <th class="sortable" data-key="duration">Duration <span class="sort-ind"></span></th>
              <th class="sortable" data-key="transferred_bytes">Transferred <span class="sort-ind"></span></th>
              <th class="sortable" data-key="last_run_iso">Last Run (UTC) <span class="sort-ind"></span></th>
            </tr>
          </thead>
          <tbody id="jobsTbody"></tbody>
        </table>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>Protected Workloads &amp; Restore Point Hygiene</h2>
        <span class="pill pill-ok">Malware Detection: {summary["clean_restore_points"]}/{summary["restore_point_count"]} Clean</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Workload</th>
              <th>Platform</th>
              <th>Restore Points</th>
              <th>Source Size</th>
              <th>Newest Point</th>
              <th>Oldest Point</th>
              <th>Malware Status</th>
            </tr>
          </thead>
          <tbody>
            {"".join(rp_rows_html) if rp_rows_html else '<tr><td colspan="7" class="muted">No restore points recorded.</td></tr>'}
          </tbody>
        </table>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>Morning Shift Handover &amp; Escalation Triage</h2>
        <span class="pill pill-info">Playbooks: INC-001 (VSS) · INC-002 (UFW) · INC-003 (Capacity)</span>
      </div>
      <div class="triage-list">
        {"".join(notes_html)}
      </div>
    </section>

    <footer>
      Enterprise Backup &amp; Data Protection Homelab · Generated deterministically by
      <code>automation/backup_health_report.py</code> · Zero external CDN dependencies · Zero embedded secrets
    </footer>
  </div>

  <script>
    const JOBS = {safe_jobs_json};
    let activeFilter = "All";
    let searchTerm = "";
    let sortKey = "name";
    let sortAsc = true;

    const tbody = document.getElementById("jobsTbody");
    const searchInput = document.getElementById("jobSearch");
    const filterButtons = document.querySelectorAll(".filter-btn");
    const headers = document.querySelectorAll("th.sortable");

    function badgeClass(result) {{
      const r = (result || "").toLowerCase();
      if (r === "success") return "badge-ok";
      if (r === "warning") return "badge-warn";
      if (r === "failed") return "badge-crit";
      return "badge-info";
    }}

    function escapeHtml(text) {{
      const div = document.createElement("div");
      div.textContent = text == null ? "" : String(text);
      return div.innerHTML;
    }}

    function renderJobs() {{
      const filtered = JOBS.filter((job) => {{
        const matchesFilter =
          activeFilter === "All" ||
          job.last_result.toLowerCase() === activeFilter.toLowerCase();
        const haystack = [
          job.name,
          job.type,
          job.repository_name,
          job.description,
          job.status,
          job.last_result,
        ]
          .join(" ")
          .toLowerCase();
        const matchesSearch = !searchTerm || haystack.includes(searchTerm);
        return matchesFilter && matchesSearch;
      }});

      filtered.sort((a, b) => {{
        const va = a[sortKey];
        const vb = b[sortKey];
        if (typeof va === "number" && typeof vb === "number") {{
          return sortAsc ? va - vb : vb - va;
        }}
        return sortAsc
          ? String(va).localeCompare(String(vb))
          : String(vb).localeCompare(String(va));
      }});

      if (filtered.length === 0) {{
        tbody.innerHTML =
          '<tr><td colspan="7" class="muted">No backup jobs match the current filter.</td></tr>';
        return;
      }}

      tbody.innerHTML = filtered
        .map(
          (job) => `
          <tr>
            <td>
              <div class="strong">${{escapeHtml(job.name)}}</div>
              <div class="subtext">${{escapeHtml(job.description)}}</div>
            </td>
            <td class="mono">${{escapeHtml(job.type)}}</td>
            <td>
              <span class="badge ${{badgeClass(job.last_result)}}">${{escapeHtml(job.last_result)}}</span>
              <div class="subtext">State: ${{escapeHtml(job.status)}}</div>
            </td>
            <td class="mono">${{escapeHtml(job.repository_name)}}</td>
            <td class="mono">
              ${{escapeHtml(job.duration)}}
              <div class="subtext">${{escapeHtml(job.processing_rate)}}</div>
            </td>
            <td class="mono">
              ${{escapeHtml(job.transferred_human)}}
              <div class="subtext">of ${{escapeHtml(job.processed_human)}}</div>
            </td>
            <td class="mono">
              ${{escapeHtml(job.last_run_display)}}
              <div class="subtext">Next: ${{escapeHtml(job.next_run_policy)}}</div>
            </td>
          </tr>
        `
        )
        .join("");

      headers.forEach((th) => {{
        const ind = th.querySelector(".sort-ind");
        if (th.dataset.key === sortKey) {{
          ind.textContent = sortAsc ? " ▲" : " ▼";
        }} else {{
          ind.textContent = "";
        }}
      }});
    }}

    searchInput.addEventListener("input", (event) => {{
      searchTerm = event.target.value.trim().toLowerCase();
      renderJobs();
    }});

    filterButtons.forEach((btn) => {{
      btn.addEventListener("click", () => {{
        filterButtons.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeFilter = btn.dataset.filter;
        renderJobs();
      }});
    }});

    headers.forEach((th) => {{
      th.addEventListener("click", () => {{
        const key = th.dataset.key;
        if (sortKey === key) {{
          sortAsc = !sortAsc;
        }} else {{
          sortKey = key;
          sortAsc = true;
        }}
        renderJobs();
      }});
    }});

    renderJobs();
  </script>
</body>
</html>
"""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for live collection or offline deterministic rendering."""
    parser = argparse.ArgumentParser(
        description="Veeam v13 Read-Only Telemetry Collector & Daily Health Report Generator"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--live",
        action="store_true",
        help="Collect live read-only telemetry from VEEAM01 REST API via env/.env.",
    )
    mode.add_argument(
        "--input",
        type=Path,
        help="Generate HTML deterministically offline from a sanitized JSON snapshot.",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Path to optional local .env file for --live mode (default: .env).",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("automation/sample_telemetry.json"),
        help="Output path for sanitized telemetry JSON in --live mode.",
    )
    parser.add_argument(
        "--output-html",
        type=Path,
        default=Path("automation/daily_backup_report.html"),
        help="Output path for generated standalone HTML report.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)

    if args.live:
        load_dotenv(args.env_file)
        telemetry = collect_live_telemetry()
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(
            json.dumps(telemetry, indent=2) + "\n", encoding="utf-8"
        )
        print(f"[OK] Exported sanitized telemetry -> {args.output_json}")
    else:
        if not args.input.is_file():
            print(f"[ERROR] Input telemetry file not found: {args.input}", file=sys.stderr)
            return 1
        telemetry = json.loads(args.input.read_text(encoding="utf-8"))
        print(f"[OK] Loaded sanitized telemetry <- {args.input}")

    html_output = render_html_report(telemetry)
    args.output_html.parent.mkdir(parents=True, exist_ok=True)
    args.output_html.write_text(html_output, encoding="utf-8")

    summary = compute_summary_metrics(telemetry)
    print(
        f"[OK] Rendered interactive dashboard -> {args.output_html} "
        f"({len(html_output):,} bytes)"
    )
    print(
        f"[SUMMARY] Jobs: {summary['success_jobs']}/{summary['total_jobs']} Success "
        f"({summary['warning_jobs']} Warning, {summary['failed_jobs']} Failed) | "
        f"Repos >=80%: {summary['hot_repo_count']} | "
        f"Restore Points: {summary['restore_point_count']} Clean"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())