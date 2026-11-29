"""Render the reworked six-star fighters' and tanks' effects (group T) with the game's own effect code.

Same harness as scripts/camille_bigfish_fx_preview.py: the group's painters and timelines are pasted into the
AIR harness and run frame by frame. One page per rework batch (a: fighters, b: tanks, c: specialist tanks).
Hits land 0.25 s after each hit effect starts, as in the game; several targets of one skill are 0.3 s apart.

    python scripts/fighter_tank_fx_preview.py [--out DIR] [--only a|b|c]
"""
import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import camille_bigfish_fx_preview as base  # noqa: E402
import demonblade_fx_preview as demon  # noqa: E402

ROOT = base.ROOT
WHITE, GREEN, GOLD, STUN = 0xFFFFFF, 0x66FF66, 0xFFD568, 0xFFD040
unit, hit, scene = base.unit, base.hit, base.scene
FOES = ['A_1001_5', 'A_1002_5', 'A_1005_5']
TEXTURES = ['glow', 'dot', 'spark', 'streak', 'ring', 'crescent', 'flame', 'bolt', 'flake', 'swirl', 'rock', 'crystal',
            'tentacle', 'barrel', 'blob', 'bandage', 'buckler', 'wing', 'spike', 'jaw']
SOLID = ['rock', 'crystal', 'tentacle', 'barrel', 'blob', 'bandage', 'buckler', 'wing', 'spike', 'jaw']


def lane(hero, name, allies=0, hp=1.0):
    """0 the hero, 1-3 enemies (1 is the front one), then allies."""
    units = [unit(hero, 1, 240, 610, name, hp=hp), unit(FOES[0], 2, 240, 330), unit(FOES[1], 2, 150, 270),
             unit(FOES[2], 2, 330, 260)]
    units += [unit('A_1004_5', 1, 110 + 260 * i, 640, hp=.6) for i in range(allies)]
    return units


class Cast:
    """Collects effects, numbers and labels for one scene."""

    def __init__(self):
        self.fx, self.texts, self.seed = [], [], 1

    def pulse(self, kind, at, src=0, tgt=None, text=None, color=GOLD, **more):
        self.seed += 1
        self.fx.append(dict(kind=kind, src=src, tgt=src if tgt is None else tgt, at=at, seed=self.seed, **more))
        if text:
            self.texts.append(dict(unit=src if tgt is None else tgt, at=at, text=text, color=color, size=16))

    def hits(self, kind, at, targets=(1, 2, 3), step=.3, damage=1800, src=0, color=WHITE, **more):
        for i, tgt in enumerate(targets):
            self.seed += 1
            f, p = hit(kind, src, tgt, at + step * i, self.seed, f'-{damage + 97 * i}', color, **more)
            self.fx.append(f)
            self.texts.append(p)

    def say(self, text, at, who=0, color=GOLD):
        self.texts.append(dict(unit=who, at=at, text=text, color=color))

    def scene(self, id, title, dur, note, units, **more):
        return scene(id, title, dur, note, units, self.fx, self.texts, **more)


def batch_a():
    out = []
    c = Cast()
    c.hits('trynd_basic', .3, (1, 1), step=.5, damage=1300)
    c.say('旋风斩', 1.2)
    c.pulse('trynd_spin', 1.25, tgt=1)
    c.hits('trynd_cut', 1.3, damage=2100)
    out.append(c.scene('trynd_a', '泰达米尔 · 普攻 / 旋风斩', 2.8,
                       '普攻：钢刃划出银色弧光、内侧一道红色刃光。旋风斩：在前排敌人身前卷起贴地的钢红旋风，'
                       '被卷到的每名敌人挨一记钢红交叉斩。', lane('A_1028_6', '泰达米尔')))
    c = Cast()
    c.say('无尽怒火', .2)
    c.pulse('trynd_rage', .2)
    c.pulse('trynd_undying', 1.2, text='死斗', color=0xFF5050)
    c.pulse('trynd_finale', 1.9)
    c.hits('trynd_end', 1.9, damage=3600)
    out.append(c.scene('trynd_c', '泰达米尔 · 无尽怒火', 3.2,
                       '施放时脚下燃起红色怒焰、剑光上挑；挨下致死一击时红色十字一闪、红环收紧（死斗）；'
                       '结束时两道红色弧刃贴地旋开，前方每名敌人被一记红色重斩劈下。', lane('A_1028_6', '泰达米尔', hp=.25)))

    c = Cast()
    c.hits('jayce_bolt', .3, (1, 1), step=.45, damage=1100)
    c.say('变形打击', 1.2)
    c.hits('jayce_shock', 1.25, damage=2300)
    c.pulse('jayce_hammer', 2.2, text='锤形态')
    out.append(c.scene('jayce_a', '杰斯 · 炮形态', 3.0,
                       '炮形态普攻：一发拖着蓝光的海克斯光弹。变形打击（炮）：更大的光弹裹着金环飞出，命中炸开蓝色电弧；'
                       '随后金环收拢到他身上，锤子金光上扬，切入锤形态并获得海克斯护盾。', lane('A_1041_6', '杰斯')))
    c = Cast()
    c.hits('jayce_basic', .3, (1,), damage=1500)
    c.say('变形打击', .8)
    c.hits('jayce_smash', .85, damage=2600)
    c.pulse('jayce_gate', 1.9, text='加速门')
    c.pulse('jayce_boost', 1.95, tgt=4)
    c.pulse('jayce_boost', 2.0, tgt=5)
    c.pulse('jayce_overload', 2.6, text='苍穹超载')
    out.append(c.scene('jayce_b', '杰斯 · 锤形态 / 加速门 / 苍穹超载', 3.6,
                       '锤形态普攻：金色锤弧砸下。变形打击（锤）：巨大的金色锤弧，地面金蓝两圈震波和电弧；'
                       '切回炮形态时架起一座高高的海克斯拱门，光束从中向上奔流，友军身上升起蓝色箭光。苍穹超载：周身电弧乱窜。',
                       lane('A_1041_6', '杰斯', allies=2)))

    c = Cast()
    c.hits('renekton_basic', .3, (1,), damage=1300)
    c.say('暴君狂击', .8)
    c.pulse('renekton_aura', .8, tgt=1)
    c.hits('renekton_slice', .85, damage=2000)
    c.say('怒气强化', 1.9, color=0xFF5050)
    c.pulse('renekton_shatter', 1.9, tgt=1, text='碎盾', color=0xCFEFFF)
    c.hits('renekton_fury', 1.95, damage=3300, color=0xFF8080)
    out.append(c.scene('renekton_a', '雷克顿 · 暴君狂击', 3.2,
                       '普攻：沙金色月牙刃。暴君狂击：一道更宽的沙金横扫、沙尘四起；怒气强化时敌人的护盾先碎成冰晶飞散，'
                       '再挨两道交叉的血红刃光，头顶浮起两枚诅咒红环。', lane('A_1101_6', '雷克顿')))
    c = Cast()
    c.say('终极统治', .2)
    c.pulse('renekton_dominus', .2)
    c.pulse('renekton_aura', 1.6)
    c.hits('renekton_burn', 1.6, damage=900)
    out.append(c.scene('renekton_c', '雷克顿 · 终极统治', 2.8,
                       '两层沙暴绕着他旋起、沙焰往上翻，红光一闪身形变大；之后每次行动脚下荡开沙环，周围敌人身上窜起沙焰灼烧。',
                       lane('A_1101_6', '雷克顿')))

    c = Cast()
    c.hits('aatrox_basic', .3, (1,), damage=1400)
    c.say('暗裔利刃', .8)
    c.hits('aatrox_sweep', .8, (1, 2), step=.3, damage=1300)
    c.hits('aatrox_sweep', 1.4, (1, 3), step=.3, damage=1300)
    c.hits('aatrox_slam', 2.0, (1,), damage=3100)
    c.texts.append(dict(unit=1, at=2.4, text='眩晕', color=STUN, size=16))
    c.say('赐死剑气', 2.7, color=0xFF6060)
    c.hits('aatrox_blade', 2.75, (2,), damage=2600, color=0xFF8080)
    out.append(c.scene('aatrox_a', '亚托克斯 · 暗裔利刃 / 赐死剑气', 3.8,
                       '暗裔利刃三段：两次血红横扫，第三段先在目标脚下收拢一圈红色甜区，巨刃直劈而下、碎石飞溅。'
                       '赐死剑气：一道血红 X 斩过目标，红色血丝沿弧线流回他身上（等额治疗）。', lane('A_1113_6', '亚托克斯')))
    c = Cast()
    c.say('大灭', .2)
    c.pulse('aatrox_wings', .2)
    c.pulse('aatrox_feed', 1.7, text='延长', color=0xFF6060)
    out.append(c.scene('aatrox_c', '亚托克斯 · 大灭', 2.7,
                       '一对暗裔骨翼在身后展开，脚下红光与血焰升腾；本路有敌方英雄阵亡时，红色血丝从四周汇入他体内（延长并回血）。',
                       lane('A_1113_6', '亚托克斯')))

    c = Cast()
    c.hits('illaoi_basic', .3, (1,), damage=1300)
    c.say('灵魂试炼', .8)
    c.pulse('illaoi_soul', .8, tgt=1)
    c.hits('illaoi_slam', 1.5, damage=1900)
    out.append(c.scene('illaoi_a', '俄洛伊 · 灵魂试炼', 3.0,
                       '普攻：金色神像砸下。灵魂试炼：前排敌人的灵魂被一缕绿光扯出、拉向她；随后深海触手从地里升起、横扫拍下，绿色水花四溅。',
                       lane('A_1143_6', '俄洛伊')))
    c = Cast()
    c.say('过界信仰', .2)
    c.hits('illaoi_leap', .25, damage=3000)
    c.hits('illaoi_slam', 1.3, (1, 2), step=.3, damage=2200)
    c.hits('illaoi_slam', 1.9, (3,), damage=1100)
    out.append(c.scene('illaoi_c', '俄洛伊 · 过界信仰', 2.8,
                       '重砸落地：金色神像震波、绿色灵光两圈扩散、碎石飞起；接着本路所有触手依次从敌人身旁升起拍下。',
                       lane('A_1143_6', '俄洛伊')))
    return out


def batch_b():
    out = []
    c = Cast()
    c.hits('sejuani_basic', .3, (1,), damage=1100)
    c.say('极寒突袭', .8)
    c.hits('sejuani_charge', .85, damage=1700)
    c.pulse('sejuani_shield', 1.8)
    c.pulse('sejuani_freeze', 2.0, tgt=1, text='霜冻·眩晕', color=0x9FE8FF)
    out.append(c.scene('sejuani_a', '瑟庄妮 · 极寒突袭 / 霜冻', 3.2,
                       '普攻：链枷砸出霜花、冰晶迸开。极寒突袭：被撞到的敌人脚下冰晶破土而出；她身上罩起一层冰壳、四片冰晶环绕。'
                       '霜冻叠满时四根冰晶在目标身上长出、定住片刻后崩碎（眩晕）。', lane('A_1049_6', '瑟庄妮')))
    c = Cast()
    c.say('极冰寒狱', .2)
    c.hits('sejuani_glacial', .25, (1, 3), damage=2600)
    c.hits('sejuani_shatter', .85, (2,), damage=3900, color=0xCFEFFF)
    c.pulse('sejuani_armor', 1.9, text='冰甲', color=0x9FE8FF)
    out.append(c.scene('sejuani_c', '瑟庄妮 · 极冰寒狱 / 冰甲', 3.0,
                       '一枚冰晶套索旋转着飞向敌人，命中冻结；已被眩晕的目标碎冰更猛烈，白光一闪、大块冰晶四射。冰甲：脚下蓝环，雪花缓缓上升。',
                       lane('A_1049_6', '瑟庄妮')))

    c = Cast()
    c.hits('amumu_basic', .3, (1,), damage=1000)
    c.say('阿木木的愤怒', .8)
    c.pulse('amumu_tantrum', .8, tgt=1)
    c.hits('amumu_dust', .85, damage=1500)
    out.append(c.scene('amumu_a', '阿木木 · 阿木木的愤怒', 2.6,
                       '普攻：一条绷带抽过去。阿木木的愤怒：落点绷带向四周乱甩、尘环滚开；每个被打中的敌人身上落下一滴眼泪（绝望）。',
                       lane('A_1074_6', '阿木木')))
    c = Cast()
    c.say('木乃伊之咒', .2)
    c.pulse('amumu_cry', .2)
    c.hits('amumu_curse', .3, step=.3, damage=3200, color=0x9AFFC0)
    out.append(c.scene('amumu_c', '阿木木 · 木乃伊之咒', 2.4,
                       '他脚下泛起绿色咒环、泪珠洒落；本路每个敌人被三条绷带缠绕收紧，脚下亮起绿色诅咒印（眩晕、诅咒）。',
                       lane('A_1074_6', '阿木木')))

    c = Cast()
    c.hits('malphite_basic', .3, (1,), damage=1000)
    c.say('地震碎片', .8)
    c.hits('malphite_shard', .85, (1,), damage=2100)
    c.pulse('malphite_granite', 1.6, text='花岗岩护盾', color=0xD6C6A8)
    out.append(c.scene('malphite_a', '墨菲特 · 地震碎片 / 花岗岩护盾', 2.8,
                       '普攻：石拳砸出碎石。地震碎片：一块带着熔岩光的巨石低空抛出，砸中炸成碎石。花岗岩护盾：六块岩片从四周合拢到他身上。',
                       lane('A_1077_6', '墨菲特')))
    c = Cast()
    c.say('势不可挡', .2)
    c.pulse('malphite_quake', .25, tgt=1)
    c.hits('malphite_slam', .3, damage=3400)
    out.append(c.scene('malphite_c', '墨菲特 · 势不可挡', 2.4,
                       '冲到前排落地：地面隆起、两圈尘浪和熔岩裂光、岩块四飞；每个被撞到的敌人脚下顶起一根石柱（眩晕、破甲）。',
                       lane('A_1077_6', '墨菲特')))

    c = Cast()
    c.hits('alistar_basic', .3, (1,), damage=1000)
    c.say('大地粉碎', .8)
    c.hits('alistar_smash', .85, damage=1800)
    c.pulse('alistar_taunt', 1.9, text='嘲讽')
    out.append(c.scene('alistar_a', '阿里斯塔 · 大地粉碎', 2.8,
                       '普攻：牛角上挑。大地粉碎：顶飞前排、地面金褐两圈震环、碎石飞起；随后金环一荡、鼻孔喷出两团白气（嘲讽）。',
                       lane('A_1085_6', '阿里斯塔')))
    c = Cast()
    c.say('坚定意志', .2)
    c.pulse('alistar_will', .2)
    c.hits('alistar_basic', 1.3, (1,), damage=1100)
    c.hits('alistar_trample', 1.35, (2, 3), step=0, damage=700)
    c.say('凯旋怒吼', 2.1, color=GREEN)
    c.pulse('alistar_roar', 2.1)
    c.pulse('alistar_heal', 2.15, tgt=4)
    c.pulse('alistar_heal', 2.15, tgt=5)
    out.append(c.scene('alistar_c', '阿里斯塔 · 坚定意志 / 凯旋怒吼', 3.2,
                       '金色火焰爬满全身、一圈金光升起；期间普攻变成践踏，旁边的敌人脚下扬起尘土。凯旋怒吼：三圈声浪滚开，友军身上升起绿色光点。',
                       lane('A_1085_6', '阿里斯塔', allies=2)))

    c = Cast()
    c.hits('gragas_basic', .3, (1,), damage=1000)
    c.say('肉弹冲击', .8)
    c.hits('gragas_slam', .85, damage=1700)
    c.pulse('gragas_drink', 1.8, text='欢乐时光')
    c.hits('gragas_brew', 2.9, (1,), damage=2400)
    out.append(c.scene('gragas_a', '古拉加斯 · 肉弹冲击 / 欢乐时光', 3.6,
                       '普攻：肚皮一顶，泡沫溅开。肉弹冲击：琥珀色冲击环和泡沫飞溅。欢乐时光：他举起酒桶仰头痛饮，泡沫往上冒、肚皮发出暖光；'
                       '下一次普攻变成醉拳，琥珀酒花大片炸开。', lane('A_1106_6', '古拉加斯')))
    c = Cast()
    c.say('爆破酒桶', .2)
    c.hits('gragas_cask', .25, (2, 3), damage=3300)
    c.hits('gragas_splash', .85, (1,), damage=3300)
    out.append(c.scene('gragas_c', '古拉加斯 · 爆破酒桶', 2.2,
                       '酒桶翻滚着高高抛向后排，砸中炸开：琥珀色火光、泡沫和木桶碎片四散；落点附近的敌人也被溅到。',
                       lane('A_1106_6', '古拉加斯')))
    return out


def batch_c():
    out = []
    c = Cast()
    c.hits('zac_basic', .3, (1,), damage=900)
    c.say('延伸打击', .8)
    c.pulse('zac_stretch', .8, tgt=2)
    c.hits('zac_splat', 1.1, (1, 2), damage=1900)
    out.append(c.scene('zac_a', '扎克 · 延伸打击', 2.6,
                       '普攻：甩出一团黏液啪地糊上。延伸打击：手臂像橡皮一样拉长、抓住最远的敌人再缩回；两人撞在一起，绿色黏液炸开。',
                       lane('A_1112_6', '扎克')))
    c = Cast()
    c.say('动感弹球', .2)
    for i in range(3):
        c.pulse('zac_bounce', .25 + .9 * i, tgt=1)
        c.hits('zac_splat', .3 + .9 * i, (1, 2), damage=1200)
    out.append(c.scene('zac_c', '扎克 · 动感弹球', 3.2,
                       '连续三次弹落：每次地面荡开绿环、黏液水花四溅，被砸到的敌人身上糊满黏液。',
                       lane('A_1112_6', '扎克')))
    c = Cast()
    c.say('细胞分裂', .2, color=GREEN)
    c.pulse('zac_clump', .2)
    c.pulse('zac_reform', 1.8, text='凝块重组', color=GREEN)
    c.pulse('zac_absorb', 3.0, text='吸收黏液', color=GREEN)
    out.append(c.scene('zac_p', '扎克 · 细胞分裂', 3.8,
                       '受到致死伤害时身体碎成四团黏液落在地上；下次行动时黏液滑回中心，绿光一闪、绿环把周围敌人推开。'
                       '平时回合开始吸收黏液也会有三小团滑回他身上。', lane('A_1112_6', '扎克', hp=.3)))

    c = Cast()
    c.hits('nunu_basic', .3, (1,), damage=1000)
    c.say('吞噬', .8)
    c.pulse('nunu_crunch', 1.0, tgt=1, text='吞碎护盾', color=0xCFEFFF)
    c.hits('nunu_bite', 1.05, (1,), damage=2500)
    c.pulse('nunu_feed', 2.0, text='饱腹 1/4', color=0xCFEFFF)
    out.append(c.scene('nunu_a', '努努 · 吞噬 / 雪人饱餐', 2.8,
                       '普攻：雪人一拳、雪花迸开。吞噬：敌人的护盾先碎成冰晶，雪人上下两排牙一口咬合、雪花四溅。饱腹：几片雪花在他身上升起。',
                       lane('A_1073_6', '努努')))
    c = Cast()
    c.say('绝对零度', .2)
    c.pulse('nunu_zero', .2)
    c.pulse('nunu_burst', 1.8)
    c.hits('nunu_blast', 1.85, damage=3600)
    out.append(c.scene('nunu_c', '努努 · 绝对零度', 3.2,
                       '两层暴风雪绕着他旋转、雪花盘旋、冰环慢慢扩大；下次行动时引爆：白光一闪、两圈冰环炸开、冰晶向四周射出，范围内敌人被冻伤。',
                       lane('A_1073_6', '努努')))

    c = Cast()
    c.hits('rammus_basic', .3, (1,), damage=900)
    c.say('尖刺防御', .8)
    c.pulse('rammus_curl', .8)
    c.hits('rammus_bump', .85, (1,), damage=1900)
    c.pulse('rammus_taunt', 1.3, tgt=1, text='嘲讽', color=0xFF8A3A)
    c.pulse('rammus_taunt', 1.35, tgt=2)
    c.hits('rammus_thorn', 2.1, (1,), damage=1400, color=0xFFC080)
    out.append(c.scene('rammus_a', '拉莫斯 · 尖刺防御 / 锥刺甲壳', 2.9,
                       '尖刺防御：龟壳四周弹出八根骨刺，撞上前排时骨刺碎片飞溅；被嘲讽的敌人头顶亮起橙色感叹号。锥刺甲壳：被普攻时一根骨刺反刺回去。',
                       lane('A_1090_6', '拉莫斯')))
    c = Cast()
    c.say('地动山崩', .2)
    c.pulse('rammus_quake', .2)
    c.hits('rammus_quake_hit', .25, damage=2100)
    c.say('余震', 1.8, color=0xD6C6A8)
    c.pulse('rammus_after', 1.8)
    c.hits('rammus_after_hit', 1.85, damage=1200)
    out.append(c.scene('rammus_c', '拉莫斯 · 地动山崩', 3.0,
                       '三圈尘浪接连滚开、碎石飞起；领域期间敌人每次普攻都会激起一圈余震，再震一次周围敌人。',
                       lane('A_1090_6', '拉莫斯')))

    c = Cast()
    c.hits('poppy_basic', .3, (1,), damage=1100)
    c.say('英勇冲锋', .8)
    c.hits('poppy_charge', .85, (1,), damage=1900)
    c.hits('poppy_wall', 1.2, (1,), damage=1900)
    c.texts.append(dict(unit=1, at=1.6, text='眩晕', color=STUN, size=16))
    c.hits('poppy_buckler', 2.1, (1,), damage=1500)
    c.pulse('poppy_guard', 2.6)
    out.append(c.scene('poppy_a', '波比 · 英勇冲锋 / 坚定风采', 3.4,
                       '普攻：金色锤弧敲下。英勇冲锋：一道金光直冲前排；把敌人撞到墙上时蓝光一闪、头顶金白星星打转。'
                       '坚定风采：圆盾旋转着飞出、撞上后弹回她手里，头顶浮起盾牌、身边一圈金环（护盾）。', lane('A_1108_6', '波比')))
    c = Cast()
    c.say('守护者裁决', .2)
    c.hits('poppy_verdict', .25, (1, 2), damage=3300)
    c.hits('poppy_land', .9, (3,), damage=1600)
    c.say('坚定风采', 1.8)
    c.hits('poppy_stand', 1.85, (3,), damage=2400)
    out.append(c.scene('poppy_c', '波比 · 守护者裁决 / 拦截', 2.8,
                       '巨锤从地面向上抡起，金蓝两圈震波、一道金光冲天（击飞）；落点附近的敌人脚下荡开金环。'
                       '有人冲进本路时她一锤砸下拦住，头顶星星打转（眩晕）。', lane('A_1108_6', '波比')))
    return out


HEROES = {
    'a': dict(letter='T', fx='fighter_tank_fx_106.aspart', title='六星战士重做 · 技能特效（A 批）', scenes=batch_a,
              textures=TEXTURES, solid=SOLID, art={},
              lead='泰达米尔、杰斯、雷克顿、亚托克斯、俄洛伊。'),
    'b': dict(letter='T', fx='fighter_tank_fx_106.aspart', title='六星坦克重做 · 技能特效（B 批）', scenes=batch_b,
              textures=TEXTURES, solid=SOLID, art={},
              lead='瑟庄妮、阿木木、墨菲特、阿里斯塔、古拉加斯。'),
    'c': dict(letter='T', fx='fighter_tank_fx_106.aspart', title='六星坦克重做 · 技能特效（C 批）', scenes=batch_c,
              textures=TEXTURES, solid=SOLID, art={},
              lead='扎克、努努、拉莫斯、波比。'),
}
ART = ['A_1028_6', 'A_1041_6', 'A_1101_6', 'A_1113_6', 'A_1143_6', 'A_1049_6', 'A_1074_6', 'A_1077_6', 'A_1085_6',
       'A_1106_6', 'A_1112_6', 'A_1073_6', 'A_1090_6', 'A_1108_6'] + FOES + ['A_1004_5']


def export_art(dest):
    """Chibi card art for every hero in the scenes, from whichever hero SWF holds it."""
    dest.mkdir(parents=True, exist_ok=True)
    for sheet in ('hero_A', 'hero_B', 'hero_C'):
        missing = [name for name in ART if not (dest / f'{name}.png').exists()]
        if not missing:
            return
        temp = dest / '_export'
        shutil.rmtree(temp, ignore_errors=True)
        demon.run([demon.TOOLS / 'java/bin/java.exe', '-jar', demon.TOOLS / 'ffdec/ffdec.jar', '-cli', '-selectclass',
                   ','.join(missing), '-format', 'sprite:png', '-export', 'sprite', temp,
                   ROOT / f'client/resources/app/assets/swfs/{sheet}.swf'])
        for name in missing:
            found = next(temp.glob(f'*_{name}/1.png'), None)
            if found:
                shutil.copy(found, dest / f'{name}.png')
        shutil.rmtree(temp, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=ROOT / 'build/fighter-tank-fx-preview')
    parser.add_argument('--only', choices=sorted(HEROES))
    args = parser.parse_args()
    shared_art = (args.out / '_art').resolve()
    export_art(shared_art)
    for name, hero in HEROES.items():
        if args.only and name != args.only:
            continue
        out = (args.out / name).resolve()
        out.mkdir(parents=True, exist_ok=True)
        art = out / 'art'
        shutil.copytree(shared_art, art, dirs_exist_ok=True)
        scenes = hero['scenes']()
        base.render(out, art, hero, scenes)
        demon.SCENES = scenes
        demon.encode(out)
        base.index(out, hero, scenes)
        print('Preview:', out / 'index.html')


if __name__ == '__main__':
    sys.exit(main())
