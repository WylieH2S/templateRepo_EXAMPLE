"""Read-only D-83 L1 census over the manifest's local Git checkouts."""

import argparse
import json
import os
import re
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

CARD = "_waystone.chloeai"
STORE = ".repo-manager/memories/records"
ID = r"mem-[A-Za-z0-9_-]+"
REPO = r"[A-Za-z0-9_.-]+"


def repositories(manifest):
    """Read the same repositories: name/path subset as fleet-freshness.sh."""
    match = re.search(r"(?m)^repositories:[ \t]*\n((?:(?:[ #][^\n]*)?\n)*)", manifest)
    if match is None:
        raise ValueError("missing repositories list")
    entries = {}
    for item in re.split(r"(?m)^  - name:[ \t]*", match[1])[1:]:
        name = item.splitlines()[0].strip()
        path = re.search(r'(?m)^    path:[ \t]*(?:"([^"\n]+)"|([^#\n]+))', item)
        if not re.fullmatch(REPO, name) or name in entries or path is None:
            raise ValueError("invalid or duplicate repository entry")
        entries[name] = Path((path[1] or path[2]).strip()).expanduser()
    if "repoManager" not in entries:
        raise ValueError("missing repoManager entry")
    return entries


def tracked(root, pattern):
    if not (root / ".git").exists():
        raise ValueError("local checkout missing")
    result = subprocess.run(
        ["git", "-C", root, "ls-files", "-z", "--", pattern],
        capture_output=True, check=True, timeout=5,
    )
    return sorted({os.fsdecode(p) for p in result.stdout.split(b"\0") if p})


def read_owned_file(root, path):
    file = root / path
    if file.resolve() != file.absolute() or not file.is_file():
        raise ValueError("missing or symlinked file")
    return file.read_text(encoding="utf-8")


def card_ids(text):
    parts = re.split(r"(?m)^---[ \t]*$", text, maxsplit=2)
    if len(parts) != 3:
        raise ValueError("missing card frontmatter")
    fields = re.findall(r"(?m)^memories:([^\n]*)\n((?:[ \t]+[^\n]*\n|[ \t]*\n)*)", parts[1])
    if not fields:
        return set()
    if len(fields) != 1:
        raise ValueError("duplicate memories field")
    tail, block = fields[0]
    if tail.split("#", 1)[0].strip() not in ("", "[]"):
        raise ValueError("memories must use the block-list form")
    ids = set()
    for line in block.splitlines():
        entry = line.split("#", 1)[0].strip()
        if not entry:
            continue
        match = re.fullmatch(r"-\s+(?:(" + ID + r")|'(" + ID + r")'|\"(" + ID + r")\")", entry)
        if not match:
            raise ValueError("invalid memories list item")
        ids.add(next(value for value in match.groups() if value))
    if tail.split("#", 1)[0].strip() == "[]" and ids:
        raise ValueError("memories cannot combine inline and block lists")
    return ids


def record_metadata(text, memory_id):
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("id") != memory_id:
        raise ValueError("record ID does not match its filename")
    state = data.get("state")
    if state == "tombstone":
        return state, None, None
    if state not in ("ratified", "provisional"):
        raise ValueError("unrecognized portable record state")
    owner = data.get("relationship_waystone")
    if not isinstance(owner, str):
        raise ValueError("missing record owner")
    parts = PurePosixPath(owner).parts
    if (len(parts) < 2 or not re.fullmatch(REPO, parts[0]) or parts[-1] != CARD
            or ".." in parts or str(PurePosixPath(owner)) != owner):
        raise ValueError("owner must be a repo-qualified card path")
    created = None
    if state == "provisional":
        stamp = data.get("created_at")
        if not isinstance(stamp, str):
            raise ValueError("missing provisional timestamp")
        created = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if created.tzinfo is None:
            raise ValueError("provisional timestamp needs a timezone")
    return state, owner, created


def emit(level, category, message):
    # One result per shell record. Printable IDs and paths only; never memory text.
    print(f"{level}|{category}|{message.replace(chr(10), ' ').replace(chr(13), ' ')}")


def scan(manager, projects, warn_days, now):
    findings = incomplete = provisionals = 0

    def finding(category, message):
        nonlocal findings
        findings += 1
        emit("warn", category, message)

    def unavailable(message):
        nonlocal incomplete
        incomplete += 1
        emit("warn", "librarian-scan", message)

    repos = {}
    scanned = set()
    cards = {}
    unreadable_cards = set()
    records = {}
    try:
        repos = repositories((manager / ".repo-manager/fleet_manifest.yaml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        unavailable("fleet manifest is unavailable or invalid")
    for name, root in repos.items():
        root = manager if name == "repoManager" else root.resolve()
        try:
            paths = tracked(root, f":(glob)**/{CARD}")
        except (OSError, ValueError, subprocess.SubprocessError):
            unavailable(f"{name}: could not enumerate the local Git checkout")
            continue
        scanned.add(name)
        for path in paths:
            key = f"{name}/{path}"
            try:
                cards[key] = card_ids(read_owned_file(root, path))
            except (OSError, ValueError, RuntimeError):
                unreadable_cards.add(key)
                unavailable(f"{key}: card or memories list could not be read")

    store = manager / STORE
    store_ready = False
    if store.is_dir() and store.resolve() == store:
        try:
            paths = tracked(manager, f":(glob){STORE}/*.json")
            store_ready = True
            for path in paths:
                memory_id = Path(path).stem
                if re.fullmatch(ID, memory_id) and not (manager / path).exists():
                    continue
                try:
                    if not re.fullmatch(ID, memory_id):
                        raise ValueError("invalid memory filename")
                    records[memory_id] = record_metadata(read_owned_file(manager, path), memory_id)
                except (OSError, ValueError, RuntimeError):
                    records[memory_id] = None
                    unavailable(f"{path}: invalid portable memory metadata")
        except (OSError, ValueError, subprocess.SubprocessError):
            unavailable("portable memory records could not be enumerated")
    else:
        unavailable("portable memory store unavailable; record checks were skipped")

    if store_ready:
        for card, ids in cards.items():
            for memory_id in sorted(ids):
                record = records.get(memory_id)
                if memory_id not in records or (record is not None and record[0] == "tombstone"):
                    finding("dangling-memory-id", f"{card} names unavailable {memory_id}")

    for memory_id, metadata in records.items():
        if metadata is None:
            continue
        state, owner, created = metadata
        if repos and owner and owner.split("/", 1)[0] not in repos:
            finding("orphan-record", f"{memory_id} names unregistered owner {owner}")
        elif owner and owner.split("/", 1)[0] in scanned and owner not in unreadable_cards:
            if memory_id not in cards.get(owner, ()):
                finding("orphan-record", f"{memory_id} is absent from owner card {owner}")
        if state == "provisional":
            provisionals += 1
            age = now - created
            if age.total_seconds() < 0:
                unavailable(f"{memory_id}: provisional timestamp is in the future")
            elif age.days >= warn_days:
                finding("provisional-staleness", f"{memory_id} is {age.days} days old (threshold {warn_days})")
            else:
                emit("info", "librarian-scan", f"{memory_id}: provisional age {age.days} day(s)")

    try:
        for key in sorted(projects.iterdir()) if projects.exists() else ():
            memory = key / "memory"
            if not key.is_symlink() and memory.is_dir() and not memory.is_symlink():
                finding("unsymlinked-project-key", f"{key.name}/memory is a host-local directory")
    except OSError:
        unavailable("local Claude project keys could not be enumerated")

    status = "INCOMPLETE" if incomplete else ("FINDINGS" if findings else "EMPTY")
    emit("info", "librarian-scan",
         f"{now.isoformat(timespec='seconds')} {socket.gethostname()} {status}; "
         f"{len(scanned)}/{len(repos)} local repos, {len(cards)} cards, "
         f"{len(records)} record entries, {provisionals} provisionals, "
         f"{findings} findings, {incomplete} unavailable inputs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manager", type=Path)
    parser.add_argument("--warn-days", type=int, default=30)
    args = parser.parse_args()
    if args.warn_days < 1:
        parser.error("--warn-days must be positive")
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    scan(args.manager.resolve(), claude / "projects", args.warn_days, datetime.now(timezone.utc))


if __name__ == "__main__":
    main()
