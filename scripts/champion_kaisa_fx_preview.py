"""Render Champion Kai'Sa's effects with the game's own effect code.

The group-W painters and timelines in client/src/champion_kaisa_fx_106.aspart (plus the
shared pure helpers of hero_fx_core_106.aspart) are pasted into the Demonblade AIR
harness, compiled with mxmlc and run with adl. Claimed hits land HFX_W_HIT106 (0.25 s)
after the claim, so damage numbers here appear 0.25 s after each hit effect starts.
Persistent states (beacon, guard-wing share) are drawn from hfxWPose106 as "state_*".

    python scripts/champion_kaisa_fx_preview.py [--out DIR]
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import demonblade_fx_preview as demon  # noqa: E402

ROOT = demon.ROOT
TOOLS = demon.TOOLS
FX = ROOT / 'client/src/champion_kaisa_fx_106.aspart'
CORE = ROOT / 'client/src/hero_fx_core_106.aspart'
TEXTURES = ['glow', 'dot', 'spark', 'streak', 'lance', 'dart', 'feather', 'plume', 'wing', 'panel', 'hex', 'shard',
            'crescent', 'ring', 'swirl']
SOLID = ['lance', 'dart', 'feather', 'wing']
OTHER_ART = ['A_1001_5', 'A_1002_5', 'A_1005_5', 'A_1004_5']
HIT = .25
WHITE, GREEN, ICE, VIOLET = 0xFFFFFF, 0x66FF66, 0x7FD8FF, 0xB89CFF
LANES = (100, 240, 380)


def kaisa(x, y, label='冠军-卡莎', hp=.9):
    return dict(art='kaisa', team=1, x=x, y=y, hp=hp, label=label)


def foe(art, x, y, hp=1.0):
    return dict(art=art, team=2, x=x, y=y, hp=hp)


def ally(x, y, hp=.8):
    return dict(art='A_1004_5', team=1, x=x, y=y, hp=hp)


def hit(kind, src, tgt, at, seed, text=None, color=WHITE):
    """A claimed hit: effect at `at`, damage number HIT later."""
    fx = dict(kind=kind, src=src, tgt=tgt, at=at, seed=seed)
    pop = dict(unit=tgt, at=at + HIT, text=text, color=color) if text else None
    return fx, pop


def scene(id, title, dur, note, units, fx, texts=(), moves=(), hp=()):
    return dict(id=id, title=title, dur=dur, note=note, units=units, fx=fx, texts=list(texts), moves=list(moves), hp=list(hp))


def build_scenes():
    scenes = []
    # 0 Kai'Sa, 1-3 enemies.
    shots = [hit('bolt', 0, 1 + i % 2, .3 + i * .55, 10 + i, f'-{860 + 41 * i}') for i in range(3)]
    scenes.append(scene(
        'basic', '普攻 · 冰晶飞镖', 2.2,
        '普攻射出一枚冰晶飞镖，沿微弧线飞行、甩落一片黑羽，命中时溅出几片冰晶，不遮挡伤害数字。',
        [kaisa(240, 580), foe('A_1001_5', 240, 300), foe('A_1002_5', 200, 214)],
        [f for f, _ in shots], [p for _, p in shots]))

    # 0 Kai'Sa, 1 front, 2 second, 3 enemy hero in another lane.
    slash1, pop1 = hit('slash', 0, 1, .38, 21, '-1320')
    slash2, pop2 = hit('slash', 0, 2, .38, 22, '-1105')
    lance, pop3 = hit('lance', 0, 3, .8, 23, '-2874', ICE)
    scenes.append(scene(
        'seeker', '虚空索敌', 3.2,
        '双翼合拢成护盾，冲到本路最前排前方，对近处两名敌人交叉翼刃斩并击退；随后双翼一展，掷出冰晶长矛穿越分路：'
        '目标先被六角准星锁定，长矛裹着双螺旋光带飞行，贯穿、碎裂，留下猎空信标（准星缓转、头顶悬浮晶体）。',
        [kaisa(240, 600), foe('A_1001_5', 240, 300), foe('A_1002_5', 200, 226), foe('A_1005_5', 380, 200)],
        [dict(kind='wrap', src=0, tgt=0, at=.12, seed=20), slash1, slash2, lance,
         dict(kind='state_beacon', src=3, tgt=3, at=.8 + HIT + .45, seed=3)],
        [pop1, pop2, pop3, dict(unit=0, at=.12, text='护盾', color=ICE)],
        moves=[dict(unit=0, at=.2, len=.18, x=240, y=420), dict(unit=1, at=.63, len=.2, x=240, y=262),
               dict(unit=2, at=.63, len=.2, x=200, y=190)],
        hp=[dict(unit=1, at=.63, value=.62), dict(unit=2, at=.63, value=.7), dict(unit=3, at=1.05, value=.45)]))

    def apex_scene(id, blade):
        # 0 Kai'Sa, 1 ally already in the target lane, 2-4 enemies of the target lane.
        units = [kaisa(LANES[0], 600, label='冠军-卡莎（破阵翼）' if blade else '冠军-卡莎（守御翼）'), ally(LANES[2], 610),
                 foe('A_1001_5', LANES[2], 300), foe('A_1002_5', 340, 200), foe('A_1005_5', 420, 140)]
        land = .35
        fx = [dict(kind='apex', src=0, tgt=2, at=land, seed=31)]
        texts = [dict(unit=0, at=land, text='登峰造极', color=ICE)]
        for i, tgt in enumerate((2, 3, 4)):
            f, p = hit('impale', 0, tgt, land, 40 + i, f'-{2310 + 150 * i}', ICE)
            fx.append(f)
            texts.append(p)
        fx.append(dict(kind='wardb' if blade else 'ward', src=0, tgt=1, at=land + .05, seed=35))
        fx.append(dict(kind='edge' if blade else 'aegis', src=0, tgt=0, at=land + .05, seed=36))
        if not blade:
            fx.append(dict(kind='state_share', src=0, tgt=0, at=land + 1.0, seed=7))
            for n, at in enumerate((2.0, 2.45)):
                fx.append(dict(kind='share', src=0, tgt=1, at=at, seed=60 + n))
                texts.append(dict(unit=0, at=at, text=f'-{420 + 30 * n}', color=WHITE, size=16))
        for i, tgt in enumerate((2, 3, 4)):
            fx.append(dict(kind='state_beacon', src=tgt, tgt=tgt, at=land + HIT + .35, seed=4 + i))
        moves = [dict(unit=0, at=.05, len=.28, x=LANES[2], y=420),
                 dict(unit=3, at=land, len=.22, x=362, y=236), dict(unit=4, at=land, len=.22, x=400, y=196)]
        texts.append(dict(unit=1, at=land + .1, text='净化 · 护盾' + (' · 力量' if blade else ''), color=VIOLET if blade else ICE, size=16))
        return scene(
            id, '登峰造极 · ' + ('破阵翼' if blade else '守御翼'), 3.2 if not blade else 2.4,
            ('飞往目标分路：脚下冰蓝旋流把敌人卷到一起，六柄翼刃（黑羽与冰晶交替）在头顶盘旋后同时刺下，冰晶尖刺扇形破土、黑羽四散；'
             '每个被击中的敌人头上落下一枚冰晶、打上信标。本路友军被双翼裹住并升起净化光点。')
            + ('破阵翼：双翼向后疾扫留下紫色残影，友军身上升起紫色力量光流。' if blade else
               '守御翼：双翼张开成银色护盾，两圈嘲讽波纹荡开；分摊伤害期间双翼半张，友军挨打时一缕银光传回卡莎。'),
            units, fx, texts, moves,
            hp=[dict(unit=2, at=land + HIT, value=.5), dict(unit=3, at=land + HIT, value=.55), dict(unit=4, at=land + HIT, value=.6)])

    scenes.append(apex_scene('apex_guard', False))
    scenes.append(apex_scene('apex_blade', True))

    # 0 Kai'Sa, 1 ally changing lanes, 2 marked enemy in the ally's new lane, 3 second ally already there.
    scenes.append(scene(
        'escort', '折翼同频 → 引爆信标', 2.6,
        '友军换路时，一片黑羽从卡莎身边飞向友军并化作双翼将其裹住（净化与护盾）。友军进入带信标的分路，信标引爆：'
        '准星先向内坍缩，随即碎成六片冰晶；同路友军头上飘落光羽回复生命。',
        [kaisa(LANES[0], 600), ally(LANES[0], 470), foe('A_1001_5', LANES[1], 300), ally(LANES[1], 600)],
        [dict(kind='state_beacon', src=2, tgt=2, at=0, stop=1.05, seed=5),
         dict(kind='escort', src=0, tgt=1, at=.3, seed=51),
         dict(kind='burst', src=0, tgt=2, at=1.05, seed=52),
         dict(kind='mend', src=0, tgt=1, at=1.1, seed=53),
         dict(kind='mend', src=0, tgt=3, at=1.1, seed=54)],
        [dict(unit=0, at=.3, text='折翼同频', color=ICE), dict(unit=2, at=1.12, text='眩晕', color=0xFFD040),
         dict(unit=1, at=1.3, text='+1260', color=GREEN), dict(unit=3, at=1.3, text='+1260', color=GREEN)],
        moves=[dict(unit=1, at=.3, len=.45, x=LANES[1], y=470)]))

    scenes.append(scene(
        'detonate_blade', '引爆信标 · 破阵翼', 1.6,
        '破阵翼下引爆追加一记魔伤：碎裂时多一圈紫色冲击和四道紫色斜光。',
        [kaisa(240, 600, label='冠军-卡莎（破阵翼）'), foe('A_1001_5', 240, 300)],
        [dict(kind='state_beacon', src=1, tgt=1, at=0, stop=.3, seed=8),
         dict(kind='burstb', src=0, tgt=1, at=.3, seed=61)],
        [dict(unit=1, at=.42, text='-1984', color=VIOLET)]))

    scenes.append(scene(
        'calibrate', '翼装校准（开战）', 1.8,
        '开战时双翼展开亮明翼装：守御翼晶板冰蓝，破阵翼晶板转紫，羽片从翼尖飘落。',
        [kaisa(150, 520, label='守御翼'), kaisa(330, 520, label='破阵翼')],
        [dict(kind='wings', src=0, tgt=0, at=.2, seed=71), dict(kind='wingsb', src=1, tgt=1, at=.2, seed=72)],
        [dict(unit=0, at=.3, text='守御翼', color=0x6EC6FF), dict(unit=1, at=.3, text='破阵翼', color=VIOLET)]))
    return scenes


SCENES = build_scenes()

PREVIEW_CODE = '''
      private static function previewLifeW(kind:String) : Number
      {
         return kind.indexOf("state_")==0 ? -1 : heroFxLifeW106(kind);
      }
      private static function previewSpritesW(kind:String, t:Number, sx:Number, sy:Number, tx:Number, ty:Number, seed:int, out:Array) : void
      {
         if(kind.indexOf("state_")!=0) {heroFxSpritesW106(kind,t,sx,sy,tx,ty,seed,out);return;}
         var name:String=kind.substr(6);
         var ids:Array=name=="beacon" ? ["hex","shard"] : ["wing","wing","panel","panel"];
         for(var i:int=0;i<ids.length;i++)
         {
            var p:Array=hfxWPose106(name,i,t,seed);
            out.push({k:ids[i],x:tx+p[0],y:ty+p[1],sx:p[2],sy:p[3],r:p[4],a:Math.min(1,p[5]*Math.min(1,t/.2)),c:p[6],add:p[7],fy:1});
         }
      }
'''


def core_source():
    fx = FX.read_text('utf-8')
    body = fx[fx.index('      // BEGIN HFX W PURE 106'):fx.index('      // END HFX W PURE 106')]
    core = CORE.read_text('utf-8')
    helpers = core[core.index('      // BEGIN HERO FX HELPERS 106'):core.index('      // END HERO FX HELPERS 106')]
    return helpers + body + PREVIEW_CODE


def harness_source():
    s = (ROOT / 'scripts/demonblade_fx_harness.as').read_text('utf-8')
    swaps = [
        ('DemonFxHarness', 'ChampKaisaHarness'),
        ('textures[id]=demonFxPaint105(id);', 'textures[id]=heroFxPaintW106(id);'),
        ('["glow","ember","spark","slash","ring","sigil","flame","shard","smoke","blade"]', json.dumps(TEXTURES).replace(' ', '')),
        ('new BitmapData(1500,300,false,0x101418)', 'new BitmapData(2000,300,false,0x2a3530)'),
        ('id=="smoke" ? BlendMode.NORMAL : BlendMode.ADD', json.dumps(SOLID).replace(' ', '') + '.indexOf(id)>=0 ? BlendMode.NORMAL : BlendMode.ADD'),
        ('var life:Number=demonFxLife105(fx.kind);', 'var life:Number=previewLifeW(fx.kind);'),
        ('demonFxSprites105(fx.kind,age,src[0],src[1],dst[0],dst[1],int(fx.seed || 1),sprites);',
         'previewSpritesW(fx.kind,age,src[0],src[1],dst[0],dst[1],int(fx.seed || 1),sprites);'),
    ]
    for old, new in swaps:
        if old not in s:
            raise SystemExit('Harness anchor moved: ' + old)
        s = s.replace(old, new)
    return s.replace('/*CORE*/\n', core_source())


def render(out, art):
    build = out / '_build'
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    (build / 'ChampKaisaHarness.as').write_text(harness_source(), encoding='utf-8')
    sdk = TOOLS / 'air-sdk'
    demon.run([TOOLS / 'java/bin/java.exe', '-Xmx512m', '-Duser.language=en', f'-Dflexlib={sdk / "frameworks"}', '-jar',
               sdk / 'lib/mxmlc-cli.jar', '+configname=air', '-output', build / 'harness.swf', '-default-size', '480', '720',
               f'-source-path={build}', '--', build / 'ChampKaisaHarness.as'])
    (build / 'app.xml').write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<application xmlns="http://ns.adobe.com/air/application/51.4">'
        '<id>champion.kaisa.preview</id><filename>ChampKaisaPreview</filename><versionNumber>1.0.0</versionNumber>'
        '<initialWindow><content>harness.swf</content><visible>false</visible></initialWindow></application>\n',
        encoding='utf-8')
    demon.run([sdk / 'bin/adl.exe', build / 'app.xml', build, '--', out, art, json.dumps(SCENES, ensure_ascii=False)], timeout=900)


def index(out):
    cards = ''.join(
        f'<article><h2>{s["title"]}</h2><video src="{s["id"]}.webm" autoplay loop muted playsinline></video>'
        f'<p>{s["note"]}</p></article>' for s in SCENES)
    (out / 'index.html').write_text(f'''<!doctype html><html lang="zh"><meta charset="utf-8">
<title>冠军-卡莎 · 技能特效</title><style>
body{{margin:0;background:#0d1118;color:#dfe8f3;font:15px "Microsoft YaHei",sans-serif}}
main{{max-width:1600px;margin:24px auto;padding:0 20px}}h1{{font-size:26px;color:#8fdcff;margin:0 0 6px}}
.lead{{color:#a9b8c9;margin:0 0 20px;line-height:1.7}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}}
article{{background:#151b25;border:1px solid #2c3a4e;border-radius:10px;padding:12px}}
h2{{font-size:17px;margin:0 0 8px;color:#cfe9ff}}video{{width:100%;border-radius:6px;display:block;background:#000}}
article p{{color:#a9b8c9;line-height:1.65;font-size:13.5px;margin:10px 0 2px}}
.tex{{margin-top:26px}}.tex img{{width:100%;border-radius:8px;border:1px solid #2c3a4e}}
</style><main><h1>冠军-卡莎 · 技能特效</h1>
<p class="lead">画面由游戏客户端里的同一份特效代码逐帧绘制（AIR 运行，未经修饰），卡片、走位和伤害数字只是示意。
配色取自立绘：银甲黑羽的双翼、冰蓝晶板、冰晶长矛和脚下的冰蓝旋流；破阵翼时晶板转紫。贴图全部在代码里实时绘制。</p>
<div class="grid">{cards}</div>
<div class="tex"><h2>代码绘制的 15 张贴图</h2><img src="textures.png"></div></main></html>
''', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=ROOT / 'build/champion-kaisa-fx-preview')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    art = out / 'art'
    demon.ART = OTHER_ART
    demon.export_art(art)
    shutil.copy(ROOT / 'config/reconstruction/champion-kaisa-media/portraits/A_1806_6.png', art / 'kaisa.png')
    render(out, art)
    demon.SCENES = SCENES
    demon.encode(out)
    index(out)
    print('Preview:', out / 'index.html')


if __name__ == '__main__':
    sys.exit(main())
