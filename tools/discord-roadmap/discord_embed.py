"""Print a native Discord embed using only the reviewed roadmap data."""
from datetime import datetime, timezone
import json
import sys

import roadmap

PROJECT_URL = "https://github.com/users/c0rnelone/projects/1"
REPO_URL = "https://github.com/c0rnelone/Toyobaru-Infotainment-Turbo"
MARKER = "Toyobaru • Project roadmap"
ICONS = {"Completed": "🟢", "Blocked": "🔴", "In Progress": "🔵", "Planned": "⚪"}


def progress(percent):
    filled = 0 if percent is None else (percent + 5) // 10
    if percent and percent < 100:
        filled = max(1, min(9, filled))
    label = "N/A" if percent is None else f"{percent}%"
    return f"`{'█' * filled}{'░' * (10 - filled)}` **{label}**"


def build(config, data, now):
    done = sum(status == "Completed" for _, _, status, _ in data)
    overall = round(100 * done / len(data))
    fields = []
    for code, label, status, percent in data:
        url = f"{REPO_URL}/milestone/{config[code]['number']}"
        fields.append({
            "name": f"{code}  ·  {label}",
            "value": f"{progress(percent)}  {ICONS[status]} [{status}]({url})",
            "inline": False,
        })
    return {
        "title": "Toyobaru Infotainment • Roadmap",
        "url": PROJECT_URL,
        "color": 0x64C4FF,
        "description": (
            f"{progress(overall)}  ·  {done} of {len(data)} milestones completed\n"
            f"[GitHub Project]({PROJECT_URL})  ·  [All milestones]({REPO_URL}/milestones)"
        ),
        "fields": fields,
        "footer": {"text": MARKER + "  ·  Last updated"},
        "timestamp": now.isoformat(timespec="seconds"),
    }


if __name__ == "__main__":
    try:
        config = json.loads(roadmap.CONFIG.read_text(encoding="utf-8"))
        print(json.dumps(build(config, roadmap.rows(config), datetime.now(timezone.utc))))
    except Exception:
        sys.exit("Unable to build roadmap. Check Projects access and milestone data.")
