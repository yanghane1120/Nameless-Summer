#!/usr/bin/env python3
"""Local tests for .github/scripts/publish_scheduled.py.

Run from the output/repo root:
    python3 -m unittest discover -s tests -v
"""

import importlib.util
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / ".github" / "scripts" / "publish_scheduled.py"
spec = importlib.util.spec_from_file_location("publish_scheduled", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def diary_item(item_id="diary-20270104", publish_at="2027-01-04T18:00:00+08:00"):
    return {
        "id": item_id,
        "publish_at": publish_at,
        "type": "diary_entry",
        "entry": {
            "id": "00000000-0000-4000-8000-000000000001",
            "date": "2027-01-04",
            "image": "assets/diary/example-20270104.webp",
            "title": {"zh-Hant": "範例標題"},
            "body": {"zh-Hant": "範例內文。"},
        },
    }


class PublishScheduledTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "data").mkdir()
        (self.root / "scheduled").mkdir()
        (self.root / "data" / "diary.json").write_text(
            json.dumps(
                [{"id": "old-1", "date": "2026-12-24",
                  "title": {"zh-Hant": "舊篇"}, "body": {"zh-Hant": "舊內文"}}],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (self.root / "page.html").write_text(
            '<html><body><ul class="grid" id="grid">\n<li>old</li>\n</ul></body></html>\n',
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def write_queue(self, items):
        (self.root / "scheduled" / "queue.json").write_text(
            json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8"
        )

    def read_diary(self):
        return json.loads((self.root / "data" / "diary.json").read_text(encoding="utf-8"))

    def read_queue(self):
        return json.loads((self.root / "scheduled" / "queue.json").read_text(encoding="utf-8"))

    def test_not_due_yet_publishes_nothing(self):
        self.write_queue([diary_item()])
        now = datetime(2027, 1, 4, 17, 59, tzinfo=mod.TAIPEI)
        report = mod.run(self.root, now)
        self.assertIn("no due items", report[0])
        self.assertEqual(len(self.read_diary()), 1)
        self.assertEqual(len(self.read_queue()["items"]), 1)

    def test_due_diary_entry_inserted_newest_first_and_dequeued(self):
        self.write_queue([diary_item()])
        now = datetime(2027, 1, 4, 18, 0, tzinfo=mod.TAIPEI)
        mod.run(self.root, now)
        entries = self.read_diary()
        self.assertEqual([e["date"] for e in entries], ["2027-01-04", "2026-12-24"])
        self.assertEqual(self.read_queue()["items"], [])

    def test_rerun_same_item_does_not_duplicate(self):
        item = diary_item()
        self.write_queue([item])
        now = datetime(2027, 1, 4, 18, 5, tzinfo=mod.TAIPEI)
        mod.run(self.root, now)
        # Simulate the same item landing in the queue again (e.g. a
        # collaborator re-added it, or a push failed and was retried).
        self.write_queue([item])
        report = mod.run(self.root, now)
        self.assertIn("already present", report[0])
        self.assertEqual(len(self.read_diary()), 2)

    def test_taipei_timezone_naive_publish_at(self):
        # 18:00 Taipei == 10:00 UTC. At 09:59 UTC it must not publish;
        # at 10:00 UTC it must.
        self.write_queue([diary_item(publish_at="2027-01-04T18:00:00")])
        mod.run(self.root, datetime(2027, 1, 4, 9, 59, tzinfo=timezone.utc))
        self.assertEqual(len(self.read_diary()), 1)
        mod.run(self.root, datetime(2027, 1, 4, 10, 0, tzinfo=timezone.utc))
        self.assertEqual(len(self.read_diary()), 2)

    def test_html_insert_after_marker_and_idempotent(self):
        item = {
            "id": "shop-20270106",
            "publish_at": "2027-01-06T12:27:00+08:00",
            "type": "html_insert",
            "target": "page.html",
            "marker": '<ul class="grid" id="grid">',
            "position": "after",
            "html": "<li>new card</li>",
        }
        self.write_queue([item])
        now = datetime(2027, 1, 6, 12, 27, tzinfo=mod.TAIPEI)
        mod.run(self.root, now)
        page = (self.root / "page.html").read_text(encoding="utf-8")
        self.assertLess(page.index("new card"), page.index("<li>old</li>"))
        self.write_queue([item])
        report = mod.run(self.root, now)
        self.assertIn("already present", report[0])
        page = (self.root / "page.html").read_text(encoding="utf-8")
        self.assertEqual(page.count("new card"), 1)

    def test_bad_marker_fails_without_touching_files(self):
        good = diary_item()
        bad = {
            "id": "bad-1",
            "publish_at": "2027-01-04T18:00:00+08:00",
            "type": "html_insert",
            "target": "page.html",
            "marker": "<!-- does not exist -->",
            "position": "before",
            "html": "<p>x</p>",
        }
        self.write_queue([good, bad])
        before = (self.root / "data" / "diary.json").read_text(encoding="utf-8")
        with self.assertRaises(mod.PublishError):
            mod.run(self.root, datetime(2027, 1, 4, 18, 0, tzinfo=mod.TAIPEI))
        self.assertEqual((self.root / "data" / "diary.json").read_text(encoding="utf-8"), before)
        self.assertEqual(len(self.read_queue()["items"]), 2)

    def test_path_traversal_rejected(self):
        item = {
            "id": "evil-1",
            "publish_at": "2027-01-04T18:00:00+08:00",
            "type": "html_insert",
            "target": "../outside.html",
            "marker": "</main>",
            "html": "<p>x</p>",
        }
        self.write_queue([item])
        with self.assertRaises(mod.PublishError):
            mod.run(self.root, datetime(2027, 1, 4, 18, 0, tzinfo=mod.TAIPEI))

    def test_dry_run_writes_nothing(self):
        self.write_queue([diary_item()])
        report = mod.run(
            self.root, datetime(2027, 1, 4, 18, 0, tzinfo=mod.TAIPEI), dry_run=True
        )
        self.assertIn("dry-run", report[-1])
        self.assertEqual(len(self.read_diary()), 1)
        self.assertEqual(len(self.read_queue()["items"]), 1)


if __name__ == "__main__":
    unittest.main()
