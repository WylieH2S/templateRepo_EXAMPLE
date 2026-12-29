"""Validate the D-80 machine headers against the rows and their filing sections."""

import json
import re
import sys
from datetime import date
from pathlib import Path

SECTIONS = {"# OPEN": "OPEN", "# BLOCKED": "BLOCKED", "# CLOSED": "CLOSED"}
FIELDS = {"id", "status", "lane", "capability", "effort", "raised", "closed", "reason"}
CAPABILITIES = {"economy", "balanced", "frontier", "frontier_max", "human"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}


def valid_date(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def check(lines):
    """Return the row count and mechanical findings. Never interpret row prose."""
    findings = []
    pending = None
    section = None
    seen = set()
    highest = 0
    rows = 0
    for number, line in enumerate(lines, start=1):
        body = re.match(r"^\[(D-([0-9]+))\]", line)
        if pending is not None and body is None:
            findings.append(f"line {pending[0]}: header must directly precede its row")
            pending = None
        if line in SECTIONS:
            section = SECTIONS[line]
            highest = 0
        elif line.startswith("@docket "):
            try:
                header = json.loads(line.removeprefix("@docket "))
            except ValueError:
                header = None
            pending = (number, header)
        elif body:
            rows += 1
            item_id, serial = body[1], int(body[2])
            if serial in seen:
                findings.append(f"{item_id}: duplicate docket ID")
            seen.add(serial)
            if serial < highest:
                findings.append(f"{item_id}: out of numeric order in {section}")
            highest = max(highest, serial)
            if pending is None:
                findings.append(f"{item_id}: missing @docket header")
                continue
            _, header = pending
            pending = None
            if not isinstance(header, dict) or header.keys() != FIELDS:
                findings.append(f"{item_id}: invalid JSON header or field set")
                continue
            if header["id"] != item_id or section is None or header["status"] != section:
                findings.append(f"{item_id}: header ID or status disagrees with row or section")
            for field in ("lane", "capability", "effort", "raised", "reason"):
                value = header[field]
                if value is not None and (not isinstance(value, str) or not value.strip()):
                    findings.append(f"{item_id}: {field} must be nonblank text or null")
            for field, allowed in (("capability", CAPABILITIES), ("effort", EFFORTS)):
                if isinstance(header[field], str) and header[field] not in allowed:
                    findings.append(f"{item_id}: unknown {field}")
            if section == "CLOSED":
                if not valid_date(header["closed"]):
                    findings.append(f"{item_id}: CLOSED requires a valid closed date")
            elif header["closed"] is not None:
                findings.append(f"{item_id}: closed date is only for CLOSED rows")
            if section in {"BLOCKED", "CLOSED"}:
                reason = header["reason"]
                if not isinstance(reason, str) or not reason.strip():
                    findings.append(f"{item_id}: {section} requires a reason")
    if pending is not None:
        findings.append(f"line {pending[0]}: trailing header without a row")
    if rows == 0:
        findings.append("no docket rows found")
    return rows, findings


if __name__ == "__main__":
    rows, findings = check(Path(sys.argv[1]).read_text(encoding="utf-8").splitlines())
    for finding in findings:
        print(f"warn|{finding}")
    if not findings:
        print(f"pass|{rows} row(s) have valid headers and agree with their sections")
