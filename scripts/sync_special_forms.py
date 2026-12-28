"""Embed form mechanics without replacing older, independently edited skill blocks."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "client/src"
BEGIN = "      // BEGIN SPECIAL FORMS 107\n"
END = "      // END SPECIAL FORMS 107\n"
ANCHOR = "      private function mundoSkill("
PARTS = ("learn_forms_107", "link_forms_107", "siege_forms_107", "form_badges_107")


def sync():
    path = SRC / "stages/137_Avatar.as"
    text = path.read_text("utf8")
    if BEGIN in text:
        text = text[:text.index(BEGIN)] + text[text.index(END)+len(END):]
    assert text.count(ANCHOR) == 1
    block = "\n\n".join((SRC / (name + ".aspart")).read_text("utf8").strip("\n") for name in PARTS)
    path.write_text(text.replace(ANCHOR, BEGIN+block+"\n"+END+ANCHOR), "utf8", newline="")
    file = ROOT / "client/build.json"
    config = json.loads(file.read_text("utf8"))
    for stage in config["stages"]:
        if Path(stage["source"]).name in ("137_Avatar.as", "139_SkillSet.as", "175_GameMap.as"):
            stage["source_sha256"] = hashlib.sha256((ROOT / stage["source"]).read_bytes()).hexdigest()
    file.write_text(json.dumps(config, ensure_ascii=False, indent=2)+"\n", "utf8", newline="\r\n")


if __name__ == "__main__":
    sync()
