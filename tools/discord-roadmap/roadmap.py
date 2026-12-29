"""Build the public roadmap from reviewed labels and GitHub Projects."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

CONFIG = Path(__file__).with_name("milestones.json")
OUTPUT = Path("test-logs/roadmap.png")
COLORS = {"Completed": "#51e4b2", "In Progress": "#64c4ff",
          "Blocked": "#ff887e", "Planned": "#b6bbd1"}
WHITE = "#f4f7ff"
MUTED = "#a9bad1"


# Project #1. Pin the node ID so an unrelated board cannot supply statuses.
PROJECT = "PVT_kwHOCq_XUs4BwPhX"
QUERY = """
query($number:Int!, $project:ID!, $endCursor:String) {
  node(id:$project) { ... on ProjectV2 { id public } }
  repository(owner:"c0rnelone", name:"Toyobaru-Infotainment-Turbo") {
    isPrivate
    milestone(number:$number) {
      state
      issues(first:100, after:$endCursor, states:[OPEN,CLOSED]) {
        totalCount
        pageInfo { hasNextPage endCursor }
        nodes {
          id number title stateReason
          labels(first:100) { nodes { name } }
          projectItems(first:20, includeArchived:true) {
            membership: pageInfo { more: hasNextPage }
            nodes {
              project { id }
              fieldValueByName(name:"Status") {
                ... on ProjectV2ItemFieldSingleSelectValue { name }
              }
            }
          }
        }
      }
    }
  }
}
"""


def fetch(number):
    result = subprocess.run([
        "gh", "api", "graphql", "-f", "query=" + QUERY,
        "-F", f"number={number}", "-f", "project=" + PROJECT,
        "--paginate", "--slurp",
    ], capture_output=True, timeout=30, check=True)
    pages = json.loads(result.stdout)
    issues = []
    state = total = None
    for i, page in enumerate(pages):
        if page.get("errors") or page["data"]["node"] != {"id": PROJECT, "public": True}:
            raise ValueError("Partial GraphQL response.")
        if page["data"]["repository"]["isPrivate"] is not False:
            raise ValueError("Repository is not public.")
        milestone = page["data"]["repository"]["milestone"]
        batch = milestone["issues"]
        if i and (state != milestone["state"] or total != batch["totalCount"]):
            raise ValueError("Milestone changed during pagination.")
        state, total = milestone["state"], batch["totalCount"]
        if batch["pageInfo"]["hasNextPage"] != (i < len(pages) - 1):
            raise ValueError("Incomplete pagination.")
        issues.extend(batch["nodes"])
    if len(issues) != total or len({issue["id"] for issue in issues}) != total:
        raise ValueError("Incomplete issue list.")
    return state, issues


def summarize(issues):
    statuses = []
    for issue in issues:
        if issue["stateReason"] in ("NOT_PLANNED", "DUPLICATE"):
            continue
        if issue["number"] in (97, 99) or issue["title"].lstrip().upper().startswith("[TEMP]"):
            continue
        if any(label["name"].casefold() == "duplicate" for label in issue["labels"]["nodes"]):
            continue
        projects = issue["projectItems"]
        if projects["membership"]["more"]:
            raise ValueError("Incomplete project membership.")
        matches = [item for item in projects["nodes"] if item["project"]["id"] == PROJECT]
        if len(matches) != 1:
            raise ValueError("Missing or ambiguous project membership.")
        status = (matches[0]["fieldValueByName"] or {}).get("name")
        if status not in COLORS and status != "In Review":
            raise ValueError("Unknown project status.")
        statuses.append(status)

    total = len(statuses)
    completed = statuses.count("Completed")
    if not total:
        return "Planned", None
    if completed == total:
        return "Completed", 100
    if "Blocked" in statuses:
        status = "Blocked"
    elif completed or "In Progress" in statuses or "In Review" in statuses:
        status = "In Progress"
    else:
        status = "Planned"
    return status, min(99, (200 * completed + total) // (2 * total))


def rows(config):
    if list(config) != [f"M{i:02}" for i in range(1, 12)]:
        raise ValueError("Check milestone order and completeness.")
    if len({c["number"] for c in config.values()}) != 11:
        raise ValueError("Duplicate milestone.")
    result = []
    for code, spec in config.items():
        state, issues = fetch(spec["number"])
        if state not in ("OPEN", "CLOSED"):
            raise ValueError("Unknown milestone state.")
        status, percent = summarize(issues)
        if (state == "CLOSED") != (status == "Completed"):
            print(f"::warning::{code} is {state} on GitHub but {status} in Projects.", file=sys.stderr)
        result.append((code, spec["label"], status, percent))
    return result


def font(size, bold=False):
    from PIL import ImageFont

    for name in ("LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf",
                 "arialbd.ttf" if bold else "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    raise OSError("Install Liberation Sans or Arial.")


def render(data, date):
    from PIL import Image, ImageDraw

    width = 1120
    title, label, small, metric = font(71, True), font(42, True), font(33, True), font(40, True)
    cards = []
    for code, name, status, percent in data:
        lines = [""]
        for word in name.split():
            line = (lines[-1] + " " + word).strip()
            if label.getlength(line) > 864:
                lines.append(word)
            else:
                lines[-1] = line
        if not name.strip() or len(lines) > 2 or any(label.getlength(s) > 864 for s in lines):
            raise ValueError("Review label length.")
        cards.append((code, lines, status, percent, 164 + 48 * (len(lines) - 1)))
    image = Image.new("RGB", (width, 280 + sum(c[-1] for c in cards)), "#0a101d")
    draw = ImageDraw.Draw(image)
    text = draw.text
    completed = sum(row[2] == "Completed" for row in data)
    text((48, 36), "TOYOBARU   /   INFOTAINMENT", COLORS["In Progress"], small)
    text((44, 83), "Project roadmap", WHITE, title)
    text((48, 184), f"{completed} of {len(data)} completed", COLORS["Completed"], metric)
    text((1072, 188), f"Updated {date} UTC", MUTED, small, anchor="ra")
    y = 250
    for code, lines, status, percent, height in cards:
        color = COLORS[status]
        draw.rounded_rectangle((28, y, 1092, y + height - 12), 22, "#151f31")
        text((53, y + 22), code, color, metric)
        for i, line in enumerate(lines):
            text((184, y + 20 + i * 48), line, WHITE, label)
        cy = y + height - 60
        draw.ellipse((56, cy - 9, 74, cy + 9), color)
        text((90, cy), status, color, small, anchor="lm")
        draw.rounded_rectangle((310, cy - 11, 928, cy + 11), 11, "#34425a")
        if percent:
            draw.rounded_rectangle((310, cy - 11, 310 + round(618 * percent / 100), cy + 11),
                                   min(11, percent * 3), color)
        text((1060, cy), "N/A" if percent is None else f"{percent}%", WHITE, metric, anchor="rm")
        y += height
    return image


if __name__ == "__main__":
    try:
        data = rows(json.loads(CONFIG.read_text(encoding="utf-8")))
        OUTPUT.parent.mkdir(exist_ok=True)
        render(data, datetime.now(timezone.utc).date()).save(OUTPUT)
    except Exception:
        sys.exit("Roadmap unavailable. Check Projects access, issue membership, statuses and fonts.")
