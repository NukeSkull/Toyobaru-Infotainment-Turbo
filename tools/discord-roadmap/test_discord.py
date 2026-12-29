import json
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import discord_embed
import discord_message as dm
import roadmap


class DiscordTests(unittest.TestCase):
    def setUp(self):
        self.mid = "123456789012345678"
        self.path = "/api/v10/webhooks/123/fake"
        self.env = dict(WEBHOOK_URL="https://discord.com/api/webhooks/123/fake",
                        GITHUB_EVENT_NAME="workflow_dispatch",
                        MESSAGE_ID=self.mid, MODE="update", GITHUB_RUN_ATTEMPT="1",
                        CREATE_RUN="2", GITHUB_RUN_NUMBER="2")
        config = json.loads(roadmap.CONFIG.read_text(encoding="utf-8"))
        data = [(code, spec["label"], "Planned", 0) for code, spec in config.items()]
        data[0] = ("M01", config["M01"]["label"], "Completed", 100)
        self.embed = discord_embed.build(config, data, datetime.now(timezone.utc))
        self.message = dict(id=self.mid, webhook_id="123", embeds=[self.embed])
        connection = patch("discord_message.http.client.HTTPSConnection")
        self.conn = connection.start().return_value
        self.addCleanup(connection.stop)

    def simulate(self, *messages):
        self.conn.getresponse.side_effect = [
            Mock(status=m if isinstance(m, int) else 200, read=Mock(return_value=json.dumps(m)))
            for m in messages
        ]

    def check_calls(self, *methods):
        calls = self.conn.request.call_args_list
        self.assertEqual([c.args[0] for c in calls], list(methods))
        for call in calls:
            method, path, body, headers = call.args
            self.assertEqual(
                headers.get("User-Agent"),
                "DiscordBot (https://github.com/c0rnelone/Toyobaru-Infotainment-Turbo, 1.0)",
                method,
            )
            suffix = "?wait=true" if method == "POST" else "/messages/" + self.mid
            self.assertEqual(path, self.path + suffix)
            if method == "GET":
                self.assertIsNone(body)
            else:
                self.assertEqual(json.loads(body), {"embeds": [self.embed],
                                                     "allowed_mentions": {"parse": []}})

    def test_native_embed(self):
        self.assertEqual(len(self.embed["fields"]), 11)
        self.assertIn("1 of 11", self.embed["description"])
        self.assertIn("9%", self.embed["description"])
        self.assertNotIn("image", self.embed)
        size = sum(len(self.embed[key]) for key in ("title", "description"))
        for n, field in enumerate(self.embed["fields"], 1):
            self.assertIn(f"/milestone/{n})", field["value"])
            self.assertTrue(field["name"].startswith(f"M{n:02}"))
            self.assertLessEqual(len(field["name"]), 256)
            self.assertLessEqual(len(field["value"]), 1024)
            size += len(field["name"]) + len(field["value"])
        self.assertLessEqual(size + len(self.embed["footer"]["text"]), 6000)
        self.assertIn("N/A", discord_embed.progress(None))

    def test_create_once(self):
        self.simulate(self.message)
        dm.deliver(self.embed, dict(self.env, MODE="create", MESSAGE_ID=""))
        self.check_calls("POST")

    def test_no_retry_after_timeout(self):
        self.conn.getresponse.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            dm.deliver(self.embed, dict(self.env, MODE="create", MESSAGE_ID=""))
        self.check_calls("POST")

    def test_unchanged(self):
        old = dict(self.embed, type="rich", timestamp="2025-01-01T00:00:00Z")
        self.simulate(dict(self.message, embeds=[old]))
        self.assertIn("Unchanged", dm.deliver(self.embed, self.env))
        self.check_calls("GET")

    def test_update_in_place(self):
        old = dict(self.embed, description="Earlier progress")
        self.simulate(dict(self.message, embeds=[old]), self.message)
        dm.deliver(self.embed, self.env)
        self.check_calls("GET", "PATCH")

    def test_guards(self):
        for changes in [dict(MODE="create"), dict(MODE="create", MESSAGE_ID="", CREATE_RUN="1"),
                        dict(MODE="create", MESSAGE_ID="", GITHUB_RUN_ATTEMPT="2"),
                        dict(MESSAGE_ID=""), dict(MESSAGE_ID="../"), dict(MODE="other"),
                        dict(WEBHOOK_URL="https://example.org/api/webhooks/123/fake")]:
            with self.assertRaises(dm.DeliveryError):
                dm.deliver(self.embed, dict(self.env, **changes))
        self.check_calls()

    def test_schedule_without_id_skips_even_if_create_was_requested(self):
        for mode in ("create", "update"):
            result = dm.deliver(self.embed, dict(GITHUB_EVENT_NAME="schedule", MODE=mode))
            self.assertIn("Skipped", result)
        self.check_calls()

    def test_only_manual_dispatch_can_create(self):
        for event, mid in [("schedule", self.mid), ("push", ""), ("", "")]:
            with self.assertRaises(dm.DeliveryError):
                dm.deliver(self.embed, dict(self.env, GITHUB_EVENT_NAME=event,
                                            MODE="create", MESSAGE_ID=mid))
        self.check_calls()

    def test_scheduled_update(self):
        env = dict(self.env, GITHUB_EVENT_NAME="schedule", CREATE_RUN="")
        old = dict(self.embed, description="Earlier progress")
        self.simulate(dict(self.message, embeds=[old]), self.message, self.message, 404)
        self.assertIn("Updated", dm.deliver(self.embed, env))
        self.assertIn("Unchanged", dm.deliver(self.embed, env))
        with self.assertRaises(dm.DeliveryError):
            dm.deliver(self.embed, env)
        self.check_calls("GET", "PATCH", "GET", "GET")

    def test_missing_or_unrelated_message(self):
        for response in [404, 401, 429, 500, dict(self.message, id="123456789012345679"),
                         dict(self.message, webhook_id="456"), dict(self.message, embeds=[]),
                         dict(self.message, embeds=[dict(self.embed, footer={"text": "Other"})])]:
            self.simulate(response)
            with self.assertRaises(dm.DeliveryError) as failure:
                dm.deliver(self.embed, self.env)
            self.assertNotIn("fake", str(failure.exception))
            self.check_calls("GET")
            self.conn.reset_mock()

    def test_deleted_during_update(self):
        self.simulate(dict(self.message, embeds=[dict(self.embed, fields=[])]), 404)
        with self.assertRaises(dm.DeliveryError):
            dm.deliver(self.embed, self.env)
        self.check_calls("GET", "PATCH")
