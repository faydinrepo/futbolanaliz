"""Restore the pinned CC BY 4.0 Wyscout archives from their public mirror."""

import hashlib
import json
import shutil
import urllib.request

from train_goal_model import ROOT


def main():
    folder = ROOT / "data/wyscout"
    manifest = json.loads((folder / "sources.json").read_text(encoding="utf-8"))
    if manifest["licence"] != "CC-BY-4.0":
        raise ValueError("Unexpected Wyscout data licence")
    (folder / "raw").mkdir(parents=True, exist_ok=True)
    for source in manifest["files"]:
        if source["file"] not in ("events.zip", "matches.zip", "players.json", "teams.json"):
            raise ValueError("Unexpected Wyscout source filename")
        path = folder / "raw" / source["file"]
        if not path.exists():
            temporary = path.with_suffix(path.suffix + ".part")
            with urllib.request.urlopen(source["url"], timeout=60) as response, temporary.open("wb") as file:
                shutil.copyfileobj(response, file)
            if hashlib.sha256(temporary.read_bytes()).hexdigest() != source["sha256"]:
                raise ValueError(f"Downloaded Wyscout source changed: {path.name}")
            temporary.replace(path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError(f"Cached Wyscout source changed: {path.name}")
        print(f"Verified {path.name}", flush=True)


if __name__ == "__main__":
    main()
