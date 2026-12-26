"""Local archive dashboard. Reads sessions.json and writes private HTML."""

from __future__ import annotations

import json
from collections import defaultdict
from html import escape
from pathlib import Path

from agent_sessions.metrics import recorded_token, tokens_recorded
from agent_sessions.storage import atomic_write_many


def project_label(session: dict) -> str:
    slug = str(session.get("project_slug") or "").strip()
    if slug:
        return slug
    cwd = str(session.get("cwd") or "").strip()
    if cwd:
        return Path(cwd).name or cwd
    return "unknown"


def load_sessions(directory: Path, since: str | None = None, until: str | None = None) -> list[dict]:
    index = directory / "sessions.json"
    if not index.is_file():
        raise FileNotFoundError(f"No sessions.json in {directory}")
    payload = json.loads(index.read_text(encoding="utf-8"))
    rows = payload.get("sessions", []) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("sessions.json must contain a session list")
    selected = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        day = str(row.get("date") or "")
        if since and day < since:
            continue
        if until and day >= until:
            continue
        selected.append(row)
    return selected


def build_dashboard(sessions: list[dict]) -> dict:
    agents: dict[str, dict] = defaultdict(lambda: {
        "sessions": 0, "messages": 0, "output": 0, "with_tokens": 0,
        "without_tokens": 0, "compactions": 0, "with_compactions": 0,
    })
    profiles: dict[str, dict] = defaultdict(lambda: {
        "sessions": 0, "output": 0, "with_tokens": 0, "compactions": 0, "with_compactions": 0,
    })
    projects: dict[str, dict] = defaultdict(lambda: {
        "sessions": 0, "output": 0, "with_tokens": 0, "compactions": 0, "with_compactions": 0,
    })
    estimated_dates = 0
    output = 0
    messages = 0
    compactions = 0
    compacted_sessions = 0
    without_tokens = 0
    leaders = []

    for row in sessions:
        agent = str(row.get("agent") or "unknown")
        profile = str(row.get("profile") or agent)
        project = project_label(row)
        recorded = tokens_recorded(row)
        session_output = recorded_token(row, "output") if recorded else 0
        compact = row.get("compactions")
        agents[agent]["sessions"] += 1
        agents[agent]["messages"] += int(row.get("message_count") or 0)
        profiles[profile]["sessions"] += 1
        projects[project]["sessions"] += 1
        messages += int(row.get("message_count") or 0)
        if row.get("date_source") == "file_mtime":
            estimated_dates += 1
        if recorded:
            agents[agent]["with_tokens"] += 1
            agents[agent]["output"] += session_output
            profiles[profile]["with_tokens"] += 1
            profiles[profile]["output"] += session_output
            projects[project]["with_tokens"] += 1
            projects[project]["output"] += session_output
            output += session_output
        else:
            agents[agent]["without_tokens"] += 1
            without_tokens += 1
        if isinstance(compact, int):
            agents[agent]["with_compactions"] += 1
            agents[agent]["compactions"] += compact
            profiles[profile]["with_compactions"] += 1
            profiles[profile]["compactions"] += compact
            projects[project]["with_compactions"] += 1
            projects[project]["compactions"] += compact
            compactions += compact
            if compact:
                compacted_sessions += 1
                leaders.append({
                    "date": row.get("date") or "",
                    "agent": agent,
                    "profile": profile,
                    "compactions": compact,
                    "messages": row.get("message_count") or 0,
                    "output": session_output if recorded else None,
                    "title": row.get("title") or "",
                })

    leaders.sort(key=lambda item: (-item["compactions"], -(item["output"] or 0), item["date"]))
    return {
        "sessions": len(sessions),
        "messages": messages,
        "output_tokens": output,
        "sessions_without_tokens": without_tokens,
        "estimated_dates": estimated_dates,
        "compactions": compactions,
        "compacted_sessions": compacted_sessions,
        "agents": dict(sorted(agents.items())),
        "profiles": [
            {"profile": name, **data}
            for name, data in sorted(profiles.items(), key=lambda item: (-item[1]["sessions"], item[0]))
        ],
        "projects": [
            {"project": name, **data}
            for name, data in sorted(projects.items(), key=lambda item: (-item[1]["sessions"], item[0]))
        ],
        "compaction_leaders": leaders[:12],
        "rows": [
            {
                "date": row.get("date") or "",
                "agent": row.get("agent") or "",
                "profile": row.get("profile") or "",
                "project": project_label(row),
                "messages": row.get("message_count") or 0,
                "output": recorded_token(row, "output") if tokens_recorded(row) else None,
                "compactions": row.get("compactions") if isinstance(row.get("compactions"), int) else None,
                "title": row.get("title") or "",
            }
            for row in sorted(sessions, key=lambda item: (item.get("date") or "", item.get("agent") or ""), reverse=True)
        ],
    }


def _num(value) -> str:
    if value is None:
        return "—"
    return f"{int(value):,}"


def render_dashboard(summary: dict, *, since: str | None, until: str | None) -> str:
    window = "all archived sessions"
    if since or until:
        window = f"{since or 'start'} to {until or 'latest'}"
        if until:
            window += " (end exclusive)"
    agent_rows = "".join(
        "<tr>"
        f"<td>{escape(name)}</td>"
        f"<td class='num'>{data['sessions']}</td>"
        f"<td class='num'>{data['messages']:,}</td>"
        f"<td class='num'>{_num(data['output'] if data['with_tokens'] else None)}</td>"
        f"<td class='num'>{data['without_tokens']}</td>"
        f"<td class='num'>{data['compactions'] if data['with_compactions'] else '—'}</td>"
        "</tr>"
        for name, data in summary["agents"].items()
    )
    profile_rows = "".join(
        "<tr>"
        f"<td>{escape(item['profile'])}</td>"
        f"<td class='num'>{item['sessions']}</td>"
        f"<td class='num'>{_num(item['output'] if item['with_tokens'] else None)}</td>"
        f"<td class='num'>{_num(item['compactions'] if item['with_compactions'] else None)}</td>"
        "</tr>"
        for item in summary["profiles"]
    )
    project_rows = "".join(
        "<tr>"
        f"<td>{escape(item['project'])}</td>"
        f"<td class='num'>{item['sessions']}</td>"
        f"<td class='num'>{_num(item['output'] if item['with_tokens'] else None)}</td>"
        f"<td class='num'>{_num(item['compactions'] if item['with_compactions'] else None)}</td>"
        "</tr>"
        for item in summary["projects"]
    )
    leader_rows = "".join(
        "<tr>"
        f"<td>{escape(item['date'])}</td>"
        f"<td>{escape(item['agent'])}</td>"
        f"<td>{escape(item['profile'])}</td>"
        f"<td class='num'>{item['compactions']}</td>"
        f"<td class='num'>{_num(item['output'])}</td>"
        f"<td>{escape(item['title'])}</td>"
        "</tr>"
        for item in summary["compaction_leaders"]
    ) or "<tr><td colspan='6'>No compaction counts in this archive.</td></tr>"
    session_rows = "".join(
        "<tr>"
        f"<td>{escape(item['date'])}</td>"
        f"<td>{escape(item['agent'])}</td>"
        f"<td>{escape(item['profile'] or '—')}</td>"
        f"<td>{escape(item['project'])}</td>"
        f"<td class='num'>{item['messages']}</td>"
        f"<td class='num'>{_num(item['output'])}</td>"
        f"<td class='num'>{_num(item['compactions'])}</td>"
        f"<td>{escape(item['title'])}</td>"
        "</tr>"
        for item in summary["rows"]
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agent sessions dashboard</title>
<style>
body {{ margin: 0; font: 15px/1.45 system-ui, sans-serif; color: #1c1814; background: #f4f1ea; }}
main {{ max-width: 1100px; margin: 0 auto; padding: 28px 20px 64px; }}
h1 {{ font-size: 28px; margin: 0 0 8px; }}
h2 {{ font-size: 18px; margin: 28px 0 8px; }}
p, li {{ color: #3d3832; }}
.note {{ color: #655c50; }}
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; }}
.kpi {{ background: white; border: 1px solid #ddd4c6; padding: 12px; }}
.kpi b {{ display: block; font-size: 24px; }}
table {{ width: 100%; border-collapse: collapse; background: white; }}
th, td {{ text-align: left; padding: 7px 8px; border-bottom: 1px solid #ece4d8; vertical-align: top; }}
th {{ font-size: 12px; letter-spacing: .04em; text-transform: uppercase; color: #655c50; }}
td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
</style>
</head>
<body>
<main>
<h1>Agent sessions</h1>
<p class="note">Local archive view for {escape(window)}. This file can contain private titles. Keep it outside Git.</p>
<div class="kpis">
  <div class="kpi"><span>Sessions</span><b>{summary['sessions']}</b></div>
  <div class="kpi"><span>Messages</span><b>{summary['messages']:,}</b></div>
  <div class="kpi"><span>Output tokens</span><b>{summary['output_tokens']:,}</b></div>
  <div class="kpi"><span>No token record</span><b>{summary['sessions_without_tokens']}</b></div>
  <div class="kpi"><span>Compactions</span><b>{summary['compactions']}</b></div>
</div>
<p>Output tokens are the comparable usage figure. A missing token record is shown as unavailable, not as zero spend. Compaction counts appear only when the export recorded them.</p>
<h2>Coverage</h2>
<ul>
  <li>Estimated dates: {summary['estimated_dates']}</li>
  <li>Sessions with a compaction count: {sum(data['with_compactions'] for data in summary['agents'].values())}</li>
  <li>Sessions compacted at least once: {summary['compacted_sessions']}</li>
</ul>
<h2>By agent</h2>
<table><thead><tr><th>Agent</th><th class="num">Sessions</th><th class="num">Messages</th><th class="num">Output</th><th class="num">No tokens</th><th class="num">Compactions</th></tr></thead><tbody>{agent_rows}</tbody></table>
<h2>By profile</h2>
<table><thead><tr><th>Profile</th><th class="num">Sessions</th><th class="num">Output</th><th class="num">Compactions</th></tr></thead><tbody>{profile_rows}</tbody></table>
<h2>By project</h2>
<table><thead><tr><th>Project</th><th class="num">Sessions</th><th class="num">Output</th><th class="num">Compactions</th></tr></thead><tbody>{project_rows}</tbody></table>
<h2>Most compacted sessions</h2>
<table><thead><tr><th>Date</th><th>Agent</th><th>Profile</th><th class="num">Compactions</th><th class="num">Output</th><th>Title</th></tr></thead><tbody>{leader_rows}</tbody></table>
<h2>Sessions</h2>
<table><thead><tr><th>Date</th><th>Agent</th><th>Profile</th><th>Project</th><th class="num">Messages</th><th class="num">Output</th><th class="num">Compact</th><th>Title</th></tr></thead><tbody>{session_rows}</tbody></table>
</main>
</body>
</html>
"""


def write_dashboard(directory: Path, output: Path, since: str | None = None, until: str | None = None) -> Path:
    sessions = load_sessions(directory, since=since, until=until)
    summary = build_dashboard(sessions)
    output.mkdir(parents=True, exist_ok=True)
    html_path = output / "dashboard.html"
    atomic_write_many({
        html_path: render_dashboard(summary, since=since, until=until),
        output / "dashboard.json": json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
    })
    return html_path
