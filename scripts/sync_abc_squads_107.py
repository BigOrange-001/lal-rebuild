"""Refresh the recovered ABC squad stages and their build manifest hashes."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "client/build.json"
RECOVERED = {
    185: "com.meng52.game.ui.element.LOL_TeamSet",
    186: "com.meng52.game.ui.element.ItemAvatarForTeam",
    187: "com.meng52.game.ui.panel.PanelTeamListInfo",
    188: "com.meng52.game.ui.panel.PanelEquipInfoSelect",
}


def sync_helpers():
    helpers = (ROOT / "client/src/abc_squads_107.aspart").read_text(encoding="utf-8").strip("\r\n")
    for index in ("002", "017", "045", "170"):
        path = ROOT / f"client/src/stages/{index}_GlobalFunction.as"
        original = path.read_bytes()
        newline = b"\r\n" if b"\r\n" in original else b"\n"
        start = b"      // BEGIN ABC SQUAD HELPERS" + newline
        end = b"      // END ABC SQUAD HELPERS"
        before, marker, remaining = original.partition(start)
        _, closing, after = remaining.partition(end)
        if not marker or not closing:
            raise ValueError(f"ABC helpers missing from {path}")
        updated = before + marker + helpers.encode().replace(b"\n", newline) + newline + closing + after
        if updated != original:
            path.write_bytes(updated)


def main():
    sync_helpers()
    settings = json.loads(MANIFEST.read_bytes())
    stages = settings["stages"]
    for index, qualified_name in RECOVERED.items():
        if not any(stage["index"] == index for stage in stages):
            name = qualified_name.rsplit(".", 1)[1]
            stages.append({"index": index, "class": qualified_name,
                           "source": f"client/src/stages/{index}_{name}.as"})
    for stage in stages:
        stage["source_sha256"] = hashlib.sha256((ROOT / stage["source"]).read_bytes()).hexdigest()
    settings["stage_count"] = len(stages)
    settings["unique_class_count"] = len({stage["class"] for stage in stages})
    original = MANIFEST.read_bytes()
    newline = "\r\n" if b"\r\n" in original else "\n"
    rendered = (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").replace("\n", newline).encode()
    if rendered != original:
        MANIFEST.write_bytes(rendered)


if __name__ == "__main__":
    main()
