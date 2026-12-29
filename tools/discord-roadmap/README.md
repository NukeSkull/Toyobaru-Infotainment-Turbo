# Project roadmap

## Discord Roadmap Test

The [manual test workflow](../../.github/workflows/discord-roadmap-test.yml)
uses the same project query, approved titles and calculation as PNG validation.
It sends one native embed with a link for each milestone. Overall progress is
the percentage of milestones completed. The timestamp records the last change
and Discord displays it in the reader's time zone.

Preview the JSON locally with `python tools/discord-roadmap/discord_embed.py`.
This command only reads GitHub. It needs the authenticated GitHub CLI and
Python 3.10+ without Pillow. Run the full offline suite as described below.

### First test after approval and merge

1. Verify that `DISCORD_TEST_WEBHOOK_URL` is a standard discord.com webhook
   for the test channel. Check that no existing roadmap needs to be reused.
   The workflow reads `ROADMAP_PROJECT_READ_TOKEN` only during rendering.
2. Leave the Actions repository variable `DISCORD_TEST_ROADMAP_MESSAGE_ID`
   unset. In the upstream repository select Actions → Discord Roadmap Test →
   Run workflow → main. Choose **create** and enter this workflow's next run
   number in `create_run` (1 on its first dispatch). This confirmation prevents
   a second queued dispatch using the same number. Re-runs cannot create.
3. Check that exactly one message appears. Copy its link. In Discord Developer
   Mode use Copy Message ID and save the digits as the repository variable
   `DISCORD_TEST_ROADMAP_MESSAGE_ID`. Keep using the same webhook.
4. Choose **update** and leave `create_run` blank. If the data is unchanged,
   expect "Unchanged. No edit sent." Verify that the link, ID and timestamp
   are unchanged.
5. After a normal Project change affects a displayed value, run **update**
   again. Expect "Updated in place." Open the original link and verify the
   new data, the same message ID and no extra message. No test edits to
   GitHub data are necessary.

Updates read the saved message, verify its ID, webhook and roadmap marker,
then PATCH only changed content. Missing, deleted or unrelated targets stop
the run. No update can POST. Mentions are disabled on both write paths.
Execution is serialized and there is no schedule.

If creation times out or returns an unexpected response, inspect the test
channel before requesting another creation. Recover the ID from Discord if
the message exists. Discord webhooks cannot discover an earlier message by
searching channel history. A new explicit creation without a saved ID could
otherwise duplicate it.

Production is out of scope. Reserve `DISCORD_ROADMAP_WEBHOOK_URL` and
`DISCORD_ROADMAP_MESSAGE_ID` for a separately reviewed rollout.

## Roadmap PNG validation

The [manual workflow](../../.github/workflows/roadmap-validation.yml) reads the
public repository and [Project #1](https://github.com/users/c0rnelone/projects/1).
It uploads one PNG. It has no publishing step or GitHub mutations.

### Local checks

Run from the repository root with Python 3.10+, Pillow 10+ and Liberation Sans
or Arial. The live command requires GitHub CLI with access to the public
repository and read access to Projects. It targets the upstream data even
when run from a fork.

```sh
python -m unittest discover -s tools/discord-roadmap
python tools/discord-roadmap/roadmap.py
```

Tests use synthetic records and mocked API calls. The live command writes
`test-logs/roadmap.png` on success. A failed local run may leave an older
image in place. Check the exit status before using the file.

## Data rules

* `milestones.json` contains only the approved M01–M11 labels and milestone
  numbers. Project **Status** supplies all development states.
* Read all pages of each milestone's open and closed issues, including archived
  board memberships. Exclude discarded and duplicate closure reasons, the
  duplicate label, temporary issues #97 and #99, and titles starting with
  `[TEMP]` (case insensitive). Titles and labels are used only for filtering.
* All eligible items Completed means Completed. Otherwise any Blocked wins,
  followed by In Progress if any item is Completed, In Progress or In Review.
  The remaining cases, including empty milestones, are Planned.
* Bars show the percentage of eligible items marked Completed, rounded to the
  nearest integer and capped at 99 until complete. Empty milestones show N/A.
  The header counts completed milestones and shows the UTC generation date.
* Missing or unknown statuses, missing or ambiguous project membership,
  over 20 memberships on an eligible issue, private sources and incomplete
  responses stop generation. A disagreement with the milestone's open/closed
  state produces a warning. Maintainers control milestone closure.

## First Actions PNG validation

After review, merge and approval to run, select **Actions → Roadmap PNG
Validation → Run workflow → main** in the upstream repository. The default
token only reads contents for checkout. The renderer receives the existing
`ROADMAP_PROJECT_READ_TOKEN` as `GH_TOKEN` for GraphQL. Raw responses and
CLI diagnostics stay out of logs. Only approved public data belongs in the PNG.

Download **roadmap-validation** from the successful run within seven days.
Compare its date, header and eleven rows against the board. If access fails,
check secret availability and Project read access without printing credentials.
