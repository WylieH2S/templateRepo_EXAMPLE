---
name: handoff
description: Write a session-end HANDOFF block to AI_HANDOFF, the one stop record, and validate the substrate. Use at the end of a session when you've made meaningful progress and want the next session to pick up cleanly. Captures what changed, zoom_level, recommended_capability, recommended_effort, task_queue, and next_zoom_trigger in the standard HI Mode format.
---

# /handoff

Automates the SESSION wrap protocol from HI Mode. Captures session-end state in the standard HANDOFF block format and appends it to the project's continuity file.

## What this skill does

1. The target is `AI_HANDOFF.<ext>`, the only stop record (ADR-010). `<ext>` is the one this repo's `AI_HANDOFF` file already has.
2. Find the next SESSION-N number by scanning prior entries.
3. Collect the HANDOFF fields. Infer from the current session where possible; ask the user only for fields that require judgment.
4. Format and append the block.
5. Run `validate-substrate` as a post-check.
6. Report the new block + validation result.

## HANDOFF block format

```
@YYYY-MM-DD|SESSION-N|
summary="1-3 sentences: what changed or was concluded."
changed="Files, code or continuity changed, or 'none'."
observed="Test results, failures, or facts established. Say what was not checked."
zoom_level=STRATEGIC|TACTICAL|OPERATIONAL
recommended_capability=economy|balanced|frontier|frontier_max
recommended_effort=low|medium|high|max
reason="Why the next work needs that capability."
task_queue=[
  {capability:"X", effort:"Y", task:"..."}
]
next_zoom_trigger="What should shift the zoom level."
signed="AI name | model | YYYY-MM-DD"
```

## Fields to gather

| Field | Source |
|---|---|
| date | today (system) |
| SESSION-N | next sequential number after last entry |
| zoom_level | from current HI Mode zoom — ask if uncertain |
| summary, changed, observed | what happened; say what was not checked |
| recommended_capability | what the next work needs, never a model name |
| recommended_effort | how hard the next work is |
| reason | one sentence — synthesize from session work |
| task_queue | list of `{capability, effort, task}` items; pull from open TODOs, plan items, and known follow-ups |
| next_zoom_trigger | one sentence — what condition flips the zoom level |
| signed | AI name + model + today's date |

## Ask the user (one consolidated question, not a barrage)

If any of the inferred values look wrong or uncertain, surface them in one AskUserQuestion call covering all the open decisions at once. Do not pepper the user with one question per field.

## Writeback rules

- Do not rewrite another session's block. Update your own while the session continues.
- The block goes at the bottom of the target file (after the last existing block).
- Preserve exact format — downstream tools parse this.

## Post-step

After writing the block, run `bash .claude/skills/validate-substrate/validate.sh`. If it fails, surface the failure to the user immediately — the HANDOFF is in but the substrate has a regression.

## When NOT to invoke

- Session made no material change (no code, no decisions, no state shift). HANDOFF blocks are signal, not ritual.
- User is mid-task and not winding down. HANDOFF is end-of-session.

## When to invoke

- User says "wrap this up" / "let's call it" / "end of session"
- Hitting a natural stopping point (phase complete, milestone shipped, blocker hit that needs human input)
- Context approaching compaction and you want the state captured cleanly before compression
