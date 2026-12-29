# Roadmap PNG validation

The [manual workflow](../../.github/workflows/roadmap-validation.yml) reads the
public repository and [Project #1](https://github.com/users/c0rnelone/projects/1).
It uploads one PNG. It has no publishing step or GitHub mutations.

## Local checks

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

## First Actions validation

After review, merge and approval to run, select **Actions → Roadmap PNG
Validation → Run workflow → main** in the upstream repository. The default
token only reads contents for checkout. The renderer receives the existing
`ROADMAP_PROJECT_READ_TOKEN` as `GH_TOKEN` for GraphQL. Raw responses and
CLI diagnostics stay out of logs. Only approved public data belongs in the PNG.

Download **roadmap-validation** from the successful run within seven days.
Compare its date, header and eleven rows against the board. If access fails,
check secret availability and Project read access without printing credentials.
