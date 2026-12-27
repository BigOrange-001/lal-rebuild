"""Final six-star tuning, applied to the resolved bond and equipment skill rows."""
import copy
import json
import re
from pathlib import Path

from bond_attributes_107 import rates, equipment_stats
from equipment_rebinding_105 import validate_bindings


PLAN = Path(__file__).resolve().parents[1] / 'config/reconstruction/hero-adjustments-107.json'
SLOTS = {'skill': 10, 'leader_skill': 11, 'passive': 13}

# Action index, coefficient index, level-one value, optional level-ten value.
COEFFICIENTS = {
    (1022,10): [(0,1,.767,1.533),(1,1,.767,1.533),(2,1,.288,.576)],
    (1022,11): [(0,4,2.8),(0,5,1.4)],
    (1023,10): [(0,4,1.1,2.2),(0,5,1.1,2.2)],
    (1023,11): [(0,1,.988),(1,1,1.792)], (1023,13): [(0,4,1.35)],
    (1028,10): [(0,4,1.15,2.3),(0,5,.35,.7)],
    (1033,10): [(1,3,.327,.654),(2,1,.586,1.172),(3,1,.837,1.675),(4,1,.36,.72)],
    (1033,11): [(0,4,9),(0,5,2.75)],
    (1033,13): [(1,1,.3271),(2,1,.3271),(3,1,.3349),(4,1,.2512),(4,3,.5275)],
    (1053,10): [(0,4,.18,.36),(0,5,.12,.24)],
    (1053,11): [(0,1,.48),(1,1,3.8),(2,1,2.6),(4,1,1.2)],
    (1086,10): [(0,4,.2,.4),(0,5,1,2)],
    (1098,10): [(0,4,.773,1.546)],
    (1119,10): [(1,1,.6,1.2),(2,1,.775,1.55),(3,3,.082,.165)],
    (1119,11): [(1,3,.493),(2,1,1.2),(3,1,1.2),(4,1,1.8),(5,1,.296)],
    (1128,10): [(1,2,2892,5783),(2,1,1.2,2.4),(3,4,.4,.8)],
    (1135,10): [(1,1,.738,1.477),(2,1,1.055,2.11),(3,1,.659,1.318),(4,1,.989,1.978)],
    (1135,11): [(0,1,.989),(1,2,9888),(3,1,2.215),(4,1,2.215),(5,3,.742)],
    (1207,10): [(0,4,1,2)], (1218,10): [(0,4,1.25,2.5)],
    (1223,10): [(0,4,.55,1.1)], (1227,10): [(0,12,.75),(2,5,.907,1.813)],
    (1227,11): [(0,4,3.57),(0,5,1.53),(0,6,1.7),(0,7,1.36),(0,8,.4)],
    (1227,13): [(0,5,2.6)], (1228,10): [(0,4,.9,1.8)],
    (1310,10): [(i,1,.5,1) for i in range(3)],
    (1811,10): [(1,1,.65,1.3),(2,1,.75,1.5),(3,1,.95,1.9),(5,1,.08,.16),(7,1,.35,.7)],
    (1811,11): [(1,1,1.6),(2,1,1.1),(3,1,1.8)], (1811,13): [(0,5,.65)],
}

# These sequences use the ranked native action values with a shared target lock.
SPECIAL = {(1033,10): 'evelynn', (1023,11): 'talon', (1053,11): 'graves', (1119,10): 'yasuo_n',
           (1119,11): 'yasuo_c', (1128,10): 'shaco', (1135,10): 'rengar_n',
           (1135,11): 'rengar_c', (1227,11): 'snake_c', (1227,13): 'snake_p',
           (1310,11): 'mushroom', (1811,10): 'yone_n', (1811,11): 'yone_c'}


def variants(simple, aid, field, sid):
    bonded = {sid}
    for binding in simple['bond_skill_variants_104'].get(aid, {}).values():
        replacement = binding.get('skillB' if field == 'passive' else field)
        if replacement:
            bonded.add(replacement)
    equipment = simple['equipment_skill_variants_104'].get(aid, {})
    return bonded | {value for base in bonded for value in equipment.get(base, {}).values()}


def percent_range(low, high):
    def percent(value):
        return f'{100*value:.2f}'.rstrip('0').rstrip('.')+'%'
    return percent(low)+'至'+percent(high)


def adjust_row(cfg, key, row, source, spec):
    actions, original = row['skill'], source['skill']
    # Full replacement bond skills own their mechanics. Numeric variants retain
    # each component's individual multiplier, including Yone's true-damage cuts.
    if actions[0][0] != original[0][0]:
        return
    number, slot = key
    row['name'] = source['name']
    description = spec['info']
    if spec.get('timing'):
        prep, cooldown, reach = spec['timing']
        if 0 < reach < 3000:
            row['fixedCastRange107'] = True
        row['pl'][:3] = [prep if row['pl'][0] == source['pl'][0] else row['pl'][0], cooldown, reach]
    if key == (1098,10):
        action = actions[0]
        action[:] = ['manual_ability','six_adjust_karthus_n',1,action[3],.773]
        row.pop('manualDamageMultiplier', None)
        row.pop('manualEffectMultiplier', None)
        row.pop('manualFixedScale104', None)
    if key != (1078,10):
        extra = len(original)
        growth = [x for x in row.get('skillUp') or [] if isinstance(x,list) and x[0]>=extra] if slot==10 else []
        magnitudes = [m for m in row.get('rankGrowth104',{}).get('magnitudes',[]) if m[0]>=extra] if slot==10 else []
        for index, position, low, *upper in COEFFICIENTS.get(key, []):
            old = original[index][position] if position < len(original[index]) else low
            factor = actions[index][position] / old if old else 1
            actions[index][position] = low * factor
            if upper:
                high = upper[0] * factor
                growth.append([index, position, (high-low*factor)/9])
                magnitudes.append([index,[position],low*factor,high])
            if abs(factor-1) > 1e-7:
                # The reader sees the coefficients on the equipped/bonded row.
                percent = key != (1128,10) or index != 1
                percent = percent and not (key == (1135,11) and index==1)
                def fmt(value):
                    return f'{value*100:.2f}'.rstrip('0').rstrip('.')+'%' if percent else str(round(value))
                phrase = '至'.join(fmt(n) for n in (low,*upper))
                description = re.sub(r'(?<![\d.])'+re.escape(phrase)+r'(?![\d.])',
                                     '至'.join(fmt(n*factor) for n in (low,*upper)),description,count=1)
        row.update(skillUp=growth, skillUpPaths=[], rankSettingGrowth104={},
                   rankGrowth104={'schema':'hero-linear-rank-104-v1','slot':slot,'magnitudes':magnitudes})
    if key in SPECIAL:
        row['adjustedCast107'] = SPECIAL[key]
        row['adjustedActionCount107'] = len(original)
    if key == (1128,10):
        actions[0] = ['move_to_target_lane','enemy_lane_frontmost',0,0,'FX_S9002_DASH']
    if key == (1078,10) and actions[:2] != original[:2]:
        for i, phrase in enumerate(('76.5%至153%', '57.4%至114.8%')):
            if actions[i][1] != original[i][1]:
                description = description.replace(phrase, percent_range(actions[i][1], actions[i][1]*2))
    if key == (1023,10) and actions[0][4] != actions[0][5]:
        first, second = (percent_range(value, value*2) for value in actions[0][4:6])
        description = spec['info'].replace('连续造成2次110%至220%', f'分别造成{first}和{second}')
    if key == (1310,10) and len({a[1] for a in actions[:3]})>1:
        amounts = '、'.join(percent_range(a[1], a[1]*2) for a in actions[:3])
        description = spec['info'].replace('每次造成50%至100%', f'三次依次造成{amounts}')
    if key == (1023,11):
        # Both impacts use the same base ratio. Only the bounce has an equipment affinity.
        row['talonPrimary107'] = 1.792
        if actions[1][1] != 1.792:
            value = f'{actions[1][1]*100:.2f}'.rstrip('0').rstrip('.')
            description = spec['info'].replace('每次造成179.2%', f'每次造成{value}%')
    if key == (1053,11):
        actions[3][1] = 0
        row['actionTargetPolicyArgs'][2]['radius'] = 350
    if key == (1310,10):
        row['steelWavePierce107'] = .5
        # Remove the former crit buff without shifting appended equipment effects.
        del actions[3]
        for field in ('actionTargetPolicies','actionTargetMaxTargets','actionTargetGroups','actionTargetLocks','actionTargetPolicyArgs'):
            if len(row.get(field,[]))>3: del row[field][3]
        if 'equipment_base_action_count_104' in row: row['equipment_base_action_count_104'] -= 1
        for growth in (row['skillUp'],row['rankGrowth104']['magnitudes']):
            for entry in growth:
                if entry[0]>3: entry[0]-=1
    if key == (1310,11):
        actions[0][1] = 1.4
        actions[0][3] = 4
        row['captainSummonMultiplier'] = 1
    if key == (1310,13):
        row['pl'][1] = 1
    if key == (1022,10):
        row['actionTargetPolicyArgs'][2]['maxRange'] = 300
    if key == (1022,11):
        row['tipNotes105'] = copy.deepcopy(cfg['skill'][cfg['avatar']['A_1810_6']['pl'][11]]['tipNotes105'])
    if key == (1227,13):
        row['modCondition'] = {'kind':'ready'}
    if key == (1811,11):
        actions[1][4] = 200
    # Keep the description of extra bond actions and equipment on their variants.
    extra_lines = [line for line in row.get('info','').splitlines()[1:] if line not in source['info'].splitlines()]
    row['info'] = row['rankInfoTemplate'] = '\n'.join([description, *extra_lines])


def apply_hero_adjustments(document):
    cfg = document['cfg']
    simple = cfg['system_simple']
    if simple.get('hero_adjustments_107') or not cfg.get('six_star_balance_105'): return
    for number, entries in json.loads(PLAN.read_text('utf8')).items():
        aid = f'A_{number}_6'
        for field, spec in entries.items():
            slot = SLOTS[field]
            sid = cfg['avatar'][aid]['pl'][slot]
            source = copy.deepcopy(cfg['skill'][sid])
            resolved = variants(simple,aid,field,sid)
            for variant in resolved:
                adjust_row(cfg,(int(number),slot),cfg['skill'][variant],source,spec)
            if (number, slot) == ('1310', 10) and simple.get('abyss_relic_schema'):
                from abyss_relics import bind_relic_skill_variants
                bind_relic_skill_variants(cfg, resolved, refresh=True)
    cfg['avatar']['A_1022_6'].setdefault('tipTerms105',{})['魅惑'] = cfg['avatar']['A_1810_6']['tipTerms105']['魅惑']
    cfg['avatar']['A_1811_6']['critDamageMultiplier104'] = 1
    apply_affinities(cfg)
    simple['hero_adjustments_107'] = True


def apply_affinities(cfg):
    simple = cfg['system_simple']
    # Personal strengths, with the same defense pair and secondary rates as the base roster.
    definitions = [
        ('mundo_corporate_107','商界巨鳄',{1808:'hp',1225:'hp defense'}),
        ('mundo_zaun_107','祖安狂人',{1808:'hp defense',1112:'hp',1099:'crit hit'}),
        ('volibear_thunder_107','雷霆神威',{1809:'defense',1226:'ap'}),
        ('volibear_freljord_107','凛冬古神',{1809:'hp defense',1049:'hp defense',1081:'ap'}),
        ('rakan_stage_107','璀璨登场',{1810:'hp defense',1207:'ap',1228:'hit crit flee tough'}),
    ]
    for bid, name, members in definitions:
        benefits = {f'A_{n}': {'stats': rates(len(members), *pick.split())} for n, pick in members.items()}
        simple['bonds_104'].append(dict(id=bid,name=name,relation='skin',families=list(benefits),
            benefits=benefits,minimum_quality=dict.fromkeys(benefits,6),runtime_only=True))
    bindings = {
        1808:[('E_1031_6','hp'),('E_3006_6','defense')],
        1809:[('E_1033_6','ap'),('E_4016_6','defense')],
        1810:[('E_4007_6','hp'),('E_5008_6','flee')],
        1811:[('E_1003_6','ap'),('E_3008_6','crit')],
        1812:[('E_1001_6','ap'),('E_3002_6','hp')],
        1813:[('E_1017_6','ap'),('E_5009_6','tough')],
        1814:[('E_1002_6','ap'),('E_5005_6','hit')],
    }
    for family, entries in bindings.items():
        rows = []
        for eid,stat in entries:
            name=cfg['equip'][eid]['name']
            rows.append(dict(equipment=eid, name=name, **equipment_stats(name, stat)))
        simple['equipment_bonds_104'][f'A_{family}_6'] = rows
    cfg['equipment_bonds_104']['heroes'] = len(simple['equipment_bonds_104'])
    cfg['equipment_bonds_104']['stats'] += sum(map(len, bindings.values()))
    validate_bindings(cfg)
