"""Compare the form picker with actual battle snapshots at every normal rank."""
from decimal import Decimal, ROUND_HALF_UP
import json
import math
import re
import subprocess
import unittest
from pathlib import Path

from battle_forms import form_snapshot, override_row
from prepared_config import read_prepared, SOURCE
from test_skill_rank_growth_104 import translated

ROOT = Path(__file__).resolve().parents[1]


def expected(cfg, hero, form, level, normal, passive):
    def replace(match):
        kind, key, *path = match[1].split(':')
        sid = passive if kind == 'passive' else normal
        row = override_row(cfg, form, sid) or cfg['skill'][sid]
        if kind == 'wave':
            action = form_snapshot(cfg, form, sid, level)['skills'][int(key)]
            percent = action[1] * row['steelWavePierce107'] * 100
        elif kind == 'part':
            percent = float(path[0]) * row.get('equipment_parts_104', {}).get(key, 1)
        elif kind == 'linear':
            percent = float(key) * (1 + (level - 1) / 9)
        else:
            actions = form_snapshot(cfg, form, sid, 1 if sid == passive else level)['skills']
            action = actions[int(key)]
            value = action
            for index in path[0].split('.'):
                value = value[int(index)]
            if kind == 'flat':
                return str(math.floor(value + .5))
            if kind == 'rankSum':
                value += action[int(path[1])]
            else:
                value *= row.get('rankDisplayFactors104', {}).get(key+':'+path[0], 1)
            percent = value * 100
        value = math.floor(percent * 100 + .5) / 100
        rounded = Decimal(value).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
        return f'{float(rounded):g}%'

    return re.sub(r'\{([^{}]+)\}', replace, form.get('descriptionTemplate', form['description']))


def variants(cfg, hero, form, slot):
    simple = cfg['system_simple']
    aid = hero['id']
    source = hero['pl'][slot]
    variants = {source}
    key = 'skill' if slot == 10 else 'skillB'
    for bond in simple['bond_skill_variants_104'].get(aid, {}).values():
        if bond.get(key):
            variants.add(bond[key])
    equipment = simple['equipment_skill_variants_104'].get(aid, {})
    for sid in sorted(variants):
        yield sid
        yield from equipment.get(sid, {}).values()


class LivePreviewTest(unittest.TestCase):
    def test_live_form_values(self):
        cfg = read_prepared(SOURCE)['document']['cfg']
        source = (ROOT / 'client/src/stages/139_SkillSet.as').read_text('utf8')
        runner = """
const int=Math.trunc, Tools={clone:structuredClone};
const init=function(){with(this){/*INIT*/}};
const render=function(){with(this){/*RENDER*/}};
function SkillSet(id,hero,lv,leader,form){
  const row=form.rows[id];
  Object.assign(this,{lv,skills:null,m_cooldownNum:0,isSuper:leader,formDefinition:()=>row,
     getLevelInfo:render,skillSetData:{id,skills:row.skill,skillUp:row.skillUp,skillUpPaths:row.skillUpPaths}});
  init.call(this);
}
function preview(hero,form){/*PREVIEW*/}
const data=JSON.parse(require('fs').readFileSync(0,'utf8'));
const skill=id=>({skillSetData:{id}});
const output=[];
for(const form of data)for(const [n,p] of form.pairs)for(let slv=1;slv<=10;slv++)
  output.push(preview({slv,skill0:skill(n),skillB:skill(p)},form));
console.log(JSON.stringify(output));
"""
        for marker, method in [('INIT', 'init'), ('RENDER', 'getLevelInfo'), ('PREVIEW', 'formValues')]:
            runner = runner.replace('/*'+marker+'*/', translated(source, method))
        entries, checks = [], []
        for aid, hero in cfg['avatar'].items():
            for form in hero.get('battleForms', []):
                n, p = hero['pl'][10], hero['pl'][13]
                pairs = {(sid, p) for sid in variants(cfg, hero, form, 10)}
                pairs.update((n, sid) for sid in variants(cfg, hero, form, 13))
                rows = {}
                for normal, passive in sorted(pairs):
                    for sid in (normal, passive):
                        if sid and sid not in rows:
                            row = override_row(cfg, form, sid) or cfg['skill'][sid]
                            rows[sid] = {k: row[k] for k in ('skill', 'skillUp', 'skillUpPaths',
                                'rankDisplayFactors104', 'equipment_parts_104', 'rankManualDisplay104',
                                'rankGrowth104', 'steelWavePierce107') if k in row}
                    for lv in range(1, 11):
                        checks.append(((aid, form['id'], normal, passive, lv),
                                       expected(cfg, hero, form, lv, normal, passive)))
                entries.append(dict(description=form['description'], descriptionTemplate=form.get('descriptionTemplate'),
                                    pairs=sorted(pairs), rows=rows))
        result = subprocess.run(['node', '-e', runner], input=json.dumps(entries, ensure_ascii=False),
                                encoding='utf8', capture_output=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr[:1000])
        texts = json.loads(result.stdout)
        self.assertEqual(len(checks), len(texts))
        for text, (case, wanted) in zip(texts, checks):
            self.assertEqual(text, wanted, case)
            self.assertNotRegex(text, r'[{}]|NaN|undefined')
        self.assertGreaterEqual(len(entries), 423)
        print(len(entries), 'forms,', len(checks), 'preview comparisons')
