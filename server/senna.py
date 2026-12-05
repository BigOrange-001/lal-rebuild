"""Native skills referenced by the Senna hero pack."""
NORMAL = "S_9863500_6"
CAPTAIN = "S_9863501_6"
PASSIVE = "S_9863503_6"
SKILLS = (NORMAL, CAPTAIN, PASSIVE)


def register(cfg):
    rows = [
        (NORMAL, "透魂圣光", "beam", 1, 2, [.9, 1.35],
         "向本路射出一道圣光。\n"
         "治疗自身及前方友军，治疗量为赛娜攻击力的{rank:0:4}。\n"
         "本路敌人各受到{rank:0:5}攻击力的物理伤害。\n\n"
         "与最近的友军结成魂契，持续至下次施放。"),
        (CAPTAIN, "破晓天光", "dawn", 0, 3, [],
         "普攻累计8次且冷却就绪时自动施放，\n"
         "随后清空普攻计数。\n\n"
         "清除自身所有通用负面状态，获得1次净化。\n"
         "全体友军获得护盾，持续2回合。\n"
         "护盾量为赛娜攻击力的125%。\n"
         "每层赦魂使护盾倍率提高5个百分点。\n\n"
         "对全体敌人造成200%攻击力的物理伤害。\n"
         "每击杀一名敌人，获得1层赦魂。"),
        (PASSIVE, "赦魂", "soul", 0, 0, [],
         "普攻或集火命中时，获得1层赦魂。\n"
         "本路友军普攻时，优先尝试魂契追击。\n"
         "魂契未触发且友军普攻命中时，发动协攻。")
    ]
    for sid, name, kind, warmup, cooldown, values, desc in rows:
        if sid in cfg["skill"]:
            raise ValueError("Duplicate Senna skill " + sid)
        cfg["skill"][sid] = dict(id=sid, name=name, res="S_9004_6",
            info=desc.replace("{rank:0:4}", "90%").replace("{rank:0:5}", "135%"),
            rankInfoTemplate=desc, pl=[warmup, cooldown, 3001, 0, 0, 1],
            skill=[["manual_ability", "senna_" + kind, 1, "", *values]],
            skillUp=[[0, 4, .1], [0, 5, .15]] if sid == NORMAL else None,
            calibration_104=True, actionTargetPolicies=["ally_self"], actionTargetMaxTargets=[1])
    soul = ["赦魂", "每层攻击力+5%、暴击+200、射程+25。\n各层加算，持续整场战斗，层数无上限。"]
    assist = ["协攻", "普攻同一目标，每回合最多2次。"]
    bond = ["魂契", "契约友军普攻赛娜射程内的目标时，赛娜追加普攻。双方各恢复此次追击实际伤害80%的生命。魂契追击不限次数。"]
    cfg["skill"][PASSIVE]["tipNotes105"] = [soul, assist, bond]
    cfg["skill"][NORMAL]["tipNotes105"] = [bond]
    cfg["skill"][CAPTAIN]["tipNotes105"] = [soul]
    cfg["skill"][PASSIVE]["tipTerms105"] = {"赦魂": 0x86EBDA, "魂契": 0xFFD582, "协攻": 0x8BCBFF}
