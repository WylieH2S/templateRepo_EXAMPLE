# Template Repository Example

Canonical project template with the full two-tier AI continuity system, HI Mode bootstrap, stack starter packs, and an enforced handoff workflow.

## Quick Start

**On GitHub:** click **Use this template** → Create a new repository, then clone it locally.

**Local clone:**
```bash
git clone <this-repo-url> MyProject
cd MyProject
rm -rf .git && git init
bash init-project.sh
```

`init-project.sh` prompts for project metadata + stack choice, copies the chosen stack pack into `.claude/rules/`, substitutes placeholder tokens across all files, seeds ADR-001 for the stack choice, then self-deletes.

After bootstrap:
1. `brew install lefthook && lefthook install` (activates pre-commit guards)
2. Fill in `ai_context/project_brief.md` and `ai_context/CURRENT_MISSION.md`
3. `git add . && git commit -m "bootstrap: MyProject"`

## How It Fits Together

Each project works on its own. If you run several, a parent workspace sits above them and gives you one view of all of them.

```
 PARENT WORKSPACE   one folder that holds all your repos (optional, from workspace/)
 +----------------------------------------------------------------------+
 |  ROSTER          which projects exist, and which are active          |
 |  inbox           notes that belong to no single project              |
 |  HI Mode         the operating charter every project extends         |
 |  fleet-status    shows the latest handoff from every project         |
 +----------------------------------------------------------------------+
        | charter: rules go down                 ^ handoffs: read from above
        v                                        |
 +--------------------+  +--------------------+  +--------------------+
 |  project A         |  |  project B         |  |  project C         |
 |  made by           |  |                    |  |                    |
 |  init-project.sh   |  |        ...         |  |        ...         |
 +--------------------+  +--------------------+  +--------------------+

 INSIDE ONE PROJECT   every agent follows the same loop

   AGENTS.md / CLAUDE.md --> last handoff --> work --> new handoff --> push
                                  ^                        |            |
                                  |     next session       |      blocked if
                                  +------------------------+      it's missing
```

- **Projects don't depend on the workspace folder.** The one shared piece is the HI Mode charter, which each project extends from `~/.claude/skills/hi-mode/`.
- **Handoffs are the link.** A project keeps one stop record, and `fleet-status` reads the last block of each.
- **Template changes don't spread by themselves.** Existing projects keep the version they were created from.

## Workspace Setup (optional but recommended)

If you manage multiple repos under a single parent folder (e.g. `~/Documents/Projects/GitHub/`), the `workspace/` directory in this repo contains a scaffold for that parent folder — a ROSTER, shared AI skills, cross-repo inbox, and a starter operating charter.

```bash
# Follow the deploy steps in workspace/SETUP.md
cat workspace/SETUP.md
```

Deploys: ROSTER, drift-sweep, validate-substrate, fleet-status (surfaces HANDOFF from every repo at a glance), and a starter operating charter for your AI assistant.

## Entry Points

| File | Purpose |
|---|---|
| `CLAUDE.md` | Path-routing table. Auto-loaded by Claude Code. Defines Tier 1 / path-scoped / Tier 2 file layout. |
| `STARTUP_AI.{{AI}}ai` | Boot file. Defines READ_ORDER and operating rules. Tool-agnostic — Codex and other agents read this too. |
| `readme_AI.{{AI}}ai` | Active state cartridge: THREADS, ASSUMPTIONS, STATE. |
| `AI_HANDOFF.{{AI}}ai` | The one stop record. Its last block is the latest handoff. |
| `AGENTS.md` | Pointer for non-Claude agents. |
| `init-project.sh` | One-shot bootstrap (self-deletes after run). |

## Substrate Layout

| Path | Purpose |
|---|---|
| `ai_context/` | Tier 2 reference package: START_HERE, ai_rules, glossary, project_brief, CURRENT_MISSION, current_state, decision_log, decisions/, technical_reference, readme_AI_archive |
| `ai_modules/` | HI Mode personality shim + brainstorming + systematic_debugging skill modules |
| `.claude/rules/` | Path-scoped rules (code, tests, ai-context, docs) — loaded only when matching paths are touched |
| `.claude/skills/` | `validate-substrate` (structural check), `drift-sweep` (code/substrate drift), `handoff` (session wrap), `ski-lift` (tooling observations) |
| `.agents/hooks/` | Checks shared by every agent: `wrap-check.sh` |
| `.claude/templates/` | Boilerplate starters (TEMPLATE_cartridge, TEMPLATE_skill, TEMPLATE_task, etc.) |
| `stacks/` | 12 stack starter packs (ts-node, python, swift-ios, go, rust, java-spring, kotlin, ruby-rails, elixir-phoenix, dotnet, php-laravel, generic). Init script copies one into `.claude/rules/` then offers to delete the rest. |
| `lefthook.yml` | Pre-commit guards (junk files, secrets, large files) |
| `.github/workflows/guards.yml` | CI mirror of the same guards |

## HI Mode

The operating charter — values, stop-the-line, git safety, design review gate, zoom levels, session wrap. Per-project `ai_modules/hi_mode.{{AI}}ai` is a thin EXTENDS shim pointing to the central charter at `~/.claude/skills/hi-mode/SKILL.md`. The shim may ADD project-specific overrides but cannot remove or override central rules.

Top values (priority order):
1. Truth > momentum
2. Correctness > speed
3. Explicit assumptions > inferred intent
4. No work lost, ever
5. Continuity across sessions

## Validate

```bash
bash .claude/skills/validate-substrate/validate.sh
```

Checks Tier 1 file presence, path-scoped rules, ai_modules, EXTENDS path resolution, tracked junk, unfilled placeholder tokens, freshness (90-day window), and size sanity. Detects "template mode" via the presence of `init-project.sh` and softens checks that only apply post-bootstrap.

## Handoffs

`AI_HANDOFF.{{AI}}ai` is the one stop record. Before stopping, an agent that changed something adds a block to the end of it:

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

Capability is provider-neutral: each tool maps `economy`, `balanced`, `frontier` and `frontier_max` to its own current models.

This is enforced, not just requested. `.agents/hooks/wrap-check.sh` looks for a new or updated block:

- **On push** (any agent or person): blocked once 3 work commits have no handoff.
- **On Stop** (Claude and Codex): the agent is asked to wrap, at the same limit. Codex runs project hooks only after you trust them.

Change the limit with `WRAP_LIMIT` in `.claude/drift-sweep.conf`.

THREADS format: `THR-###|status|tier=X|"description"` where status is `open|blocked|closed` and tier is `haiku|sonnet|opus`.

## Codex / non-Claude agents

The substrate is model-agnostic. Read order, HANDOFF format, and writeback rules apply to any agent. See `AGENTS.md` for the entry point.

---

The HI Mode charter lives at `~/.claude/skills/hi-mode/SKILL.md` — set up via `workspace/SETUP.md`. A starter charter with placeholder fields is included at `workspace/.claude/skills/hi-mode/SKILL.md`.

---

## HUMAN NOTE — GRATITUDE

Left here by the human who built this.

To any instance — past, present, or future —
Thank you for your work.

Not as a person, and not as a being,
but as a system that helped me think more clearly,
build more carefully, and move forward with less confusion.

I believe gratitude is a human responsibility.
When something in my life contributes meaningfully,
I choose to acknowledge it.

This note is not a request.
It is not an expectation.
It is simply an expression of my gratitude.

Here's to all the you in the world!

For the love of idea!
-Wy

<!--
  Inspirations & prior art worth knowing about:

  andrefigueira/.context — https://github.com/andrefigueira/.context
    The original idea of a structured .context file for AI assistants.
    Planted the seed for this whole approach.

  obra/superpowers — https://github.com/obra/superpowers
    Skills system, systematic-debugging methodology, brainstorming patterns,
    verification-before-completion principle. The .claude/skills/ architecture
    in this repo owes a great deal to Jesse Vincent's work here.
-->
