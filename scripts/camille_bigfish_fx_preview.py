"""Render Champion Camille's (group M) and Big Fish's (group F) effects with the game's own effect code.

Each group's painters and timelines (plus the shared pure helpers of hero_fx_core_106.aspart) are
pasted into the Demonblade AIR harness, compiled with mxmlc and run with adl. Claimed hits land
0.25 s after the claim, so damage numbers here appear 0.25 s after each hit effect starts.

    python scripts/camille_bigfish_fx_preview.py [--out DIR] [--only camille|fish]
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
CORE = ROOT / 'client/src/hero_fx_core_106.aspart'
OTHER_ART = ['A_1001_5', 'A_1002_5', 'A_1005_5', 'A_1004_5']
HIT = .25
WHITE, GREEN, GOLD, SAPPHIRE, AQUA, PINK = 0xFFFFFF, 0x66FF66, 0xFFD568, 0x8FA2FF, 0x6FD8FF, 0xFF8FB4
OFF = (-300, 600)


def unit(art, team, x, y, label=None, hp=1.0):
    return dict(art=art, team=team, x=x, y=y, hp=hp, label=label)


def hit(kind, src, tgt, at, seed, text=None, color=WHITE, **more):
    """A claimed hit: effect at `at`, damage number HIT later."""
    fx = dict(kind=kind, src=src, tgt=tgt, at=at, seed=seed, **more)
    pop = dict(unit=tgt, at=at + HIT, text=text, color=color) if text else None
    return fx, pop


def scene(id, title, dur, note, units, fx, texts=(), moves=(), hp=()):
    return dict(id=id, title=title, dur=dur, note=note, units=units, fx=fx, texts=[t for t in texts if t],
                moves=list(moves), hp=list(hp))


def camille_scenes():
    scenes = []
    kicks = [hit('kick', 0, 1, .3 + i * .55, 10 + i, f'-{1210 + 37 * i}') for i in range(3)]
    scenes.append(scene(
        'basic', '普攻 · 腿刃', 2.2,
        '腿刃划出一道银色弧光，内侧带蓝宝石色刃光；命中时金色火花一闪，几粒余烬落下。',
        [unit('camille', 1, 240, 520, '冠军-卡密尔'), unit('A_1001_5', 2, 240, 400)],
        [f for f, _ in kicks], [p for _, p in kicks]))

    # 0 Camille, 1 trophy (appears where she stood), 2-4 enemies of the target lane.
    units = [unit('camille', 1, 100, 600, '冠军-卡密尔'), unit('trophy', 1, *OFF, '奖杯'),
             unit('A_1005_5', 2, 380, 300), unit('A_1001_5', 2, 340, 230), unit('A_1002_5', 2, 420, 190)]
    fx = [dict(kind='trophy', src=1, tgt=1, at=.15, seed=21),
          dict(kind='hook', src=0, tgt=2, at=.55, seed=22, frozen=True)]
    texts = [dict(unit=0, at=.15, text='强势开团', color=GOLD), dict(unit=2, at=1.2, text='眩晕', color=0xFFD040)]
    for i, tgt in enumerate((2, 3, 4)):
        f, p = hit('engage', 0, tgt, 1.3 + .06 * i, 30 + i, f'-{2410 + 130 * i}')
        fx.append(f)
        texts.append(p)
        f, p = hit('precise', 0, tgt, 1.75 + .06 * i, 40 + i, f'-{1630 + 90 * i}', SAPPHIRE)
        fx.append(f)
        texts.append(dict(p, at=p['at'] + .3))
    scenes.append(scene(
        'engage', '强势开团', 3.0,
        '奖杯从天而降砸在她原来的位置：底座两圈冰蓝飘带盘旋、金色余烬喷起。钩索拖着钢缆飞向目标、咬住后把她拽过去，'
        '身后留下一道金色拖光；每个被击中的敌人先挨一记银金交叉的腿刃斩，再被头顶的蓝宝石锁定、一刀白色精准切开（真实伤害），宝石碎屑四散。',
        units, fx, texts,
        moves=[dict(unit=1, at=.14, len=.01, x=100, y=600), dict(unit=0, at=.82, len=.3, x=380, y=420)],
        hp=[dict(unit=2, at=1.55, value=.55), dict(unit=3, at=1.6, value=.6), dict(unit=4, at=1.65, value=.62)]))

    scenes.append(scene(
        'smite', '冠军打野', 2.0,
        '冰蓝和金色两条飘带绕着目标盘旋上升，随后迸出一团叶片，表示它变成了野怪；头顶凝出蓝宝石印记，惩戒化作一道短促的金色落雷劈下，金色余烬四溅。',
        [unit('camille', 1, 240, 600, '冠军-卡密尔'), unit('A_1005_5', 2, 240, 300)],
        [dict(kind='wild', src=0, tgt=1, at=.3, seed=51), dict(kind='smite', src=0, tgt=1, at=.3, seed=52)],
        [dict(unit=1, at=.42, text='-5874', color=WHITE), dict(unit=1, at=.85, text='野怪化', color=0x9BD27A, size=16)],
        hp=[dict(unit=1, at=.42, value=.45)]))

    scenes.append(scene(
        'fmvp', 'FMVP', 2.0,
        '生命跌破一半时触发：金色盾徽在身前展开，一座小奖杯在头顶升起，金、蓝、银三色彩纸飘落。',
        [unit('camille', 1, 240, 520, '冠军-卡密尔', hp=.62)],
        [dict(kind='fmvp', src=0, tgt=0, at=.3, seed=61)],
        [dict(unit=0, at=.2, text='-1840', color=WHITE), dict(unit=0, at=.35, text='FMVP', color=GOLD)],
        hp=[dict(unit=0, at=.2, value=.46)]))

    scenes.append(scene(
        'rain', '金色的雨（奖杯）', 1.8,
        '奖杯杯口溢出金色水珠；全场每个冠军-卡密尔头上落下一阵短促的金雨，脚下泛起金光，几点白色光点升起（回复与净化）。',
        [unit('trophy', 1, 240, 620, '奖杯'), unit('camille', 1, 130, 470, '冠军-卡密尔', hp=.5),
         unit('camille', 1, 360, 470, '冠军-卡密尔', hp=.7)],
        [dict(kind='rain', src=0, tgt=0, at=.3, seed=71), dict(kind='bathe', src=0, tgt=1, at=.3, seed=72),
         dict(kind='bathe', src=0, tgt=2, at=.3, seed=73)],
        [dict(unit=0, at=.3, text='金色的雨', color=GOLD), dict(unit=1, at=.75, text='+2780', color=GREEN),
         dict(unit=2, at=.75, text='+2780', color=GREEN)],
        hp=[dict(unit=1, at=.75, value=.7), dict(unit=2, at=.75, value=.9)]))
    return scenes


def fish_scenes():
    scenes = []
    shots = [hit('bubble', 0, 2, .3 + i * .6, 10 + i, f'-{960 + 31 * i}') for i in range(3)]
    spouts = [hit('spout', 1, 3, .55 + i * .6, 20 + i, f'-{1180 + 44 * i}') for i in range(2)]
    scenes.append(scene(
        'basic', '普攻 · 水泡 / 鲸鲸水柱', 2.2,
        '大肥鱼抛出一颗晃动的水泡，命中时啪地破成水珠；鲸鲸喷出一道弧形水柱，落点溅起水花。',
        [unit('fish', 1, 140, 600, '大肥鱼！'), unit('whale', 1, 360, 600, '鲸鲸'),
         unit('A_1001_5', 2, 140, 300), unit('A_1002_5', 2, 360, 280)],
        [f for f, _ in shots + spouts], [p for _, p in shots + spouts]))

    # 0 fish, 1-2 allies near her, 3 weakest enemy, 4-5 other enemies.
    units = [unit('fish', 1, 240, 600, '大肥鱼！'), unit('A_1004_5', 1, 140, 640, hp=.5), unit('A_1004_5', 1, 340, 620, hp=.6),
             unit('A_1001_5', 2, 240, 320, hp=.35), unit('A_1002_5', 2, 110, 250), unit('A_1005_5', 2, 380, 240)]
    fx = [dict(kind='feast', src=0, tgt=0, at=.2, seed=31), dict(kind='heart', src=0, tgt=1, at=.2, seed=32),
          dict(kind='heart', src=0, tgt=2, at=.25, seed=33)]
    texts = [dict(unit=0, at=.2, text='大肥鱼出击！', color=AQUA),
             dict(unit=1, at=.6, text='+1650', color=GREEN), dict(unit=2, at=.6, text='+1650', color=GREEN)]
    f, p = hit('slam', 0, 3, 1.0, 34, '-1240', WHITE)
    fx.append(f)
    texts.append(p)
    f, p = hit('spray', 0, 3, 1.45, 35, '-620', WHITE)
    fx.append(f)
    texts.append(p)
    fx.append(dict(kind='surge', src=0, tgt=3, at=1.75, seed=36))
    texts.append(dict(unit=3, at=1.85, text='眩晕', color=0xFFD040, size=16))
    for i, tgt in enumerate((3, 4, 5)):
        f, p = hit('drizzle', 0, tgt, 2.15 + .05 * i, 40 + i, f'-{310 + 12 * i}', WHITE)
        fx.append(f)
        texts.append(p)
    scenes.append(scene(
        'attack', '大肥鱼出击！', 3.0,
        '鲸鱼纹米饭碗在她头顶弹出、冒着热气，爱心从碗里蹦出、落到本路友军身上（回复、净化、加攻）。生命比例最低的敌人身后，'
        '一条鲸鱼尾巴从水纹里扬起、拍下，水花炸开；第二段再溅一次，一道浪把它推回去；最后每个敌人头上落下一滴水，溅开（真伤、破甲）。',
        units, fx, texts, moves=[dict(unit=3, at=1.75, len=.3, x=240, y=230)],
        hp=[dict(unit=3, at=1.25, value=.22), dict(unit=3, at=1.7, value=.15), dict(unit=4, at=2.4, value=.92),
            dict(unit=5, at=2.45, value=.92)]))

    # 0 fish, 1 whale (appears), 2 ally (lowest), 3 ally.
    units = [unit('fish', 1, 240, 620, '大肥鱼！'), unit('whale', 1, *OFF, '鲸鲸'),
             unit('A_1004_5', 1, 110, 600, hp=.4), unit('A_1004_5', 1, 370, 610, hp=.8)]
    fx = [dict(kind='jingjing', src=0, tgt=1, at=.3, seed=51),
          dict(kind='bless', src=0, tgt=0, at=1.2, seed=52), dict(kind='bless', src=0, tgt=2, at=1.2, seed=53)]
    fx += [dict(kind='aqua', src=0, tgt=t, at=1.65 + .05 * i, seed=54 + i) for i, t in enumerate((0, 1, 2, 3))]
    scenes.append(scene(
        'captain', '哦鲸鲸！', 2.9,
        '鲸鲸落地处冲起一道水柱、炸开水花，顶上蹦出一颗爱心；一圈气泡绕着大肥鱼和生命最低的友军打转（神佑）；'
        '随后每个友军被一颗大泡泡裹住（护盾、双防、精准）。',
        units, fx, [dict(unit=0, at=.3, text='哦鲸鲸！', color=AQUA), dict(unit=0, at=1.2, text='神佑', color=0xFFF1D6, size=16),
                    dict(unit=2, at=1.2, text='神佑', color=0xFFF1D6, size=16)],
        moves=[dict(unit=1, at=.5, len=.01, x=240, y=470)]))

    scenes.append(scene(
        'guard', '净化护航', 1.7,
        '自身没有净化时触发：每个友军脚下荡开水纹，被一颗浅蓝泡泡护住，几颗小气泡往上冒。',
        [unit('fish', 1, 240, 600, '大肥鱼！'), unit('A_1004_5', 1, 110, 600), unit('A_1004_5', 1, 370, 610)],
        [dict(kind='guard', src=0, tgt=t, at=.3 + .05 * i, seed=61 + i) for i, t in enumerate((0, 1, 2))],
        [dict(unit=0, at=.3, text='净化护航', color=AQUA)]))

    # 0 whale, 1 front enemy, 2-3 enemies near it.
    units = [unit('whale', 1, 240, 620, '鲸鲸'), unit('A_1001_5', 2, 240, 320), unit('A_1002_5', 2, 180, 270),
             unit('A_1005_5', 2, 300, 260)]
    fx = [dict(kind='charge', src=0, tgt=1, at=.2, seed=71, frozen=True)]
    f, p = hit('crash', 0, 1, .55, 72, '-3280')
    fx.append(f)
    texts = [dict(unit=0, at=.2, text='鲸鱼冲锋！', color=AQUA), p]
    for i, tgt in enumerate((2, 3)):
        f, p = hit('spray', 0, tgt, .55, 73 + i, f'-{1640 + 20 * i}')
        fx.append(f)
        texts.append(p)
    scenes.append(scene(
        'charge', '鲸鱼冲锋！', 2.0,
        '鲸鲸冲向本路最前排的敌人，身后拖出一道泛着泡沫的水痕；撞上的瞬间炸开大水花，两道浪把主目标推远；周围敌人各溅一小朵水花、被推开。',
        units, fx, texts,
        moves=[dict(unit=0, at=.2, len=.35, x=240, y=400), dict(unit=1, at=.85, len=.35, x=240, y=150),
               dict(unit=2, at=.85, len=.3, x=180, y=200), dict(unit=3, at=.85, len=.3, x=300, y=190)],
        hp=[dict(unit=1, at=.8, value=.4), dict(unit=2, at=.8, value=.7), dict(unit=3, at=.8, value=.72)]))
    return scenes


HEROES = {
    'camille': dict(letter='M', fx='champion_camille_fx_106.aspart', title='冠军-卡密尔 · 技能特效', scenes=camille_scenes,
                    textures=['glow', 'dot', 'spark', 'streak', 'ring', 'crescent', 'ribbon', 'bolt', 'crest', 'cup', 'gem',
                              'hook', 'cable', 'confetti', 'leaf'],
                    solid=['cup', 'gem', 'hook', 'cable', 'confetti', 'leaf'],
                    art={'camille': 'champion-camille-media/portraits/A_1805_6.png',
                         'trophy': 'champion-camille-media/portraits/A_2905000_6.png'},
                    lead='配色取自立绘：银色冠军奖杯、杯身蓝宝石、钩索、腿刃的银光、脚下的冰蓝飘带和金色火花。'),
    'fish': dict(letter='F', fx='big_fish_fx_106.aspart', title='大肥鱼！· 技能特效', scenes=fish_scenes,
                 textures=['glow', 'dot', 'spark', 'streak', 'ring', 'drop', 'splash', 'wave', 'steam', 'bubble', 'heart',
                           'tail', 'bowl'],
                 solid=['bubble', 'heart', 'tail', 'bowl'],
                 art={'fish': 'dafeiyu/fish-portrait.png', 'whale': 'dafeiyu/whale-portrait.png'},
                 lead='配色取自立绘：冒热气的鲸鱼纹米饭碗、粉色爱心、鲸鱼尾巴，鲸鲸的蓝色身体和水花。'),
}

PREVIEW_CODE = '''
      private static function previewLife(kind:String) : Number
      {
         return heroFxLife%(L)s106(kind);
      }
      private static function previewSprites(kind:String, t:Number, sx:Number, sy:Number, tx:Number, ty:Number, seed:int, out:Array) : void
      {
         heroFxSprites%(L)s106(kind,t,sx,sy,tx,ty,seed,out);
      }
'''


def harness_source(hero):
    letter = hero['letter']
    fx = (ROOT / 'client/src' / hero['fx']).read_text('utf-8')
    body = fx[fx.index(f'      // BEGIN HFX {letter} PURE 106'):fx.index(f'      // END HFX {letter} PURE 106')]
    core = CORE.read_text('utf-8')
    helpers = core[core.index('      // BEGIN HERO FX HELPERS 106'):core.index('      // END HERO FX HELPERS 106')]
    s = (ROOT / 'scripts/demonblade_fx_harness.as').read_text('utf-8')
    swaps = [
        ('DemonFxHarness', 'HeroFxHarness'),
        ('textures[id]=demonFxPaint105(id);', f'textures[id]=heroFxPaint{letter}106(id);'),
        ('["glow","ember","spark","slash","ring","sigil","flame","shard","smoke","blade"]', json.dumps(hero['textures']).replace(' ', '')),
        ('new BitmapData(1500,300,false,0x101418)', 'new BitmapData(2000,300,false,0x2a3530)'),
        ('id=="smoke" ? BlendMode.NORMAL : BlendMode.ADD', json.dumps(hero['solid']).replace(' ', '') + '.indexOf(id)>=0 ? BlendMode.NORMAL : BlendMode.ADD'),
        ('var life:Number=demonFxLife105(fx.kind);', 'var life:Number=previewLife(fx.kind);'),
        ('demonFxSprites105(fx.kind,age,src[0],src[1],dst[0],dst[1],int(fx.seed || 1),sprites);',
         'previewSprites(fx.kind,age,src[0],src[1],dst[0],dst[1],int(fx.seed || 1),sprites);'),
    ]
    for old, new in swaps:
        if old not in s:
            raise SystemExit('Harness anchor moved: ' + old)
        s = s.replace(old, new)
    return s.replace('/*CORE*/\n', helpers + body + PREVIEW_CODE % dict(L=letter))


def render(out, art, hero, scenes):
    build = out / '_build'
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    (build / 'HeroFxHarness.as').write_text(harness_source(hero), encoding='utf-8')
    sdk = TOOLS / 'air-sdk'
    demon.run([TOOLS / 'java/bin/java.exe', '-Xmx512m', '-Duser.language=en', f'-Dflexlib={sdk / "frameworks"}', '-jar',
               sdk / 'lib/mxmlc-cli.jar', '+configname=air', '-output', build / 'harness.swf', '-default-size', '480', '720',
               f'-source-path={build}', '--', build / 'HeroFxHarness.as'])
    (build / 'app.xml').write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<application xmlns="http://ns.adobe.com/air/application/51.4">'
        '<id>hero.fx.preview</id><filename>HeroFxPreview</filename><versionNumber>1.0.0</versionNumber>'
        '<initialWindow><content>harness.swf</content><visible>false</visible></initialWindow></application>\n',
        encoding='utf-8')
    demon.run([sdk / 'bin/adl.exe', build / 'app.xml', build, '--', out, art, json.dumps(scenes, ensure_ascii=False)], timeout=900)


def index(out, hero, scenes):
    cards = ''.join(
        f'<article><h2>{s["title"]}</h2><video src="{s["id"]}.webm" autoplay loop muted playsinline></video>'
        f'<p>{s["note"]}</p></article>' for s in scenes)
    (out / 'index.html').write_text(f'''<!doctype html><html lang="zh"><meta charset="utf-8">
<title>{hero["title"]}</title><style>
body{{margin:0;background:#0d1118;color:#dfe8f3;font:15px "Microsoft YaHei",sans-serif}}
main{{max-width:1600px;margin:24px auto;padding:0 20px}}h1{{font-size:26px;color:#8fdcff;margin:0 0 6px}}
.lead{{color:#a9b8c9;margin:0 0 20px;line-height:1.7}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}}
article{{background:#151b25;border:1px solid #2c3a4e;border-radius:10px;padding:12px}}
h2{{font-size:17px;margin:0 0 8px;color:#cfe9ff}}video{{width:100%;border-radius:6px;display:block;background:#000}}
article p{{color:#a9b8c9;line-height:1.65;font-size:13.5px;margin:10px 0 2px}}
.tex{{margin-top:26px}}.tex img{{width:100%;border-radius:8px;border:1px solid #2c3a4e}}
</style><main><h1>{hero["title"]}</h1>
<p class="lead">画面由游戏客户端里的同一份特效代码逐帧绘制（AIR 运行，未经修饰），卡片、走位和伤害数字只是示意。{hero["lead"]}贴图全部在代码里实时绘制。</p>
<div class="grid">{cards}</div>
<div class="tex"><h2>代码绘制的 {len(hero["textures"])} 张贴图</h2><img src="textures.png"></div></main></html>
''', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=ROOT / 'build/camille-bigfish-fx-preview')
    parser.add_argument('--only', choices=sorted(HEROES))
    args = parser.parse_args()
    for name, hero in HEROES.items():
        if args.only and name != args.only:
            continue
        out = (args.out / name).resolve()
        out.mkdir(parents=True, exist_ok=True)
        art = out / 'art'
        demon.ART = OTHER_ART
        demon.export_art(art)
        for key, path in hero['art'].items():
            shutil.copy(ROOT / 'config/reconstruction' / path, art / f'{key}.png')
        scenes = hero['scenes']()
        render(out, art, hero, scenes)
        demon.SCENES = scenes
        demon.encode(out)
        index(out, hero, scenes)
        print('Preview:', out / 'index.html')


if __name__ == '__main__':
    sys.exit(main())
