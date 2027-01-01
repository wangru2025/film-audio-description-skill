#!/usr/bin/env python3
"""Record a user-authorized title/credit omission bound to the current script and SRT."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def load(path): return json.loads(path.read_text(encoding="utf-8-sig"))
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path, value): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Bind a title/credit omission to exact user instruction and current artifacts.")
    parser.add_argument("project_dir"); parser.add_argument("event_id")
    parser.add_argument("--user-message-ref", required=True); parser.add_argument("--verbatim", required=True)
    parser.add_argument("--reason", required=True)
    args = parser.parse_args(); root = Path(args.project_dir).resolve()
    project = load(root / "project.json"); draft = root / "script/merged-draft.json"; srt = root / "script/review.srt"
    inventory_path = root / "timeline/title-credit-events.json"; inventory = load(inventory_path)
    events = inventory.get("events", []); matches = [event for event in events if str(event.get("id")) == args.event_id]
    if len(matches) != 1: raise SystemExit(f"Expected exactly one title event: {args.event_id}")
    if not draft.is_file() or not srt.is_file(): raise SystemExit("Current merged draft and review SRT are required")
    now = datetime.now(timezone.utc); record_path = root / "qc/title-omissions" / f"omission-{now.strftime('%Y%m%dT%H%M%S.%fZ')}-{uuid4().hex[:8]}.json"
    record = {"schema_version": 1, "event_id": args.event_id, "script_version": project.get("script_version"),
              "script_sha256": digest(draft), "review_srt_sha256": digest(srt),
              "approved_at": now.isoformat(), "user_message_ref": args.user_message_ref,
              "verbatim_user_approval": args.verbatim, "reason": args.reason}
    write(record_path, record)
    matches[0]["omission_approval"] = {"approval_record": record_path.relative_to(root).as_posix(),
                                          "script_version": project.get("script_version"), "reason": args.reason}
    write(inventory_path, inventory)
    print(json.dumps({"event_id": args.event_id, "approval_record": record_path.relative_to(root).as_posix()}, ensure_ascii=False))


if __name__ == "__main__": main()
