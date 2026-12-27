"""Bind the December manual actions to the resolved party and equipment skill rows."""
from native_skill_snapshot import _native_skill_snapshot


# Action operands start at index 4. The equipment component selects the matching operand.
# Other operands express a secondary hit fraction, final-shot bonus, or recovery rate.
OUTPUTS = {
    'dec_zed_n': (.8, .5),
    'dec_zed_c': (1.,),
    'dec_morde_n': (1.,),
    'dec_morde_c': (5.,),
    'dec_idol_n': (1.,),
    'dec_idol_c': (.35,),
    'dec_hunter_n': (.75, 1.),
    'dec_hunter_c': (1.1,),
    'dec_fiddle_n': (1.75, .5),
    'dec_dj_n': (1.2,),
    'dec_dj_c': (5.2,),
}
# Equipment with a removed component moves to a component of the same slot.
# Use its original power budget when promoting a narrow bonus to the main effect.
AFFINITIES = {
    'dec_zed_n': {'E_1019_6': (0, '飞镖伤害', 'strength'), 'E_3008_6': (1, '飞镖副目标伤害', 'strength')},
    'dec_morde_n': {'E_4016_6': (0, '虹吸伤害', 'strength')},
    'dec_morde_c': {'E_3009_6': (0, '印记施加时的伤害', 'power_budget')},
    'dec_idol_n': {'E_5008_6': (0, '主打歌伤害', 'power_budget')},
    'dec_idol_c': {'E_4014_6': (0, '幻象继承比例', 'power_budget')},
    'dec_hunter_n': {'E_1001_5': (1, '第三箭伤害', 'strength')},
    'dec_hunter_c': {'E_5006_6': (0, '分身继承比例', 'power_budget')},
    'dec_fiddle_n': {'E_1030_6': (0, '虹吸伤害', 'strength'), 'E_4010_6': (1, '虹吸回复比例', 'strength')},
    'dec_dj_n': {'E_4007_6': (0, '精准旋律治疗量', 'strength')},
    'dec_dj_c': {'E_3005_6': (0, '终曲伤害', 'strength')},
}
# Unique phrase in the basic skill description containing operand 4.
PHRASES = {
    'dec_zed_c': '自身100%攻击力', 'dec_morde_c': '自身500%攻击力',
    'dec_idol_n': '100%攻击力', 'dec_idol_c': '当前35%属性',
    'dec_hunter_n': '75%攻击力', 'dec_hunter_c': '自身110%的属性',
    'dec_fiddle_n': '175%攻击力', 'dec_dj_n': '120%自身攻击力',
    'dec_dj_c': '520%攻击力',
}
EXTRA_COPY = {
    'caster_hp_heal': (1, '额外为全场生命比例最低的友方英雄回复施法者{value}最大生命。'),
    'caster_ap_shield': (1, '自身额外获得相当于{value}攻击力的护盾，持续1回合。'),
    'sunder_percent': (3, '额外降低本路前排敌人{value}双防，持续1回合。'),
}


def pct(value):
    return f'{100*value:.2f}'.rstrip('0').rstrip('.') + '%'


def update_affinity(effect, kind, row, operand, label, rate):
    info = f'《{row["name"]}》的{label}提高{pct(rate)}。'
    component = dict(index=0, path=[4+operand], signature=['manual_ability'],
                     expected_action=['manual_ability',kind], extra_paths=[],
                     operator='manual_ability', review_source_104=False, six_star_native_component=False,
                     six_star_component_removed=False, strength=rate, benefit_curve=1,
                     benefit_share=effect['power_budget']/rate, part=label, info=info)
    if kind.startswith('dec_morde'):
        # The unbonded kit still uses the original component.
        effect['reworks'] = {row['name']: component}
    else:
        effect.update(component, name=row['name']+'·'+label, skill_name=row['name'], reworks={})
    return label+'提高'+pct(rate)+'。'


def bind_row(cfg, row, kind, effects):
    values = list(OUTPUTS[kind])
    notes = []
    for effect in effects:
        spec = AFFINITIES.get(kind, {}).get(effect['equipment'])
        if spec:
            operand, label, rate_key = spec
            rate = effect[rate_key]
            values[operand] *= 1 + rate
            notes.append(update_affinity(effect, kind, row, operand, label, rate))
    action = row['skill'][0]
    action[4:] = values
    # Coefficients already contain the gear gain, including on shadow hits.
    if kind in ('dec_zed_n', 'dec_morde_n'):
        row['skillUp'][0][2] = values[0]/9
        old = '80%至160%' if kind=='dec_zed_n' else '100%至200%'
        row['info'] = row['info'].replace(old, pct(values[0])+'至'+pct(2*values[0]))
    else:
        phrase = PHRASES[kind]
        for field in ('info', 'rankInfoTemplate'):
            row[field] = row[field].replace(phrase, phrase.replace(pct(OUTPUTS[kind][0]), pct(values[0])))
    for field in ('info', 'rankInfoTemplate'):
        if kind=='dec_zed_n' and values[1]!=.5:
            row[field] = row[field].replace('半额伤害','飞镖伤害的'+pct(values[1]))
        if kind=='dec_fiddle_n':
            row[field] = row[field].replace('总量的50%', '总量的'+pct(values[1]))
    for index, extra in enumerate(row['skill'][1:], 1):
        position, description = EXTRA_COPY[extra[0]]
        value = extra[position]
        high = _native_skill_snapshot(cfg,row['id'],10)['skills'][index][position]
        span = pct(value) if abs(high-value)<1e-8 else pct(value)+'至'+pct(high)
        name = next(e['name'] for e in effects if e['kind']=='exclusive')
        prefix = '【装备·'+name+'】'
        row['info'] += '\n'+prefix+description.format(value=span)
        row['rankInfoTemplate'] += '\n'+prefix+description.format(value='{rank:%d:%d}'%(index,position))
        for e in effects:
            if e['kind']=='exclusive':
                e['info'] = description.format(value=span)
    if notes:
        line = '\n【装备】'+' '.join(notes)
        for field in ('info','rankInfoTemplate'):
            row[field] += line
    if effects:
        row['equipment_notes_104'] = [s for s in row['info'].splitlines() if s.startswith('【装备')]


def apply_december_bonds(cfg):
    simple = cfg['system_simple']
    skills = cfg['skill']
    for family in (1132,1137,1207,1223,1218,1228):
        prefix = f'A_{family}'
        aid = prefix+'_6'
        equipment = {e['equipment']:e for e in simple['equipment_bonds_104'][aid]}
        base = cfg['avatar'][aid]['pl']
        sources = {base[10], base[11]}
        for binding in simple['bond_skill_variants_104'][aid].values():
            sources.update(binding.values())
        for source in sorted(sources):
            action = skills[source]['skill'][0]
            if action[0]!='manual_ability' or action[1] not in OUTPUTS:
                continue
            kind = action[1]
            bind_row(cfg,skills[source],kind,[])
            for key, sid in simple['equipment_skill_variants_104'][aid].get(source,{}).items():
                selected = [equipment[e] for e in key.split('|')]
                bind_row(cfg,skills[sid],kind,selected)

    # Previews without a resolved hero use the party entry itself. Keep that
    # fallback in sync with the one remaining full skill swap.
    for bond in simple['bonds_104']:
        if bond.get('focus') != 'A_1137':
            continue
        bindings = simple['bond_skill_variants_104']['A_1137_6'][bond['id']]
        for slot, field in (('normal', 'skill'), ('captain', 'leader_skill')):
            row = skills[bindings[field]]
            bond['mechanism'][slot] = dict(
                replace=True, name=row['name'], info=row['info'], pl=row['pl'],
                actions=row['skill'], upgrades=row.get('skillUp'),
                policies=row.get('actionTargetPolicies', []), caps=row.get('actionTargetMaxTargets', []))

    # The six-star polar passive overwrites its per-stack coefficient after gear scaling.
    aid = 'A_1202_6'
    passive = cfg['avatar'][aid]['pl'][13]
    gear = next(e for e in simple['equipment_bonds_104'][aid] if e['slot']=='passive')
    for key, sid in simple['equipment_skill_variants_104'][aid].get(passive,{}).items():
        if gear['equipment'] in key.split('|'):
            row = skills[sid]
            row['skill'][0][1] *= 1+gear['strength']
            for field in ('info','rankInfoTemplate'):
                row[field] = row[field].replace('75%×n',pct(.75*(1+gear['strength']))+'×n')
