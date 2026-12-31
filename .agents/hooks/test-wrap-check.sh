#!/usr/bin/env bash
# Fires wrap-check.sh on purpose in a temporary repo. Run after changing it.
set -uo pipefail
src="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/wrap-check.sh"
t="$(mktemp -d)"; trap 'rm -rf "$t"' EXIT; cd "$t" || exit 1
fails=0
ok() { if [ "$2" = "$3" ]; then echo "ok    $1"; else echo "FAIL  $1: expected '$2', got '$3'"; fails=$((fails+1)); fi; }
save() { git add -A; git -c core.hooksPath=/dev/null commit -qm "$1"; }
work() { for _ in $(seq "$1"); do echo x >> code.txt; save work; done; }
block() { printf '\n@2026-01-0%s|SESSION-%s|\nsummary="did %s"\nrecommended_capability=economy\ntask_queue=[]\n%s' "$1" "$1" "$1" "${2-signed=\"AI | m | d\"
}" >> H.txt; }
push() { bash .agents/hooks/wrap-check.sh push >/dev/null && echo pass || echo block; }
stop() { printf '%s' "${1:-{\}}" | bash .agents/hooks/wrap-check.sh stop | grep -q '"decision":"block"' && echo remind || echo quiet; }

git init -q; git config user.name t; git config user.email t@example.invalid
mkdir -p .agents/hooks .claude; cp "$src" .agents/hooks/
work 5;                          ok "no stop record configured" pass "$(push)"
printf 'WRAP_CARRIER="H.txt"\nWRAP_LIMIT=3   # note\n' > .claude/drift-sweep.conf
echo "format: @YYYY-MM-DD|SESSION-N|" > H.txt; block 1; save start
                                 ok "just wrapped" pass "$(push)"
work 2;                          ok "2 commits, under the limit" pass "$(push)"; ok "2 commits, Stop" quiet "$(stop)"
work 1;                          ok "3 commits, no handoff" block "$(push)"
                                 ok "loop guard" quiet "$(stop '{"stop_hook_active": true}')"
                                 ok "3 commits, Stop" remind "$(stop)"; ok "next reply, Stop" quiet "$(stop)"
work 2;                          ok "2 more commits, Stop" quiet "$(stop)"
work 1;                          ok "3 more commits, Stop" remind "$(stop)"
echo "; touched" >> H.txt; save touch; ok "junk line in the record" block "$(push)"
block 2 ""; save unsigned;       ok "unsigned block" block "$(push)"
echo 'signed="AI | m | d"' >> H.txt; save signed; ok "complete block" pass "$(push)"; ok "wrapped, Stop" quiet "$(stop)"
work 3;                          ok "3 commits later" block "$(push)"
sed -i.bak 's/did 2/did 2 and more/' H.txt; rm H.txt.bak; echo y >> code.txt; save "update own block with work"
                                 ok "own block updated" pass "$(push)"
work 3; sed -i.bak 's/did 1/rewrote old/' H.txt; rm H.txt.bak; save old
                                 ok "only an old block edited" block "$(push)"
echo; [ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
