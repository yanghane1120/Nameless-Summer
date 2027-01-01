#!/usr/bin/env python3
"""Publish due items from scheduled/queue.json into the static site.

Design goals (v1):
- Standard library only, so GitHub Actions needs no dependency install.
- All-or-nothing per run: every due item is validated and applied in
  memory first; if anything fails, no file is written.
- Idempotent: re-running with the same queue item never duplicates
  content (diary entries dedupe by id, HTML fragments by an embedded
  marker comment).
- publish_at is interpreted in Asia/Taipei when no offset is given.

Queue item types:
- diary_entry: insert `entry` into a JSON array file (default
  data/diary.json), newest date first.
- html_insert: insert `html` before/after a unique `marker` string in
  a target HTML file.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TAIPEI = ZoneInfo("Asia/Taipei")
QUEUE_REL = Path("scheduled/queue.json")
IMAGE_RE = re.compile(r"^assets/[\w./-]+$", re.UNICODE)


class PublishError(Exception):
    pass


def parse_publish_at(raw: str) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise PublishError(f"publish_at must be a non-empty string, got {raw!r}")
    text = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise PublishError(f"invalid publish_at {raw!r}: {exc}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TAIPEI)
    return dt


def safe_target(root: Path, rel: str) -> Path:
    if not isinstance(rel, str) or not rel.strip():
        raise PublishError(f"target must be a non-empty path, got {rel!r}")
    path = Path(rel)
    if path.is_absolute() or ".." in path.parts:
        raise PublishError(f"target must stay inside the repo: {rel!r}")
    if path.parts and path.parts[0] in {".github", "scheduled"}:
        raise PublishError(f"target may not point into {path.parts[0]}/: {rel!r}")
    resolved = (root / path).resolve()
    if root.resolve() not in resolved.parents and resolved != root.resolve():
        raise PublishError(f"target escapes the repo: {rel!r}")
    return root / path


def load_queue(root: Path) -> tuple[dict, list[dict]]:
    queue_path = root / QUEUE_REL
    if not queue_path.exists():
        return {"items": []}, []
    try:
        data = json.loads(queue_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PublishError(f"{QUEUE_REL} is not valid JSON: {exc}") from exc
    if isinstance(data, list):
        data = {"items": data}
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise PublishError(f'{QUEUE_REL} must be {{"items": [...]}}')
    items = data["items"]
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            raise PublishError(f"queue item must be an object: {item!r}")
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id.strip():
            raise PublishError(f"queue item missing string id: {item!r}")
        if item_id in seen:
            raise PublishError(f"duplicate queue id: {item_id}")
        seen.add(item_id)
        parse_publish_at(item.get("publish_at", ""))
    return data, items


def diary_dedupe_key(entry: dict) -> str:
    if isinstance(entry.get("id"), str) and entry["id"].strip():
        return "id:" + entry["id"].strip()
    title = entry.get("title")
    zh = title.get("zh-Hant", "") if isinstance(title, dict) else str(title or "")
    return f"date-title:{entry.get('date', '')}|{zh}"


def validate_diary_entry(entry: object) -> dict:
    if not isinstance(entry, dict):
        raise PublishError(f"diary entry must be an object: {entry!r}")
    date = entry.get("date")
    if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise PublishError(f"diary entry date must be YYYY-MM-DD: {date!r}")
    for field in ("title", "body"):
        value = entry.get(field)
        if isinstance(value, dict):
            if not str(value.get("zh-Hant", "")).strip():
                raise PublishError(f"diary entry {field} needs a zh-Hant text")
        elif not (isinstance(value, str) and value.strip()):
            raise PublishError(f"diary entry {field} must be text or a language map")
    image = entry.get("image")
    if image is not None:
        if not isinstance(image, str) or not IMAGE_RE.match(image) or ".." in image.split("/"):
            raise PublishError(f"diary entry image must be an assets/ path: {image!r}")
    return entry


def apply_diary_entry(root: Path, item: dict, pending: dict[Path, str]) -> str:
    target = safe_target(root, item.get("target", "data/diary.json"))
    entry = validate_diary_entry(item.get("entry"))
    if target in pending:
        current = pending[target]
    elif target.exists():
        current = target.read_text(encoding="utf-8")
    else:
        raise PublishError(f"diary target does not exist: {target.relative_to(root)}")
    try:
        entries = json.loads(current)
    except json.JSONDecodeError as exc:
        raise PublishError(f"{target.relative_to(root)} is not valid JSON: {exc}") from exc
    if not isinstance(entries, list):
        raise PublishError(f"{target.relative_to(root)} must contain a JSON array")
    key = diary_dedupe_key(entry)
    if any(isinstance(e, dict) and diary_dedupe_key(e) == key for e in entries):
        return "already present, skipped"
    # Keep the file newest-first, matching how the diary page sorts.
    pos = 0
    while pos < len(entries):
        other = entries[pos]
        other_date = other.get("date", "") if isinstance(other, dict) else ""
        if str(other_date) < entry["date"]:
            break
        pos += 1
    entries.insert(pos, entry)
    pending[target] = json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    return f"inserted into {target.relative_to(root)} at position {pos}"


def apply_html_insert(root: Path, item: dict, pending: dict[Path, str]) -> str:
    target = safe_target(root, item.get("target", ""))
    marker = item.get("marker")
    html = item.get("html")
    position = item.get("position", "before")
    if not isinstance(marker, str) or not marker:
        raise PublishError("html_insert needs a non-empty marker string")
    if not isinstance(html, str) or not html.strip():
        raise PublishError("html_insert needs a non-empty html fragment")
    if position not in {"before", "after"}:
        raise PublishError(f"html_insert position must be before/after: {position!r}")
    if target in pending:
        current = pending[target]
    elif target.exists():
        current = target.read_text(encoding="utf-8")
    else:
        raise PublishError(f"html target does not exist: {item.get('target')!r}")
    guard = f"<!-- scheduled:{item['id']} -->"
    if guard in current:
        return "already present, skipped"
    count = current.count(marker)
    if count != 1:
        raise PublishError(
            f"marker must occur exactly once in {target.relative_to(root)}, found {count}: {marker!r}"
        )
    fragment = f"{guard}\n{html.rstrip()}\n<!-- /scheduled:{item['id']} -->\n"
    if position == "before":
        updated = current.replace(marker, fragment + marker, 1)
    else:
        updated = current.replace(marker, marker + "\n" + fragment, 1)
    pending[target] = updated
    return f"inserted {position} marker in {target.relative_to(root)}"


APPLIERS = {"diary_entry": apply_diary_entry, "html_insert": apply_html_insert}


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def run(root: Path, now: datetime, dry_run: bool = False) -> list[str]:
    data, items = load_queue(root)
    due = [i for i in items if parse_publish_at(i["publish_at"]) <= now]
    due.sort(key=lambda i: parse_publish_at(i["publish_at"]))
    if not due:
        return [f"no due items at {now.astimezone(TAIPEI).isoformat()}"]
    pending: dict[Path, str] = {}
    report: list[str] = []
    for item in due:
        applier = APPLIERS.get(item.get("type", ""))
        if applier is None:
            raise PublishError(f"unknown queue item type: {item.get('type')!r} (id={item['id']})")
        result = applier(root, item, pending)
        report.append(f"{item['id']}: {result}")
    remaining = [i for i in items if i not in due]
    new_queue = dict(data)
    new_queue["items"] = remaining
    pending[root / QUEUE_REL] = json.dumps(new_queue, ensure_ascii=False, indent=2) + "\n"
    if dry_run:
        report.append(f"dry-run: would write {len(pending)} file(s), nothing written")
        return report
    for path, content in pending.items():
        atomic_write(path, content)
    report.append(f"published {len(due)} item(s), {len(remaining)} left in queue")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    parser.add_argument("--now", default=None, help="override current time, ISO 8601 (testing)")
    parser.add_argument("--dry-run", action="store_true", help="validate and report, write nothing")
    args = parser.parse_args(argv)
    now = parse_publish_at(args.now) if args.now else datetime.now(TAIPEI)
    try:
        for line in run(Path(args.root), now, dry_run=args.dry_run):
            print(line)
    except PublishError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
