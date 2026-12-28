"""Exercise the actual Avatar bond panel and labels for every team and item."""
import json
import subprocess
import unittest

from bond_attributes_107 import rates, SECONDARY_KEYS
from bonds_104 import apply_stats
from equipment_bonds_104 import apply_equipment_stats
from prepared_config import SOURCE, read_prepared
from test_stat_power_103 import methods


class BondAttributesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = read_prepared(SOURCE)['document']['cfg']
        cls.simple = cls.cfg['system_simple']
        cls.bonds = cls.simple['bonds_104']
        cls.equipment = cls.simple['equipment_bonds_104']

    def test_roles_and_exception(self):
        self.assertEqual(rates(5, 'flee'), dict(flee=1.2))
        self.assertEqual(rates(5, 'hit', 'crit'), dict(hit=.9, crit=.9))
        self.assertEqual(rates(5, *SECONDARY_KEYS), dict.fromkeys(SECONDARY_KEYS, .5))
        self.assertEqual(rates(4, 'hp', 'defense'), dict(hp=.26, de_ph=.26, de_ma=.26))
        self.assertFalse([b['id'] for b in self.bonds if b.get('mechanism')])

        for bond in self.bonds:
            self.assertEqual(set(bond['families']), set(bond['benefits']))
            for family, benefit in bond['benefits'].items():
                self.assertNotIn('flat_by_quality', benefit)
                if bond['id'] == 'champion_summit_107':
                    self.assertTrue(benefit['mechanics'])
                    self.assertTrue(benefit['info'])
                    continue
                if set(benefit) == {'stats'}:
                    self.check_budget(len(bond['families']), benefit['stats'])
                if not bond['id'].removeprefix('b').isdigit():
                    continue
                if (bond['id'], family) == ('b087', 'A_1228'):
                    continue
                self.assertEqual(set(benefit), {'stats'})
        for aid, items in self.equipment.items():
            for item in items:
                if item['kind'] == 'stats':
                    self.check_budget(2, item['stats'])
                elif item['kind'] == 'mechanic':
                    self.assertTrue(item['mechanics'])
                else:
                    index = {'normal':10, 'captain':11, 'passive':13}[item.get('slot', 'normal')]
                    source = self.cfg['avatar'][aid]['pl'][index]
                    variants = self.simple['equipment_skill_variants_104'][aid][source]
                    self.assertIn(item['equipment'], variants, (aid, item))
                    if item.get('reworks'):
                        self.assertEqual(aid, 'A_1137_6')
                        rows = self.cfg['avatar'][aid]['battleForms'][1]['skillOverrides']
                        sid = variants[item['equipment']]
                        self.assertEqual(set(item['reworks']), {rows[source]['name']})
                        self.assertEqual(rows[source]['name'], rows[sid]['name'])

    def check_budget(self, size, stats):
        choices = set(stats)
        if 'de_ph' in choices:
            choices.remove('de_ph')
            choices.remove('de_ma')
            choices.add('defense')
        self.assertEqual(stats, rates(size, *choices))

    def test_retired_swaps_do_not_renumber_later_skills(self):
        from skin_reworks import RETIRED_SKILL_IDS
        self.assertTrue(all(f'S_{n}_6' not in self.cfg['skill'] for n in RETIRED_SKILL_IDS))
        self.assertFalse(any(s.get('skinReworkBond') for s in self.cfg['skill'].values()))
        for aid, ids in (('A_1211_6', (981006,981021,981024)),
                         ('A_1210_6', (981032,981047,981051)),
                         ('A_1201_6', (981076,981084,981085))):
            panel = self.cfg['avatar'][aid]['pl']
            self.assertEqual([panel[i] for i in (10,11,13)], [f'S_{n}_6' for n in ids])

    def test_summit_bonuses_follow_the_individual_kits(self):
        summit = next(b for b in self.bonds if b['id'] == 'champion_summit_107')
        self.assertEqual({hero: row['stats'] for hero, row in summit['benefits'].items()}, {
            'A_1810': dict(flee=.5, tough=.5),
            'A_1806': dict(ap=.2, hp=.2),
            'A_1805': dict(ap=.2, crit=.35),
            'A_1812': dict(ap=.2, hit=.35),
            'A_1813': dict(ap=.2, tough=.35),
            'A_1814': dict(crit=.5, hit=.5),
        })

    def test_native_entries_and_secondary_panel(self):
        definitions = methods('137_Avatar.as', {
            'bondPanel104':'stat,value', 'bondStatRates104':'benefit,quality',
            'bondSkillRateCopy106':'benefit,quality', 'bondMechanismCopy106':'bond,hero',
            'getBondEntries104':''})
        heroes, skills = {}, {}
        for bond in self.bonds:
            for family in bond['families']:
                aid = family + '_6'
                hero = self.cfg['avatar'][aid]
                heroes[aid] = {key:hero[key] for key in ('id','name','pl')}
        bond = next(b for b in self.bonds if b['id'] == 'b055')
        self.assertEqual(bond['benefits']['A_1137']['stats'], {'hp': .32, 'ap': .32})
        for star in (5, 6):
            self.assertEqual(self.simple['bond_skill_variants_104'][f'A_1137_{star}'], {'b062': {}})
        simple = {key:self.simple[key] for key in
                  ('bonds_104', 'equipment_bonds_104', 'bond_skill_variants_104')}
        gear = {e['equipment']:{'name':self.cfg['equip'][e['equipment']]['name']}
                for rows in self.equipment.values() for e in rows}
        initial = dict(hp=903007, ap=91007, de_ph=14003, de_ma=13007,
                       hit=10007, flee=20011, crit=31123, tough=17539)
        payload = dict(methods=definitions, simple=simple, heroes=heroes,
                       gear=gear, skills=skills, initial=initial)
        run = subprocess.run(['node','-e',PANEL], input=json.dumps(payload), text=True,
                             encoding='utf8', capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        panels = json.loads(run.stdout)
        for aid in heroes:
            family = aid[:-2]
            active = [b for b in self.bonds if family in b['families']]
            items = self.equipment[aid]
            expected = initial.copy()
            apply_stats(expected, aid, active)
            apply_equipment_stats(expected, items)
            panel, entries = panels[aid]
            self.assertEqual(panel, expected, aid)
            self.assertEqual(len(entries), len(active)+len(items))
            for entry in entries:
                self.assertTrue(entry['isOK'])
                self.assertNotRegex(entry['info'], r'undefined|NaN|\n\n$')
            for bond, entry in zip(active, entries):
                benefit = bond['benefits'][family]
                if bond['id'] == 'champion_summit_107':
                    self.assertIn(benefit['info'], entry['info'])
                stats = benefit.get('stats_by_quality', {}).get('6', benefit.get('stats', {}))
                for key, rate in stats.items():
                    label = dict(hp='生命',ap='攻击',de_ph='物防',de_ma='法防',
                                 hit='命中',flee='闪避',crit='暴击',tough='韧性')[key]
                    self.assertIn(f'{label}提高{rate*100:g}%', entry['info'])
                if aid == 'A_1137_6' and bond['id'] == 'b055':
                    for name in ('毁灭虹吸', '死亡之子'):
                        self.assertNotIn(name, entry['info'])


# Isolate panel arithmetic and tooltip construction. Activate all matching rows
# together here to exercise rounding order, independent of lineup/slot limits.
PANEL = r"""
const d=JSON.parse(require('fs').readFileSync(0,'utf8')), int=Math.trunc, result={};
const GlobalData={$mConfig_simple:d.simple,$mConfig_avatar:d.heroes,$mConfig_equip:d.gear};
const Tools={toInt:v=>int(Number(v.toFixed(5)))};
function SkillSet(id){this.skillSetData={name:d.skills[id]};this.getInfo=()=>"";}
SkillSet.conciseInfo104=s=>s;
for (const [id,hero] of Object.entries(d.heroes)) {
  const u={avatarData:hero,getStar:()=>6,
    getBondRows104:()=>d.simple.bonds_104.filter(b=>b.families.includes(id.slice(0,-2))),
    getEquipmentBondRows104:()=>d.simple.equipment_bonds_104[id]};
  for (const [key,[params,body]] of Object.entries(d.methods))
    u[key]=new Function(params,'with(this){'+body+'}');
  const panel=Object.fromEntries(Object.entries(d.initial).map(([k,v])=>[k,u.bondPanel104(k,v)]));
  result[id]=[panel,u.getBondEntries104()];
}
console.log(JSON.stringify(result));
"""
