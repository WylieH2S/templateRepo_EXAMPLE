#!/usr/bin/env bash
# wrap-check.sh — has this session's work been handed off? One check, two callers:
#
#   push   (lefthook pre-push)              blocks the push, whoever the agent is
#   stop   (Claude and Codex Stop hooks)    asks the agent to wrap before it finishes
#
# The stop record is WRAP_CARRIER in .claude/drift-sweep.conf. "Wrapped" means the LAST
# complete handoff block in it was added or updated by a commit, and fewer than WRAP_LIMIT
# work commits (default 3) came after. Touching the file is not enough: the block itself has
# to change, and it needs summary=, recommended_capability=, task_queue= and signed= lines.
#
# HOW IT CAN PASS FALSELY: it reads structure, not meaning. A block of nonsense passes, and so
# does a pointless edit inside the last block. It also cannot see uncommitted work.
#
# A Stop hook fires after EVERY reply, not at the end of a session, so `stop` stays quiet until
# WRAP_LIMIT commits are waiting, and repeats only after WRAP_LIMIT more.
set -uo pipefail

mode="${1:-push}"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
root="$(git -C "$here" rev-parse --show-toplevel 2>/dev/null)" || exit 0
cd "$root" || exit 0

input=""
[ "$mode" = stop ] && [ ! -t 0 ] && input="$(cat)"
# Already continuing because of a stop hook: never hold the agent in a loop.
printf '%s' "$input" | grep -qE '"stop_hook_active"[[:space:]]*:[[:space:]]*true' && exit 0

conf=".claude/drift-sweep.conf"
setting() { sed -nE "s/^$1=\"?([^\"#]*)\"?.*/\\1/p" "$conf" 2>/dev/null | tail -1 | tr -d '[:space:]'; }
carrier="$(setting WRAP_CARRIER)"
limit="$(setting WRAP_LIMIT)"
case "$limit" in ''|*[!0-9]*|0) limit=3 ;; esac
[ -n "$carrier" ] || exit 0                           # no stop record: the template itself
git rev-parse -q --verify HEAD >/dev/null || exit 0   # nothing committed yet

# The last block at a commit, header through signed=. Prints nothing if it is incomplete.
last_block() {
  git show "$1:$carrier" 2>/dev/null | awk '
    /^@[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]\|/ { b=""; open=1; done=0 }
    open { b = b $0 "\n" }
    open && /^signed=/ { open=0; done=1 }
    END { if (done && b ~ /\nsummary=/ && b ~ /\nrecommended_capability=/ && b ~ /\ntask_queue=/) printf "%s", b }'
}

wrap=""
while IFS= read -r c; do
  now="$(last_block "$c")"
  [ -n "$now" ] && [ "$now" != "$(last_block "$c^")" ] && { wrap="$c"; break; }
done < <(git log --format=%H -- "$carrier")

count="$(git rev-list --count --no-merges ${wrap:+"$wrap.."}HEAD -- . ":(exclude)$carrier")"

mark="$(git rev-parse --git-path wrap-check-reminded)"
if [ "$count" -lt "$limit" ]; then rm -f "$mark"; exit 0; fi

if [ "$mode" = stop ]; then
  said="$(cat "$mark" 2>/dev/null || echo 0)"
  case "$said" in ''|*[!0-9]*) said=0 ;; esac
  [ "$said" -gt "$count" ] && said=0
  [ "$said" -gt 0 ] && [ "$count" -lt $((said + limit)) ] && exit 0
  echo "$count" > "$mark"
  printf '{"decision":"block","reason":"%s work commits have no handoff yet. Before finishing, add or update the handoff block at the end of %s (format: the top of that file), then commit it. Do not push unless the owner asked."}\n' "$count" "$carrier"
  exit 0
fi

echo "✗ Not wrapped: $count work commits since the last handoff block in $carrier (limit $limit)."
echo "  Add or update the block at the end of $carrier, commit it, then push again."
echo "  The format is at the top of that file. Changing other lines does not count."
exit 1
