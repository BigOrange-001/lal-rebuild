import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit
from bonds_104 import profile_bonds
from champion_camille import CHAMPION as CAMILLE
from champion_kaisa import AID as KAISA, CAPTAIN, NORMAL, PASSIVE, builtin_asset
from champion_kaisa_battle import apply_beacon
from gameplay_roster import GameplayRosterEquipment
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle


class ChampionKaisaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.doc = load_game_config(root / 'config/reconstruction/full-config.json')
        cls.cfg = cls.doc['cfg']

    def unit(self, aid, side, lane, pos, *, level=10, rank=10, leader=False, bonds=()):
        u = base_unit(self.cfg, aid, level, rank, lane, pos, leader, side)
        if bonds:
            u['bonds_104'] = list(bonds)
        return u

    def test_builtin_media_config_and_acquisition(self):
        hero = self.cfg['avatar'][KAISA]
        self.assertEqual(hero['role'], '勇猛型')
        self.assertEqual(hero['tl'][:2], [2, 1])
        self.assertEqual(hero['pl'][9:14], [550, NORMAL, CAPTAIN, 'E_008', PASSIVE])
        self.assertEqual(self.cfg['skill'][NORMAL]['pl'][:2], [0, 1])
        self.assertEqual(self.cfg['skill'][CAPTAIN]['pl'][:2], [1, 3])
        self.assertEqual(self.cfg['skill'][PASSIVE]['pl'][:2], [0, 0])
        self.assertEqual(len(self.cfg['skill'][PASSIVE]['tipNotes105']), 2)

        for mode, pool in self.cfg['summon_calibration']['pools'].items():
            ids = {card['id'] for quality in pool['qualities'].values() for card in quality['cards']}
            if mode in ('advanced', 'vip'):
                self.assertIn(KAISA, ids)

        media = self.cfg['champion_kaisa']['media']
        aliases = {row['alias'] for row in self.cfg['mod_runtime']['assets']}
        for row in media['assets']:
            self.assertIn(row['alias'], aliases)
            content, mime = builtin_asset(self.cfg, media['digest'], row['path'])
            self.assertEqual(mime, 'image/png')
            self.assertEqual(len(content), row['bytes'])

    def test_dual_wing_calibration_diverges_between_tank_and_dps_builds(self):
        dps = self.unit(KAISA, 1, 0, .80)
        dps.update(hp=100000, hp_max=100000, ap=10000, de_ph=4000, de_ma=4000)
        dps['new_4attrs'] = {'hit': 1000, 'flee': 0, 'crit': 1000, 'tough': 0}

        tank = self.unit(KAISA, 1, 1, .80)
        tank.update(hp=200000, hp_max=200000, ap=10000, de_ph=4000, de_ma=4000)
        tank['new_4attrs'] = {'hit': 0, 'flee': 0, 'crit': 0, 'tough': 0}

        foe = self.unit('A_1028_6', 2, 0, .20)
        battle = SkillCompleteBattle([dps, tank], [foe], config=self.cfg)
        dps, tank = battle.a

        self.assertEqual(battle._get_hit(dps), 5000)
        self.assertEqual(battle._get_crit(dps), 5000)
        self.assertEqual(battle._get_de_ph(dps), 4000)

        self.assertEqual(battle._get_de_ph(tank), 5400)
        self.assertEqual(battle._get_de_ma(tank), 5400)
        self.assertEqual(battle._get_hit(tank), 0)

        battle._add_buff(tank, 'shield', 2, 1000, source=tank)
        self.assertEqual(battle._buff(tank, 'shield').value, 1250)

    def test_seeker_sure_hit_lance_beacon_cap_and_self_rehit_detonation(self):
        owner = self.unit(KAISA, 1, 0, .90, rank=10)
        owner.update(hp=100000, hp_max=100000, ap=10000)
        owner['new_4attrs'] = {'hit': 0, 'flee': 0, 'crit': 0, 'tough': 0}

        lane_front = self.unit('A_1001_5', 2, 0, .30)
        other_a = self.unit('A_1028_6', 2, 1, .25)
        other_b = self.unit('A_1012_6', 2, 2, .25)
        other_c = self.unit('A_1105_6', 2, 1, .15)
        for u, ap in ((lane_front, 500), (other_a, 9000), (other_b, 8000), (other_c, 7000)):
            u.update(hp=200000, hp_max=200000, ap=ap)
            u['new_4attrs'] = {'hit': 0, 'flee': 999999, 'crit': 0, 'tough': 0}

        battle = SkillCompleteBattle([owner], [lane_front, other_a, other_b, other_c], config=self.cfg)
        owner = battle.a[0]
        lane_front, other_a, other_b, other_c = battle.b
        front_pos_before = lane_front['pos']

        # Rank 10 endpoints: 18% HP + 80% AP shield, 110% phys, 90% magic lance.
        self.assertAlmostEqual(owner['skill']['skills'][0][4], 0.18)
        self.assertAlmostEqual(owner['skill']['skills'][0][5], 0.80)
        self.assertAlmostEqual(owner['skill']['skills'][0][9], 1.10)
        self.assertAlmostEqual(owner['skill']['skills'][0][11], 0.90)

        self.assertTrue(battle._apply_native_skill(owner, battle.b))
        self.assertGreater(battle._buff_value(owner, 'shield'), 0)
        self.assertLess(lane_front['pos'], front_pos_before)
        # Lance never misses despite 999,999 flee, applies curse, beacon, and blade sunder.
        self.assertLess(other_a['hp'], 200000)
        self.assertIsNotNone(battle._buff(other_a, 'curse'))
        self.assertAlmostEqual(battle._buff_value(other_a, 'sunder'), 0.30)
        self.assertIn(id(owner), other_a.get('_champ_kaisa_beacons', {}))

        # Second cast prefers unmarked highest-AP hero (other_b); third cast evicts oldest beacon (other_a).
        self.assertTrue(battle._apply_native_skill(owner, battle.b))
        self.assertIn(id(owner), other_b.get('_champ_kaisa_beacons', {}))
        self.assertTrue(battle._apply_native_skill(owner, battle.b))
        self.assertNotIn(id(owner), other_a.get('_champ_kaisa_beacons', {}))
        self.assertIn(id(owner), other_b.get('_champ_kaisa_beacons', {}))
        self.assertIn(id(owner), other_c.get('_champ_kaisa_beacons', {}))

        # Single-target self-rehit detonates existing beacon -> stuns target and deals blade burst.
        for extra in (other_b, other_c, lane_front):
            extra['hp'] = 0
        self.assertTrue(battle._apply_native_skill(owner, battle.b))
        self.assertIn(id(owner), other_a.get('_champ_kaisa_beacons', {}))
        self.assertIsNone(battle._buff(other_a, 'stun'))
        hp_before_detonate = other_a['hp']
        self.assertTrue(battle._apply_native_skill(owner, battle.b))
        self.assertIsNotNone(battle._buff(other_a, 'stun'))
        self.assertLess(other_a['hp'], hp_before_detonate)

    def test_seeker_physical_hit_consumes_existing_beacon_before_lance_marks_other_lane(self):
        for physical_hit in (False, True):
            with self.subTest(physical_hit=physical_hit):
                owner = self.unit(KAISA, 1, 0, .9)
                front = self.unit('A_1001_5', 2, 0, .3)
                lance_target = self.unit('A_1028_6', 2, 1, .3)
                battle = SkillCompleteBattle([owner], [front, lance_target], config=self.cfg)
                owner = battle.a[0]
                front, lance_target = battle.b
                apply_beacon(battle, owner, front)
                with patch.object(battle, 'hit', side_effect=lambda a, t, ratio, kind, **kwargs: physical_hit if kind == 1 else True):
                    self.assertTrue(battle._apply_native_skill(owner, battle.b))
                self.assertEqual(id(owner) in front['_champ_kaisa_beacons'], not physical_hit)
                self.assertEqual(battle._buff(front, 'stun') is not None, physical_hit)
                self.assertIn(id(owner), lance_target['_champ_kaisa_beacons'])

    def test_apex_detonates_existing_beacon_only_if_either_component_hits(self):
        for damage_hits in ((False, False), (True, False), (False, True)):
            with self.subTest(damage_hits=damage_hits):
                owner = self.unit(KAISA, 1, 0, .8, leader=True)
                foe = self.unit('A_1001_5', 2, 0, .3)
                battle = SkillCompleteBattle([owner], [foe], config=self.cfg)
                owner, foe = battle.a[0], battle.b[0]
                apply_beacon(battle, owner, foe)
                mark = foe['_champ_kaisa_beacons'][id(owner)]
                outcomes = iter(damage_hits)
                with patch.object(battle, 'hit', side_effect=lambda *args, **kwargs: next(outcomes, False)) as hit:
                    self.assertTrue(battle._apply_native_skill(owner, battle.b, 'leader_skill'))
                self.assertGreaterEqual(hit.call_count, 2)
                self.assertEqual(battle._buff(foe, 'stun') is not None, any(damage_hits))
                self.assertEqual(foe['_champ_kaisa_beacons'][id(owner)] is mark, not any(damage_hits))

    def test_lethal_skill_hits_consume_beacon_and_heal_the_targets_lane(self):
        for phase in ('seeker_physical', 'seeker_lance', 'apex_attack', 'apex_health'):
            with self.subTest(phase=phase):
                lane = int(phase == 'seeker_lance')
                owner = self.unit(KAISA, 1, 0, .8, leader=True)
                ally = self.unit('A_1012_6', 1, lane, .8)
                foe = self.unit('A_1001_5', 2, lane, .3)
                battle = SkillCompleteBattle([owner, ally], [foe], config=self.cfg)
                owner, ally = battle.a
                foe = battle.b[0]
                ally['hp'] = ally['hp_max'] // 2
                hp_before = ally['hp']
                foe['hp'] = 1
                apply_beacon(battle, owner, foe)

                def hit(attacker, victim, coefficient, damage_type, *, no_crit=False):
                    if phase == 'apex_health' and not no_crit:
                        return False
                    battle._injured(victim, 1, damage_type, source=attacker)
                    return True

                slot = 'leader_skill' if phase.startswith('apex') else 'skill'
                with patch.object(battle, 'hit', side_effect=hit) as hit_spy:
                    self.assertTrue(battle._apply_native_skill(owner, battle.b, slot))
                self.assertEqual([call.args[3] for call in hit_spy.call_args_list],
                                 [1] if phase == 'seeker_physical' else [2, 2] if phase == 'apex_health' else [2])
                self.assertEqual(foe['hp'], 0)
                self.assertNotIn(id(owner), foe['_champ_kaisa_beacons'])
                self.assertGreater(ally['hp'], hp_before)
                self.assertIsNone(battle._buff(foe, 'stun'))

    def test_camille_cross_lane_synergy_conducts_stun_protects_both_lanes_and_honors_bond(self):
        kaisa = self.unit(KAISA, 1, 2, .80, bonds=('champion_twins_106',))
        camille = self.unit(CAMILLE, 1, 0, .80, leader=True, bonds=('champion_twins_106',))
        rear_ally = self.unit('A_1001_5', 1, 0, .92)
        kaisa.update(hp=200000, hp_max=200000, ap=10000)
        camille.update(hp=60000, hp_max=100000, ap=8000)
        rear_ally.update(hp=40000, hp_max=100000, ap=5000)

        carry = self.unit('A_1028_6', 2, 1, .20)
        support = self.unit('A_1004_5', 2, 1, .15)
        carry.update(hp=300000, hp_max=300000, ap=12000)
        support.update(hp=200000, hp_max=200000, ap=4000)

        battle = SkillCompleteBattle([kaisa, camille, rear_ally], [carry, support], config=self.cfg)
        kaisa, camille, rear_ally = battle.a
        carry, support = battle.b

        # Kai'Sa marks enemy carry in lane 1 with Void Seeker (Guard Wing: 25% weak).
        self.assertTrue(battle._apply_native_skill(kaisa, battle.b))
        self.assertIn(id(kaisa), carry.get('_champ_kaisa_beacons', {}))
        self.assertAlmostEqual(battle._buff_value(carry, 'weak'), 0.25)

        # Camille casts Engage from lane 0 -> jumps to lane 1 and stuns carry for 2 turns.
        battle._add_buff(camille, 'poison', 2, 100)
        self.assertTrue(battle._apply_native_skill(camille, battle.b))
        self.assertEqual(camille['line'], 1)
        # Purify mitigates the next DOT tick without removing the poison.
        self.assertIsNotNone(battle._buff(camille, 'poison'))
        self.assertGreater(battle._purify_layers(camille), 0)
        self.assertGreater(battle._buff_value(camille, 'shield'), 0)
        self.assertGreater(camille['hp'], 60000)
        # Rear ally in vacated lane 0 gets shield and 3-turn steel (extended by champion_twins_106 bond!).
        self.assertGreater(battle._buff_value(rear_ally, 'shield'), 0)
        self.assertEqual(battle._buff(rear_ally, 'steel').round, 3)
        # Carry was already stunned by Camille (2 turns), so beacon detonation conducts 1-turn stun to support!
        self.assertEqual(battle._buff(carry, 'stun').round, 2)
        self.assertEqual(battle._buff(support, 'stun').round, 1)

        # Bond raises per-round escort cap from 2 to 3.
        mover = self.unit('A_1018_6', 1, 0, .80)
        mover.update(hp=50000, hp_max=50000)
        battle.a.append(mover)
        battle.state(mover)
        battle._reline(mover, 1, 1500)
        battle._reline(mover, 2, 1500)
        self.assertEqual(kaisa['_champ_kaisa']['escort_count'], 3)
        battle._remove_buff(mover, 'shield')
        battle._reline(mover, 0, 1500)
        self.assertEqual(kaisa['_champ_kaisa']['escort_count'], 3)
        self.assertEqual(battle._buff_value(mover, 'shield'), 0)

    def test_champion_twins_bond_gives_camille_more_health_for_her_shield(self):
        ids = [f'{KAISA}|1', f'{CAMILLE}|2']
        profile = {
            'avatars': {
                ids[0]: {'aid': KAISA, 'lv': 99, 'slv': 10, 'phase': 0},
                ids[1]: {'aid': CAMILLE, 'lv': 99, 'slv': 10, 'phase': 0},
            },
            'team': [ids + [None] * 4],
            'attrs': {'team_num': 0, 'dn': {}},
            'my_equips': {},
            'as_equips': [[] for _ in range(6)],
        }
        active = profile_bonds(self.cfg, profile, ids[0])
        self.assertEqual([b['id'] for b in active], ['champion_twins_106'])

        solo_profile = dict(profile, team=[[ids[1]] + [None] * 5])
        roster = GameplayRosterEquipment(None, self.doc)
        bonded_camille = roster.battle_attributes(profile, ids[1])
        solo_camille = roster.battle_attributes(solo_profile, ids[1])
        self.assertEqual(bonded_camille['ap'], solo_camille['ap'])
        # Bond growth truncates before the default form's independent multiplier.
        with patch('battle_forms.apply_panel'):
            base = roster.battle_attributes(solo_profile, ids[1])['hp_max']
        self.assertEqual(solo_camille['hp_max'], int(base * 1.1))
        self.assertEqual(bonded_camille['hp_max'], int(int(round(base * 1.28, 5)) * 1.1))

    def test_apex_solo_lane_guard_gather_no_crit_hp_and_guard_damage_share(self):
        kaisa = self.unit(KAISA, 1, 0, .80, leader=True)
        kaisa.update(hp=200000, hp_max=200000, ap=10000)
        same_foe = self.unit('A_1001_5', 2, 0, .30)
        other_front = self.unit('A_1028_6', 2, 1, .35)
        other_back = self.unit('A_1105_6', 2, 1, .05)
        for u, ap in ((same_foe, 3000), (other_front, 8000), (other_back, 15000)):
            u.update(hp=250000, hp_max=250000, ap=ap)

        # Solo in lane 0: Apex stays in lane 0 instead of abandoning lane 0.
        battle = SkillCompleteBattle([kaisa], [same_foe, other_front, other_back], config=self.cfg)
        kaisa = battle.a[0]
        self.assertTrue(battle._apply_native_skill(kaisa, battle.b, 'leader_skill'))
        self.assertEqual(kaisa['line'], 0)

        # With an ally holding lane 0: Apex jumps to lane 1, self-triggers escort, gathers backline, and shares damage.
        holder = self.unit('A_1001_5', 1, 0, .90)
        partner = self.unit('A_1206_6', 1, 1, .85)
        holder.update(hp=80000, hp_max=100000, ap=4000)
        partner.update(hp=80000, hp_max=100000, ap=9000)
        kaisa2 = self.unit(KAISA, 1, 0, .80, leader=True)
        kaisa2.update(hp=200000, hp_max=200000, ap=10000)
        other_front.update(hp=250000)
        other_back.update(hp=250000, pos=150)

        battle = SkillCompleteBattle([kaisa2, holder, partner], [same_foe, other_front, other_back], config=self.cfg)
        kaisa2, holder, partner = battle.a
        _, other_front, other_back = battle.b
        back_pos_before = other_back['pos']

        with patch.object(battle, 'hit', wraps=battle.hit) as hit_spy:
            self.assertTrue(battle._apply_native_skill(kaisa2, battle.b, 'leader_skill'))
            no_crit_flags = [bool(c.kwargs.get('no_crit')) for c in hit_spy.call_args_list]
            self.assertEqual(no_crit_flags, [False, True, False, True])

        self.assertEqual(kaisa2['line'], 1)
        self.assertGreater(battle._buff_value(holder, 'shield'), 0)
        self.assertGreater(other_back['pos'], back_pos_before)
        self.assertIsNotNone(battle._buff(kaisa2, 'taunt'))
        self.assertIsNotNone(battle._buff(kaisa2, 'bless'))

        # Clear shields to measure exact 15% beacon reduction + 30% direct damage share onto Guard Wing Kai'Sa.
        battle._remove_buff(partner, 'shield')
        battle._remove_buff(kaisa2, 'shield')
        kaisa_hp_before = kaisa2['hp']
        partner_hp_before = partner['hp']
        battle._injured(partner, 10000, damage_type=1, source=other_front, derived=False)
        partner_lost = partner_hp_before - partner['hp']
        kaisa_lost = kaisa_hp_before - kaisa2['hp']
        self.assertGreater(kaisa_lost, 0)
        self.assertAlmostEqual(kaisa_lost / max(1, partner_lost + kaisa_lost), 0.30, delta=0.02)

    def test_wild_form_pauses_kaisa_triggers_and_beacon_expires_after_two_turns(self):
        kaisa = self.unit(KAISA, 1, 0, .80)
        mover = self.unit('A_1018_6', 1, 1, .80)
        foe = self.unit('A_1028_6', 2, 2, .20)
        for u in (kaisa, mover, foe):
            u.update(hp=100000, hp_max=100000, ap=8000)

        battle = SkillCompleteBattle([kaisa, mover], [foe], config=self.cfg)
        kaisa, mover = battle.a
        foe = battle.b[0]

        # Apply beacon via Seeker, verify 15% outgoing damage reduction and 2-turn expiry.
        self.assertTrue(battle._apply_native_skill(kaisa, battle.b))
        self.assertIn(id(kaisa), foe.get('_champ_kaisa_beacons', {}))
        battle._remove_buff(mover, 'shield')
        hp_before = mover['hp']
        battle._injured(mover, 1000, damage_type=1, source=foe)
        self.assertLess(hp_before - mover['hp'], 1000)

        # Two turns active (rounds 2->1, 1->0), expires at start of 3rd turn (0->deleted).
        battle._settle_turn_buffs(foe)
        self.assertIn(id(kaisa), foe.get('_champ_kaisa_beacons', {}))
        battle._settle_turn_buffs(foe)
        self.assertIn(id(kaisa), foe.get('_champ_kaisa_beacons', {}))
        battle._settle_turn_buffs(foe)
        self.assertNotIn(id(kaisa), foe.get('_champ_kaisa_beacons', {}))

        # When Kai'Sa is in Camille wild form, cross-lane escort does not fire.
        battle._add_buff(kaisa, 'camille_wild', 2)
        battle._remove_buff(mover, 'shield')
        battle._reline(mover, 2, 1500)
        self.assertEqual(battle._buff_value(mover, 'shield'), 0)

    def test_skill_popup_renders_hero_terms_and_notes(self):
        import shutil
        import subprocess
        import sys
        root = Path(__file__).resolve().parents[1]
        if str(root / 'scripts') not in sys.path:
            sys.path.insert(0, str(root / 'scripts'))
        from test_skill_tips_native import translate

        node = shutil.which('node')
        if not node:
            self.skipTest('node is not in PATH')
        js = f"""
const assert = require('assert');
const uint = x => Number(x) >>> 0, int = x => Math.trunc(Number(x) || 0);
const methods = {{}};
const Tools = {{formatLineX: (t) => t}};
const GlobalTextStyle = {{COLOR_W_W_Y_G: 'W_W_Y_G'}};
const GameMapTools = {{toPercentage: v => Math.round(v * 100) + '%'}};
const Avatar = {{damageAttack104: () => {{ const a = []; a[20] = 0.5; return a; }}}};
const GlobalLanguageStr = {{getLanguageStr: (id, v) => 'HP' + id + ':' + v}};
const GlobalData = {{
  $mConfig_avatar: {{{KAISA!r}: {self.cfg['avatar'][KAISA]['tipTerms105']!r}}},
  $mConfig_skill: {{{PASSIVE!r}: {{tipNotes105: {self.cfg['skill'][PASSIVE]['tipNotes105']!r}}}}}
}};
GlobalData.$mConfig_avatar[{KAISA!r}] = {{tipTerms105: GlobalData.$mConfig_avatar[{KAISA!r}]}};
{translate()}
function makeSkill(id, info, w, c) {{
  const s = Object.create(methods);
  s.skillSetData = {{id, warmup: w, cooldown: c, hpType: 0}};
  s.avatar = {{avatarData: {{id: {KAISA!r}}}}};
  s.formDefinition = () => GlobalData.$mConfig_skill[id];
  s.getInfo = () => info;
  return s;
}}
const p = makeSkill({PASSIVE!r}, {self.cfg['skill'][PASSIVE]['info']!r}, 0, 0);
const details = p.getInfoDetails();
assert.ok(details.includes('[翼装校准：'));
assert.ok(details.includes('[猎空信标：'));
const html = methods.formatTip105(details);
assert.ok(html.includes('<font color="#7fd8ff">翼装校准</font>'));
assert.ok(html.includes('<font color="#5ce1ff">猎空信标</font>'));
"""
        run = subprocess.run([node, '-e', js], text=True, encoding='utf-8', capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr or run.stdout)


if __name__ == '__main__':
    unittest.main()
