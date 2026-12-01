"""Compile and run the production AS3 scheduler and painter in the AIR desktop runtime."""
from pathlib import Path
import argparse
import json
import sys
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "client/src"
TOOLS = ROOT.parent / "toolchain"


# Hero family, tier, normal/captain slot and expected presentation in the shipped roster.
ROUTES = """
1021 56 1 goldWave
1222 56 1 prism
1099 56 1 venomArrow
1027 56 0 lightning
1136 56 0 sunbeam
1131 56 1 tide
1068 56 1 bounce
1078 56 0 glaive
1078 456 1 ricochetBlade
1030 56 0 ricochetShot
1023 56 1 ricochetKnife
1003 56 0 runeBolt
1022 56 0 orb
1115 56 0 rocket
1115 56 1 deathRocket
1125 56 0 bomb
1125 56 1 bomb
1068 56 0 pillar
1099 56 0 cask
1071 56 1 magnet
1071 56 0 pulse
1045 56 1 growth
1093 56 0 gem
1095 56 0 clocks
1096 56 0 pickCard
1096 56 1 aces
1082 56 1 spores
1052 56 1 bait
1124 56 1 wall
1079 56 1 crows
1214 56 0 verdictCard
1023 56 0 knife
1142 56 0 spiritArrow
1202 56 0 frostArrow
1002 56 0 frostArrow
1014 56 1 hex
"""


def routes():
    sys.path[:0] = [str(ROOT / "server"), str(TOOLS / "pythonlibs")]
    from gateway import load_game_config
    from prepared_config import SOURCE
    cfg = load_game_config(SOURCE)["cfg"]
    rows = []
    for row in ROUTES.strip().splitlines():
        family, tiers, slot, mode = row.split()
        for tier in tiers:
            hero = "A_" + family + "_" + tier
            skill = cfg["skill"][cfg["avatar"][hero]["pl"][10 + int(slot)]]
            rows.append([hero, skill["name"], skill["skill"], mode])
    return rows


def render(output):
    output.mkdir(parents=True, exist_ok=True)
    core = (CLIENT / "hero_fx_core_106.aspart").read_text("utf-8")
    helpers = core.split("// BEGIN HERO FX HELPERS 106", 1)[1].split("// END HERO FX HELPERS 106", 1)[0]
    bodies = [(CLIENT / filename).read_text("utf-8") for filename in ("volley_fx_106.aspart", "volley_art_106.aspart")]
    avatar = (CLIENT / "stages/137_Avatar.as").read_text("utf-8")
    if not all(body.strip() in avatar for body in bodies):
        raise AssertionError("AIR build stage differs from the authored FX")
    fixture = (ROOT / "scripts/volley_fx_fixture.as").read_text("utf-8")
    sdk = TOOLS / "air-sdk"
    with tempfile.TemporaryDirectory(prefix="lal-volley-") as temp:
        work = Path(temp)
        source = work / "VolleyFixture.as"
        skillset = (CLIENT / "stages/139_SkillSet.as").read_text("utf-8")
        start = skillset.index("      private function planRicochetBursts(")
        end = skillset.index("      private function getActionPolicy(", start)
        fixture = fixture.replace("/*RICOCHET*/", skillset[start:end])
        fixture = fixture.replace("/*ROUTES*/", json.dumps(routes(), ensure_ascii=False))
        source.write_text(fixture.replace("/*PRODUCTION*/", helpers + "\n".join(bodies)), encoding="utf-8")
        subprocess.run([TOOLS / "java/bin/java.exe", f"-Dflexlib={sdk / 'frameworks'}",
                        "-jar", sdk / "lib/mxmlc-cli.jar", "+configname=air", "-debug=true",
                        "-output", work / "fixture.swf", "--", source], check=True, timeout=120)
        app = work / "app.xml"
        app.write_text('<application xmlns="http://ns.adobe.com/air/application/51.4"><id>lal.volley.fixture</id>'
                       '<filename>VolleyFixture</filename><versionNumber>1.0</versionNumber><initialWindow>'
                       '<content>fixture.swf</content><visible>false</visible></initialWindow></application>', encoding="utf-8")
        result = subprocess.run([sdk / "bin/adl.exe", app, work, "--", output.resolve()], timeout=90)
        report = (output / "result.txt").read_text("utf-8")
        if result.returncode or not report.startswith("PASS"):
            raise AssertionError(report)
        return report


class VolleyPresentationTests(unittest.TestCase):
    def test_casts_and_painted_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            render(Path(directory))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "build/hero-master/volley-check")
    print(render(parser.parse_args().out))
