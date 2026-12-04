"""Render the live Batman effect painters in the project's AIR preview harness."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile

from camille_bigfish_fx_preview import harness_source, scene, unit
from demonblade_fx_preview import run


HERO_FX = dict(letter='J', fx='laughing_batman_fx_106.aspart',
               textures=['grenade', 'armor', 'car', 'wing', 'ring', 'flare', 'shard'],
               solid=['grenade', 'armor', 'car', 'wing'])
GOLD, GREEN, RED, VIOLET = 0xFFD892, 0xA9FF6F, 0xFF6988, 0xD9ACFF


def fx(kind, source, target, at):
    return dict(kind=kind, src=source, tgt=target, at=at, seed=source*17+target*43+7, frozen=True)


def popup(target, at, text, color):
    return dict(unit=target, at=at, text=text, color=color)


def move(target, at, length, x, y):
    return dict(unit=target, at=at, len=length, x=x, y=y)


def scenes():
    hero = unit('batman', 1, 240, 570, '狂笑蝙蝠侠')
    targets = [unit(name, 2, x, y) for name, x, y in (
        ('garen', 100, 204), ('ashe', 240, 178), ('teemo', 380, 204))]
    yield scene('grenade', '氪石脉冲手雷', 2.6, '', [hero, *targets],
                [fx('grenade', 0, i, .38) for i in range(1, 4)],
                [popup(i, .76, '受疗−80%', GREEN) for i in range(1, 4)])
    yield scene('armor', '绝密克敌战甲', 3.0, '', [hero, *targets],
                [fx('guard', 0, 0, .25), fx('retaliate', 0, 1, 1.15), fx('retaliate', 0, 3, 1.15)],
                [popup(0, .30, '护盾 +20% 最大生命', VIOLET),
                 popup(1, 1.45, '返还伤害', VIOLET), popup(3, 1.45, '返还伤害', VIOLET)])
    car_targets = [unit('garen', 2, 240, 319), unit('ashe', 2, 240, 156)]
    bats = [unit('bat', 1, -200, -200, '自爆蝙蝠') for _ in range(3)]
    yield scene('car', '蝙蝠车冲击', 3.0, '', [hero, *car_targets, *bats],
                [fx('car', 0, 2, .30), fx('impact', 0, 1, .77), fx('impact', 0, 2, .77),
                 *(fx('spawn', 0, i, .83) for i in (3, 4, 5))],
                [popup(4, 1.02, '三路各召唤 1 只', VIOLET)],
                moves=[move(i, .81, .01, x, 461) for i, x in zip((3, 4, 5), (100, 240, 380))])
    yield scene('explosion', '自爆蝙蝠 · 中东蝙蝠当量大', 2.8, '',
                [hero, unit('bat', 1, 240, 464, '自爆蝙蝠'),
                 unit('garen', 2, 240, 308), unit('ashe', 2, 240, 201)],
                [fx('signal', 1, 0, .30), fx('signal', 1, 1, .30), fx('dive', 1, 2, .52), fx('explode', 1, 2, .88)],
                [popup(0, .33, '+4000 暴击 / 精准', GOLD), popup(2, .90, '444% 魔法伤害', RED)],
                moves=[move(1, .52, .34, 240, 323), move(1, .88, .01, -200, -200)])


def render(out, sdk, ffmpeg, art, icons):
    out.mkdir(parents=True, exist_ok=True)
    rendered = list(scenes())
    with tempfile.TemporaryDirectory(prefix='lal-batman-fx-') as temp:
        build = Path(temp)
        cards = build / 'art'
        cards.mkdir()
        for name, source in {
            'batman': art / 'A_1225_6_icon.png', 'bat': art / 'A_2023_6_icon.png',
            'garen': icons / 'A_1001_5.png', 'ashe': icons / 'A_1002_5.png', 'teemo': icons / 'A_1005_5.png',
        }.items():
            shutil.copyfile(source, cards / f'{name}.png')

        source = harness_source(HERO_FX)
        source = source.replace('shape.graphics.drawRect(130,0,220,H);',
                                'for(var lane:int=0;lane<3;lane++) shape.graphics.drawRect(48+lane*140,0,104,H);')
        source = source.replace('shape.graphics.drawRect(134,y+2,212,58);',
                                'for(lane=0;lane<3;lane++) shape.graphics.drawRect(51+lane*140,y+2,98,58);')
        source = source.replace('shape.graphics.moveTo(130,0);shape.graphics.lineTo(130,H);shape.graphics.moveTo(350,0);shape.graphics.lineTo(350,H);',
                                'for(lane=0;lane<3;lane++) {'
                                'shape.graphics.moveTo(48+lane*140,0);shape.graphics.lineTo(48+lane*140,H);'
                                'shape.graphics.moveTo(152+lane*140,0);shape.graphics.lineTo(152+lane*140,H);}')
        (build / 'HeroFxHarness.as').write_text(source, encoding='utf-8')
        run([shutil.which('java'), '-Xmx512m', '-Duser.language=en', f'-Dflexlib={sdk / "frameworks"}', '-jar',
             sdk / 'lib/mxmlc-cli.jar', '+configname=air', '-output', build / 'harness.swf', '-default-size', '480', '720',
             f'-source-path={build}', '--', build / 'HeroFxHarness.as'])
        descriptor = build / 'app.xml'
        descriptor.write_text('<?xml version="1.0" encoding="utf-8"?>\n'
                              '<application xmlns="http://ns.adobe.com/air/application/51.4">'
                              '<id>lal.batman.fx.preview</id><filename>HeroFxPreview</filename><versionNumber>1.0.0</versionNumber>'
                              '<initialWindow><content>harness.swf</content><visible>false</visible></initialWindow></application>',
                              encoding='utf-8')
        run([sdk / 'bin/adl.exe', descriptor, build, '--', build, cards, json.dumps(rendered, ensure_ascii=False)], timeout=180)

        inputs = [part for row in rendered for part in ('-framerate', '30', '-i', build / row['id'] / '%04d.png')]
        run([ffmpeg, '-v', 'error', '-y', *inputs, '-filter_complex', 'concat=n=4:v=1:a=0',
             '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out / '狂笑蝙蝠侠-专属技能特效.mp4'])
        stills = [part for row, frame in zip(rendered, (24, 21, 18, 30))
                  for part in ('-i', build / row['id'] / f'{frame:04}.png')]
        run([ffmpeg, '-v', 'error', '-y', *stills, '-filter_complex', 'hstack=inputs=4',
             '-frames:v', '1', '-update', '1', out / '狂笑蝙蝠侠-特效预览.png'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('out', 'sdk', 'ffmpeg', 'art', 'icons'):
        parser.add_argument('--' + option, type=Path, required=True)
    args = parser.parse_args()
    render(*(getattr(args, option).resolve() for option in ('out', 'sdk', 'ffmpeg', 'art', 'icons')))
