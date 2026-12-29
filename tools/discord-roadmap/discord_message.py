"""Send or edit one roadmap. Never retry an ambiguous POST."""
import http.client
import json
import os
import re
import sys

from discord_embed import MARKER, PROJECT_URL, REPO_URL

USER_AGENT = f"DiscordBot ({REPO_URL}, 1.0)"
SNOWFLAKE = re.compile(r"[1-9][0-9]{16,19}")


class DeliveryError(Exception):
    """Only fixed messages and numeric HTTP statuses may reach logs."""


def request(path, method, suffix, embed=None):
    body = None
    if embed is not None:
        body = json.dumps({"embeds": [embed], "allowed_mentions": {"parse": []}})
    conn = http.client.HTTPSConnection("discord.com", timeout=20)
    try:
        conn.request(method, "/api/v10" + path + suffix, body,
                     {"Content-Type": "application/json", "User-Agent": USER_AGENT})
        response = conn.getresponse()
        if response.status != 200:
            raise DeliveryError(f"Discord returned HTTP {response.status}.")
        return json.loads(response.read())
    finally:
        conn.close()


def validate(message, webhook_id, expected_id):
    message_id = message.get("id", "")
    embeds = message.get("embeds", [])
    if (not SNOWFLAKE.fullmatch(message_id) or (expected_id and message_id != expected_id)
            or message.get("webhook_id") != webhook_id or message.get("content")
            or message.get("attachments") or len(embeds) != 1
            or embeds[0].get("url") != PROJECT_URL
            or not embeds[0].get("footer", {}).get("text", "").startswith(MARKER + "  ·  ")):
        raise DeliveryError("Unexpected message or webhook. Verify the saved message ID.")
    return embeds[0]


def comparable(embed):
    # Discord adds metadata and normalizes timestamps and default inline flags.
    return (embed.get("title"), embed.get("url"), embed.get("color"),
            embed.get("description"), embed["footer"]["text"],
            [(f["name"], f["value"], f.get("inline", False)) for f in embed["fields"]])


def deliver(embed, env):
    message_id = env.get("MESSAGE_ID", "")
    mode = env["MODE"]
    event = env.get("GITHUB_EVENT_NAME")
    if event == "schedule" and not message_id:
        return "Skipped. No saved message ID."
    if event != "workflow_dispatch" and not (event == "schedule" and mode == "update"):
        raise DeliveryError("Only manual dispatch and scheduled updates are allowed.")

    url = env.get("WEBHOOK_URL", "")
    match = re.fullmatch(r"https://discord\.com/api(?:/v10)?(/webhooks/([0-9]+)/[A-Za-z0-9_.-]+)", url)
    if not match:
        raise DeliveryError("Invalid webhook configuration.")
    path, webhook_id = match.groups()
    if mode == "create":
        if (message_id or env["GITHUB_RUN_ATTEMPT"] != "1"
                or env["CREATE_RUN"] != env["GITHUB_RUN_NUMBER"]):
            raise DeliveryError("Creation requires an empty ID and confirmation of this run number.")
        message = request(path, "POST", "?wait=true", embed)
    elif mode == "update" and SNOWFLAKE.fullmatch(message_id):
        suffix = "/messages/" + message_id
        existing = validate(request(path, "GET", suffix), webhook_id, message_id)
        if comparable(existing) == comparable(embed):
            return "Unchanged. No edit sent."
        message = request(path, "PATCH", suffix, embed)
    else:
        raise DeliveryError("Update requires a valid message ID.")

    saved = validate(message, webhook_id, message_id)
    if comparable(saved) != comparable(embed):
        raise DeliveryError("Discord did not confirm the expected roadmap.")
    return "Created. Copy the message ID from Discord." if mode == "create" else "Updated in place."


if __name__ == "__main__":
    try:
        print(deliver(json.load(sys.stdin), os.environ))
    except DeliveryError as error:
        sys.exit(str(error))
    except Exception:
        sys.exit("Delivery unconfirmed. Inspect the channel before any new creation.")
