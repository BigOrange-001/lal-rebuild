"""Integration tests for the three specialization-only linked hero kits."""
import unittest
from pathlib import Path
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from link_forms import redistribute
from manual_ability_sim import SkillCompleteBattle


class LinkFormsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json')['cfg']

    def unit(self, number=1001, lane=0, team=1, form='balanced', **values):
        return base_unit(self.cfg, f'A_{number}_6', 99, 10, lane, .5, True, team,
                         overrides=dict(battle_form=form, **values))

    def setup_match(self, number, *allies, team=1):
        group = [self.unit(number, form='spec2', team=team), *allies]
        foes = [self.unit(1001, 0, 3-team, hp_max=5000000, hp=5000000)]
        battle = SkillCompleteBattle(*( (group,foes) if team == 1 else (foes,group)), config=self.cfg)
        party = battle.a if team==1 else battle.b
        return battle, party

    def test_blood_conserves_hp_and_does_not_heal_or_revive(self):
        b, (v, a, c, inactive) = self.setup_match(1109, self.unit(), self.unit(), self.unit(lane=1))
        for unit, hp, capacity in zip([v,a,c,inactive],[150000,900000,10000,750],[400000,1000000,200000,1000]):
            unit.update(hp=hp, hp_max=capacity)
        with patch.object(b,'_injured',side_effect=AssertionError('unexpected combat event')):
            b.link_end_round107()
        self.assertEqual([v['hp'], a['hp'], c['hp'], inactive['hp']], [265000,662500,132500,750])
        b.link_end_round107()
        self.assertEqual([v['hp'], a['hp'], c['hp']], [265000,662500,132500])
        for unit, hp, capacity in zip([v,a,c,inactive],[1,1,2,0],[1,10**6,1,1000]):
            unit.update(hp=hp, hp_max=capacity)
        redistribute([v,a,c,inactive])
        self.assertEqual([u['hp'] for u in (v,a,c,inactive)], [1,2,1,0])

    def test_contract_kits_use_correct_targets_and_global_rebalance(self):
        v = self.unit(1109, form='spec2')
        foes = [self.unit(team=2,hp=2000,hp_max=500000), self.unit(team=2,hp=500000,hp_max=500000)]
        b = SkillCompleteBattle([v,self.unit(),self.unit(lane=1)],foes,config=self.cfg)
        v,ally,other = b.a
        ally['hp'] = other['hp'] = 100
        before = [u['hp'] for u in b.b]
        self.assertTrue(b._apply_native_skill(v,b.b))
        self.assertEqual(b.b[0]['hp'], before[0])
        self.assertLess(b.b[1]['hp'], before[1])
        self.assertGreater(ally['hp'], 100)
        self.assertEqual(other['hp'], 100)
        self.assertTrue(b._apply_native_skill(v,b.b,'leader_skill'))
        self.assertAlmostEqual(other['hp']/other['hp_max'], v['hp']/v['hp_max'], places=4)

    def test_linked_panel_reverts_without_losing_permanent_growth(self):
        b, (t, a, c) = self.setup_match(1093, self.unit(ap=80000,new_4attrs=dict(crit=42000)),
                                         self.unit(ap=20000))
        self.assertIs(b.state(t)['twin'], a)
        self.assertEqual(t['ap'],a['ap'])
        self.assertEqual(t['new_4attrs']['crit'], a['new_4attrs']['crit'])
        self.assertEqual(t['de_ph'],a['de_ph'])
        original = self.unit(1093,form='spec2')
        self.assertEqual(t['hp_max'],original['hp_max'])
        t['ap'] += 222
        b._reline(a, 1, forced=True)
        self.assertNotIn('twin',b.state(a))
        self.assertEqual(t['ap'],original['ap']+222)
        self.assertEqual(t['new_4attrs']['crit'],original['new_4attrs']['crit'])
        self.assertIs(b.twin_link107(t),c)
        self.assertEqual(t['ap'], c['ap'])
        c['hp'] = 0
        b.death(c)
        self.assertNotIn('twin',b.state(t))
        self.assertEqual(t['ap'],original['ap']+222)

    def test_twin_double_cast_and_attack_no_infinite_recursion(self):
        b, (t, a) = self.setup_match(1093,self.unit(team=2),team=2)
        target = b.a[0]
        t['hp'] -= 1000
        a['hp'] -= 1000
        self.assertTrue(b._apply_native_skill(t,b.a))
        self.assertIsNotNone(b._buff(target,'sunder'))
        self.assertEqual(a['hp'],a['hp_max'])
        self.assertTrue(b._apply_native_skill(t,b.a,'leader_skill'))
        with patch.object(b,'_basic_attack',wraps=b._basic_attack) as attacks:
            b._basic_attack(a,target)
            self.assertEqual(attacks.call_count, 2)
        b.link_end_round107()
        b.link_end_round107()
        with patch.object(b,'_basic_attack',wraps=b._basic_attack) as attacks:
            b._basic_attack(t,target)
            self.assertEqual(attacks.call_count, 1)

    def test_carrier_protects_allows_cast_and_releases(self):
        b, (t,a,c) = self.setup_match(1138,self.unit(ap=25000),self.unit(ap=50000))
        foe = b.b[0]
        original = t['de_ph']
        self.assertTrue(b._apply_native_skill(t,b.b))
        self.assertIs(b.state(t)['passenger'],c)
        self.assertIs(b.state(c)['carrier'],t)
        self.assertEqual(t['de_ph'],original+int(.3*c['de_ph']))
        self.assertFalse(any(u is c for u in b.opponents(foe)))
        self.assertFalse(any(u is c for u in b.ranged_foes(foe)))
        self.assertFalse(any(u is c for u in b._living_opponents(foe)))
        self.assertTrue(any(u is c for u in b.ranged_allies(t)))
        from battle_mod_effects import targets
        self.assertEqual(targets(foe,b.a,b.b,[None,'damage','all_enemies',-1],{},3001),[t,a])
        foe['_mod_event'] = dict(source=c, sourceAlly=False)
        self.assertFalse(targets(foe,b.a,b.b,[None,'damage','event_source',-1],{},3001))
        foe.pop('_mod_event')
        guest_hp = c['hp']
        b._injured(c,5000,3,source=foe)
        self.assertEqual(c['hp'],guest_hp)
        self.assertLess(t['hp'],t['hp_max'])
        self.assertTrue(b._apply_native_skill(c,b.b))
        self.assertFalse(b._reline(c,1))
        self.assertEqual(c['pos'],t['pos'])
        with patch.object(b,'ranged_repeat',wraps=b.ranged_repeat) as repeat:
            self.assertTrue(b._apply_native_skill(t,b.b,'leader_skill'))
            self.assertIs(repeat.call_args.args[0],c)
            self.assertTrue(repeat.called)
        self.assertTrue(b._apply_native_skill(t,b.b))
        self.assertIsNotNone(b._buff(foe,'silence'))
        b.link_end_round107()
        self.assertIs(b.state(t)['passenger'],c)
        b.link_end_round107()
        self.assertNotIn('carrier',b.state(c))
        self.assertEqual(t['de_ph'],original)
        self.assertIsNone(b._buff(c,'critup'))
        self.assertTrue(any(u is c for u in b.opponents(foe)))

    def test_carried_passive_still_observes_stuns(self):
        b,(t,lux) = self.setup_match(1138,self.unit(1060))
        b._apply_native_skill(t,b.b)
        self.assertNotIn(lux,b.opponents(b.b[0]))
        b.six_next_stun(b.b[0])
        self.assertEqual(b.state(lux)['next_lux_count'],1)
        self.assertIsNotNone(b._buff(t,'shield'))
        self.assertIsNotNone(b._buff(lux,'shield'))

    def test_normal_and_captain_item_bonds_on_all_links(self):
        for number,normal_slot in ((1093,5),(1109,5),(1138,4)):
            key=f'A_{number}_6'
            unit=self.unit(number,form='spec2')
            rows=self.cfg['avatar'][key]['battleForms'][2]['skillOverrides']
            for slot,column in (('skill',normal_slot),('leader_skill',4)):
                sid=unit[slot]['skid']
                variants=self.cfg['system_simple']['equipment_skill_variants_104'][key][sid]
                base=rows[sid]['skill'][0]
                actions=[rows[variant]['skill'] for variant in variants.values()]
                self.assertTrue(any(a[0][column]>base[column] for a in actions))
                self.assertTrue(all(a[0][:2]==base[:2] for a in actions))
                if slot=='skill' and number!=1138:
                    bonus='caster_ap_shield' if number==1093 else 'caster_hp_heal'
                    self.assertTrue(any(a[-1][0]==bonus for a in actions))

    def test_guest_released_on_exit_and_survives(self):
        for death in [False,True]:
            b,(t,a) = self.setup_match(1138,self.unit())
            b._apply_native_skill(t,b.b)
            if death:
                t['hp'] = 0
                b.death(t)
            else:
                b._reline(t, 1, forced=True)
            self.assertNotIn('carrier',b.state(a))
            self.assertNotIn('passenger',b.state(t))
            self.assertGreater(a['hp'],0)
            self.assertIn(a,b.opponents(b.b[0]))

    def test_carrier_in_live_turns_and_after_last_ally_dies(self):
        b,(t,guest) = self.setup_match(1138,self.unit(ap=40000))
        b.max_rounds = 2
        end_round = b.link_end_round107
        seen = []
        def observe():
            seen.append((b.state(t).get('carry_turns'),guest['hp'],guest['pos']==t['pos']))
            end_round()
        with patch.object(b,'link_end_round107',side_effect=observe):
            self.assertEqual(b.run()['rounds'],2)
        self.assertEqual(seen,[(2,guest['hp_max'],True),(1,guest['hp_max'],True)])
        self.assertNotIn('carrier',b.state(guest))
        guest['hp'] = 0
        b.death(guest)
        with patch.object(b,'ranged_hit',wraps=b.ranged_hit) as hit:
            b.run()
            self.assertGreater(hit.call_count,0)
            self.assertIs(hit.call_args.args[0],t)
            self.assertIs(hit.call_args.args[1],b.b[0])
        self.assertNotIn('passenger',b.state(t))

    def test_solo_carrier_attacks_and_other_forms_unchanged(self):
        b,(t,) = self.setup_match(1138)
        b._apply_native_skill(t,b.b)
        self.assertIsNotNone(b._buff(b.b[0],'silence'))
        self.assertEqual(self.unit(1138)['skill']['skills'][0][0],'silence')
        self.assertEqual(self.unit(1138,form='spec1')['skill']['skills'][0][0],'sunder_percent')


if __name__=='__main__':
    unittest.main()
