#!/usr/bin/env bash
# lefthook pre-push job `wrap-check`. A script, not a `run:` command: see lefthook.yml (D-75).
exec bash "$(git rev-parse --show-toplevel)/.agents/hooks/wrap-check.sh" push
