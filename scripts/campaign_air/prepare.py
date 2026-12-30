"""Build the offline AIR runner from a compiled game SWF and the matching AS sources."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOLS = ROOT.parent / "toolchain" if (ROOT.parent / "toolchain").exists() else ROOT / "toolchain"
WORK = ROOT / "build" / "campaign-air"


def edit(name):
    return (ROOT / "client/src/stages" / (name + ".as")).read_text("utf8")


def put(s):
    # References to particle metadata must still return an object for the animation calls.
    s = s.replace("DisplayTools.getAttrs(", "GameMap.emptyArt(")
    if "public class GameMap extends" in s:
        s = s.replace("public var captured:Object;", """
      public function rolls():int {return Random.seedNum;}
      public static function emptyArt(... rest):Object {return {};}
      public var captured:Object;""")
    # Add explicit imports required by AIR mxmlc for the FFDec source.
    names = set(re.findall(r"\b(?:starling|flash)\.[a-z.]*\.[A-Z]\w*\b", s))
    imports = "".join("import " + name + ";\n" for name in sorted(names) if not name.endswith(".Sprite"))
    s = s.replace("public class ", imports + "public class ", 1)
    package = re.search(r"package ([\w.]+)", s)[1].replace(".", "/")
    path = WORK / "src" / package / (re.search(r"public class (\w+)", s)[1] + ".as")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(s, "utf8")


def fn(s, name, body):
    """Substitute a method body, skipping braces in strings and comments."""
    m = re.search(r"function\s+" + name + r"\s*\([^)]*\)[^{]*\{", s)
    if m is None:
        raise ValueError(name)
    i = m.end()
    depth = 1
    tokens = r"""//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[{}]"""
    for token in re.finditer(tokens, s[i:]):
        if token.group() == "{":
            depth += 1
        if token.group() == "}":
            depth -= 1
            if depth == 0:
                j = i + token.start()
                return s[:i] + "\n" + (body(s[i:j]) if callable(body) else body) + "\n" + s[j:]
    raise ValueError("Unterminated method " + name)


def prepare():
    # Enter the client's built-in battle replay path with server-issued panels.
    # Keep checkAction, nextAction, checkLineLose, checkWin and the request builder.
    m = edit("175_GameMap")
    m = m.replace("public function GameMap(", """public var captured:Object;
      public static var sample:Object;
      public var timeline:Array=[];
      public function GameMap(""")
    m = fn(m, "GameMap", """
         super();
         GlobalData.$setPVE();
         lastCid=param1;diff=param2;lastDiff=diff;
         m_data=new GameMapData(sample.stage);re={data:sample.start};
         isInit=true;isLoad=true;initMap();isLoad=false;
         randomSeed=int(re.data.seed);
         initByOrgin(re);
    """)
    for name in ("autoPos", "autoSort"):
        m = fn(m, name, "")
    m = fn(m, "endFight", lambda body: body[:body.index("if(!param1 && re)")])
    m = m.replace("PanelGameEndAward.captureStatisticsSnapshot()", "{}")
    m = fn(m, "submitBattleFinish", lambda b: b[:b.index("SendServiceAMFFun.send_user_battle_finish")]
           + "captured=request;")
    m = fn(m, "startAction", lambda b: b + """
         if(roundNum<4) timeline.push([roundNum+1,param1.team,param1.id,param1.pos,param1.hp]);""")
    # Suppress the drop preview (uses Random.seed2), start banner, sound and HUD.
    for line in ("_loc3_.uiLayer.refreashRound(roundNum + 1);", "GameMapLayer.gl.uiLayer.refreashRound(roundNum + 1);",
                 "GameMapLayer.gl.uiLayer.refreshPause108();", "readyDrop();",
                 "_loc2_.delayCall(_loc2_.infoLayer.addStartFight,0.5);",
                 '_loc2_.delayCall(SoundManager.getOnlyExample().playSound,0.7,"startFight",0.9);',
                 "_loc2_.uiLayer.addName();"):
        m = m.replace(line, "")
    put(m.replace("GlobalData.$mGameClassObject.touchable = true;", "void(0);"))

    layer = edit("177_GameMapLayer")
    layer = fn(layer, "init", "fpsLv=FPS_LIST.length-1; juggler=new Juggler();infoLayer=new InfoLayer();")
    for name in ("clearAvatar", "addTween", "closeLine", "sortAvatar"):
        layer = fn(layer, name, "")
    layer = fn(layer, "delayCall", lambda b: """
        if(param1==infoLayer.showSkill || param1==infoLayer.popTextForAvatar || param1==infoLayer.popText ||
           param1==infoLayer.popInjuredForAvatar || param1==DisplayTools.addEffects ||
           param1==DisplayTools.addBullet || param1==SoundManager.getOnlyExample().playSound) return;
    """ + b)
    layer = layer.replace("public class GameMapLayer",
                          "import com.meng52.game.ui.effect.DisplayTools;\n   public class GameMapLayer")
    layer = fn(layer, "addAvatar",
               "var layer:AvatarLayer=new AvatarLayer(); layer.line=param1.line;layer.addChild(param1.fightRes);")
    put(fn(layer, "getLineSpr", "return new Sprite();"))

    avatar = fn(edit("137_Avatar"), "newFightRes", "return new Sprite();")
    for name in ("showBuff", "hideRange", "refreshPos", "queueVitalBar104", "resSwing", "kaisaShowPlasma104",
                 "refreshFormBadges107", "showLaneShockwave"):
        avatar = fn(avatar, name, "")
    for name in ("heroFxClaim106", "fxEnsure104"):
        avatar = fn(avatar, name, "return false;")
    put(avatar.replace("_loc3_.infoLayer.popInjuredForAvatar(_loc4_,this,65280,35,0.75);", ""))
    put(edit("139_SkillSet"))
    shutil.copyfile(HERE / "Play.as", WORK / "src/Play.as")


def build(template, tools=TOOLS):
    java = tools / "java/bin/java.exe"
    air = tools / "air-sdk"
    WORK.mkdir(parents=True, exist_ok=True)
    subprocess.run([java, "-cp", tools / "ffdec/ffdec.jar", HERE / "Swc.java",
                    template.resolve(), WORK / "base.swc"], check=True)
    prepare()
    subprocess.run([java, f"-Dflexlib={air / 'frameworks'}", "-jar", air / "lib/mxmlc-cli.jar",
                    f"-load-config={air / 'frameworks/air-config.xml'}", "-library-path+=base.swc",
                    "-debug=false", "-optimize=true", "-omit-trace-statements=true",
                    "-strict=false", "-warnings=false", "-output=Play.swf", "src/Play.as"], cwd=WORK, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("--tools", type=Path, default=TOOLS)
    args = parser.parse_args()
    build(args.template, args.tools.resolve())
