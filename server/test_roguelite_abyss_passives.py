import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from abyss_equip_passives import initialize, casting
from abyss_passive_cases import execute_case, input_units, case_config
from abyss_relics import main_effect
from battle_engine import ReferenceBattle, base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle

ROOT = Path(__file__).resolve().parents[1]


class PassiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.cfg=load_game_config(ROOT/'config/reconstruction/full-config.json')['cfg']

    def battle(self, kind=7, ancient=False, engine=SkillCompleteBattle):
        cfg = case_config(self.cfg)
        a,b = input_units(cfg,kind,ancient)
        battle = engine(a,b,config=cfg,seed=173)
        initialize(battle)
        return battle,battle.a[0],battle.b[0]

    def test_all_b_main_normal_ancient_have_independent_expected_outcomes(self):
        for ancient in (False,True):
            with self.subTest(ancient=ancient):
                cases = {k:execute_case(self.cfg,k,ancient) for k in (1,2,3,4,5,6,7,12,14,15,16,17,18,19)}
                final = lambda k:cases[k]['expected'][-1]['units']
                self.assertEqual(final(1)['owner']['shield'],1250 if ancient else 1000)
                self.assertEqual(final(2)['enemy']['hp'],675 if ancient else 700)
                self.assertEqual(final(3)['owner']['hp'],650 if ancient else 400)
                self.assertEqual(sum(e['event']=='full_recovery' for e in cases[3]['expected'][-1]['equipment_events']),1)
                first_revive = cases[4]['expected'][-2]['units']['owner']
                self.assertEqual(first_revive['hp'],625 if ancient else 500)
                self.assertEqual(first_revive['buffs'],[])
                self.assertEqual(final(4)['owner']['hp'],0)
                self.assertEqual(final(5)['enemy']['hp'],975 if ancient else 980)
                self.assertEqual(len(cases[6]['expected'][-1]['equipment_events']),3)
                self.assertEqual(final(6)['owner']['shield'],125 if ancient else 100)
                self.assertEqual(final(7)['owner']['hp'],562 if ancient else 550)
                self.assertEqual(final(12)['enemy']['hp'],960 if ancient else 975)
                self.assertEqual(final(12)['enemy']['shield'],0)
                self.assertEqual(final(14)['ally']['hp'],662 if ancient else 650)
                self.assertEqual(final(14)['ally']['shield'],162 if ancient else 150)
                self.assertEqual(final(15)['ally']['hp'],908 if ancient else 906)
                self.assertEqual(final(16)['ally']['ap'],107 if ancient else 106)
                self.assertEqual(final(17)['enemy']['hp'],782 if ancient else 785)
                self.assertEqual(final(18)['summon']['hp_max'],1437 if ancient else 1350)
                self.assertEqual(final(18)['summon']['ap'],143 if ancient else 135)
                self.assertEqual(final(19)['owner']['leader_preparation'],2)

    def test_initialization_idempotent_and_existing_skillb_kept(self):
        b,o,e=self.battle(16)
        before = o['ap'];o['skillB']={'skid':'existing','skills':[['nurse_healing',1]]}
        initialize(b)
        self.assertEqual(o['ap'],before)
        self.assertEqual(o['skillB']['skid'],'existing')
        o['leader']=False
        b,o,e=self.battle(15)
        e['equip_passives']=[main_effect(15)]
        self.assertNotIn('_equip_reduction',e)

    def test_strict_half_health_thresholds_and_one_time_recovery(self):
        b,o,e=self.battle(3)
        b._injured(o,500,1,source=e)
        self.assertEqual(o['hp'],500)
        b._injured(o,1,1,source=e)
        self.assertEqual(o['hp'],1000)
        b._injured(o,501,1,source=e)
        self.assertEqual(o['hp'],499)
        b,o,e=self.battle(3)
        b._injured(o,2000,1,source=e)
        self.assertEqual(o['hp'],0)

    def test_lifesteal_nurse_source_suppression_only_for_relic_healing(self):
        b,o,e=self.battle(7)
        o['skillB']={'skid':'nurse-test','skills':[['nurse_healing',.5,.5]]}
        o['hp']=500
        b._injured(e,100,1,source=o)
        self.assertEqual(o['hp'],525)
        self.assertFalse(any(v['kind']=='nurse_retribution' for v in (b.ability_events or [])))
        self.assertEqual(e['hp'],900)
        # A normal heal must still execute the actual nurse receive hook.
        b.ability_events=[]
        b._injured(o,100,4,source=o)
        self.assertTrue(any(v['kind']=='nurse_retribution' for v in b.ability_events))

    def test_shield_damage_overflow_and_reflect_recursion_cap(self):
        b,o,e=self.battle(12)
        b._add_buff(e,'shield',3,50)
        b._injured(e,100,1,source=o)
        self.assertEqual(e['hp'],925)
        b,o,e=self.battle(5)
        e['equip_passives']=[main_effect(5)]
        b._injured(o,100,1,source=e)
        self.assertEqual((o['hp'],e['hp']),(900,980))
        self.assertEqual(len(b.equip_events),1)

    def test_relic_inactive_in_abyss_even_if_channel_injected(self):
        cfg=case_config(self.cfg);a,b=input_units(cfg,1,True)
        a[0]['abyss_standardized']=True
        battle=SkillCompleteBattle(a,b,config=cfg);initialize(battle)
        self.assertEqual(battle._buff_value(battle.a[0],'shield'),0)

    def test_a_effects_use_small_skill_context_and_not_captain_or_basic(self):
        for kind,ratio,expected in ((8,1,140),(8,.5,100),(9,.49,160),(9,.5,100)):
            b,o,e=self.battle();o['equip_passives']=[]
            o['skill']={'abyss_relic_A':main_effect(kind)}
            e['hp']=int(e['hp_max']*ratio);before=e['hp']
            with casting(b,o,'skill'):b._injured(e,100,1,source=o)
            self.assertEqual(before-e['hp'],expected)
            before=e['hp']
            with casting(b,o,'leader_skill'):b._injured(e,100,1,source=o)
            self.assertEqual(before-e['hp'],100)

    def test_a_dot_is_two_ticks_without_native_poison_hp_term_and_cleanses(self):
        for kind in (10,11):
            b,o,e=self.battle();o['equip_passives']=[]
            o['skill']={'abyss_relic_A':main_effect(kind)}
            with casting(b,o,'skill'):
                b._injured(e,10,1,source=o)
                b._injured(e,10,1,source=o)
            self.assertEqual(len(e['_relic_dots']),1)
            before=e['hp']
            b._tick_buffs(e);b._tick_buffs(e);b._tick_buffs(e)
            # Poison has its existing +20% incoming damage interaction.
            self.assertEqual(before-e['hp'],96 if kind==11 else 80)
            self.assertFalse(e['_relic_dots'])
            with casting(b,o,'skill'):b._injured(e,1,1,source=o)
            b._remove_all_debuff(e)
            self.assertNotIn('_relic_dots',e)

    def test_a_true_conversion_before_defense_and_single_hit_rng(self):
        b,o,e=self.battle();o['equip_passives']=[]
        o['skill']={'abyss_relic_A':main_effect(20)}
        e['de_ph']=10
        with casting(b,o,'skill'):
            with b.context(o,'active'):
                b._native_damage(o,e,1,1)
        self.assertEqual(1000-e['hp'],70)  # (100*.6-10)+100*.4*.5
        self.assertEqual(b.rng.calls,2)

    def test_frost_probability_boundary_and_once_per_target_per_cast(self):
        for ancient,roll,expected in ((False,199999,True),(False,200000,False),
                                     (True,249999,True),(True,250000,False)):
            b,o,e=self.battle();o['equip_passives']=[]
            o['skill']={'abyss_relic_A':main_effect(13,ancient)}
            calls=[]
            def draw(bound):calls.append(bound);return roll
            b.rng.get_random=draw
            with casting(b,o,'skill'):
                b._injured(e,10,1,source=o);b._injured(e,10,1,source=o)
            self.assertEqual(bool(b._buff(e,'stun')),expected)
            self.assertEqual(calls,[1000000])

    def test_delayed_small_skill_preserves_relic_context(self):
        b,o,e=self.battle();o['equip_passives']=[]
        o['skill']={'abyss_relic_A':main_effect(8)}
        with casting(b,o,'skill'):
            b._injured(e,10,1,source=o)
            b._act_pending_area_strike(o,[e],[o],o['skill'],
                ['pending_area_strike',0,1,1,300,1,1,'fixture'],0,{'targets':{0:e}})
        b._resolve_pending_strike(o)
        self.assertEqual(1000-e['hp'],154)

    def test_lifesteal_counts_hp_lost_before_relic_revive(self):
        b,o,e=self.battle(7);o['hp']=500;e['equip_passives']=[main_effect(4)]
        b._injured(e,2000,1,source=o)
        self.assertEqual(e['hp'],500)
        self.assertEqual(o['hp'],750)

    def test_reference_engine_has_same_independent_passive_channel(self):
        b,o,e=self.battle(12,engine=ReferenceBattle)
        b._add_buff(e,'shield',3,150)
        b._injured(e,100,1,source=o)
        self.assertEqual(e['hp'],975)

    def test_new_a_relics_on_real_multi_hit_skills_in_both_engines(self):
        for engine in (ReferenceBattle,SkillCompleteBattle):
            for ancient in (False,True):
                for kind in (21,22,23,24):
                    with self.subTest(engine=engine.__name__,kind=kind,ancient=ancient):
                        battle,owner,enemy = self.battle(engine=engine)
                        owner['equip_passives'] = []
                        owner['skill'] = {'skid':'S_fixture_5','pl':[0,3,1000,0,1],
                                          'skills':[['damage',1,1],['damage',1,1]],
                                          'abyss_relic_A':main_effect(kind,ancient)}
                        rolls = []
                        def draw(bound):
                            if bound==1000000: rolls.append(bound)
                            return 0
                        battle.rng.get_random = draw
                        enemy['de_ph'] = 50 if kind==24 else 0
                        self.assertTrue(battle._apply_native_skill(owner,[enemy]))
                        if kind==24:
                            self.assertEqual(battle._get_de_ph(enemy),50)
                            self.assertEqual(enemy['hp'],860 if ancient else 868)
                        else:
                            status = {21:'sunder',22:'silence',23:'curse'}[kind]
                            entry = battle._buff(enemy,status)
                            self.assertIsNotNone(entry)
                            if kind==21: self.assertAlmostEqual(entry.value,.3/.7 if ancient else .24/.76)
                            if kind==22: self.assertEqual(entry.round,1)
                            if kind==23: self.assertEqual(len(entry.curse_layers),1)
                            battle._remove_buff(enemy,status)
                            battle._add_buff(enemy,'purify',1)
                            self.assertTrue(battle._apply_native_skill(owner,[enemy]))
                            self.assertIsNone(battle._buff(enemy,status))
                            self.assertIsNone(battle._buff(enemy,'purify'))
                        self.assertEqual(len(rolls),2 if kind in (22,23) else 0)

    def test_new_a_status_survives_pending_strike_without_a_second_roll(self):
        for engine in (ReferenceBattle,SkillCompleteBattle):
            battle,owner,enemy = self.battle(engine=engine)
            owner['equip_passives'] = []
            owner['skill'] = {'abyss_relic_A':main_effect(22)}
            draws = []
            def draw(bound):
                if bound==1000000: draws.append(bound)
                return 0
            battle.rng.get_random = draw
            with casting(battle,owner,'skill'):
                battle._injured(enemy,10,1,source=owner)
                battle._act_pending_area_strike(owner,[enemy],[owner],owner['skill'],
                    ['pending_area_strike',0,1,1,300,1,1,'fixture'],0,{'targets':{0:enemy}})
            battle._remove_buff(enemy,'silence')
            before = enemy['hp']
            battle._resolve_pending_strike(owner)
            self.assertLess(enemy['hp'],before)
            self.assertEqual(draws,[1000000])
            self.assertIsNone(battle._buff(enemy,'silence'))

    def test_crystal_burst_requires_a_direct_enemy_hit_and_ignores_attacker_affixes(self):
        for engine in (ReferenceBattle,SkillCompleteBattle):
            battle,owner,enemy = self.battle(32,engine=engine)
            owner['equip_passives'].append(main_effect(2))
            enemy['equip_passives'] = [main_effect(5),main_effect(34)]
            battle._add_buff(owner,'shield',2,100)
            battle._injured(owner,100,7,source=enemy,dot_kind='burn')
            self.assertEqual(enemy['hp'],1000)
            battle._add_buff(owner,'shield',2,100)
            battle._injured(owner,100,1,source=enemy)
            self.assertEqual(enemy['hp'],840)
            self.assertEqual(owner['hp'],1000)

    def test_derived_relic_damage_counts_towards_tour_output(self):
        battle, owner, enemy = self.battle(5)
        enemy['hp'] = 35
        battle._add_buff(enemy, 'shield', 2, 40)
        battle._injured(owner, 500, 1, source=enemy)
        self.assertEqual(enemy['hp'], 0)
        self.assertEqual(owner.get('_tour_output', 0), 75)

        battle, owner, enemy = self.battle(32)
        battle._add_buff(owner, 'shield', 2, 100)
        battle._add_buff(enemy, 'shield', 2, 250)
        battle._injured(owner, 100, 1, source=enemy)
        self.assertEqual(enemy['hp'], 1000)
        self.assertEqual(battle._buff_value(enemy, 'shield'), 90)
        self.assertEqual(owner.get('_tour_output', 0), 160)

    def test_derived_relic_hits_advance_graves_cooldown(self):
        for relic_id, expected_hp in ((5, 980), (32, 840)):
            with self.subTest(relic_id=relic_id):
                battle, wearer, graves = self.battle(relic_id)
                native = base_unit(battle._config, 'A_1053_6', team=2)
                graves.update(aid=native['aid'], skill=native['skill'], skillB=native['skillB'], _skill_cd=4)
                # This native guard must still be bypassed by relic white damage.
                battle.state(graves).update(next_graves_hits=2, alistar_guard104={'reduction': .8})
                if relic_id == 32:
                    battle._add_buff(wearer, 'shield', 2, 100)
                battle._injured(wearer, 100, 1, source=graves)
                self.assertEqual(graves['hp'], expected_hp)
                self.assertEqual(battle.state(graves)['next_graves_hits'], 0)
                self.assertEqual(graves['_skill_cd'], 3)

    def test_ironwall_reduces_guaranteed_critical_damage(self):
        for guaranteed_crit in (False, True):
            with self.subTest(guaranteed_crit=guaranteed_crit):
                battle, owner, enemy = self.battle(34)
                with battle.context(enemy, 'active') as ctx:
                    ctx['six_force_crit'] = guaranteed_crit
                    with patch.object(battle, '_roll_attack', return_value=2) as roll:
                        battle._native_damage(enemy, owner, 1, 1, raw_override=600)
                    self.assertEqual(roll.call_args.kwargs['force_crit'], guaranteed_crit)
                self.assertEqual(owner['hp'], 160)

    def test_overheal_shield_counts_source_less_self_heals(self):
        for engine in (ReferenceBattle, SkillCompleteBattle):
            with self.subTest(engine=engine.__name__):
                battle, owner, _ = self.battle(30, engine=engine)
                battle._act_heal_ap(owner, battle.b, battle.a, {}, ['heal_ap', .5], 0, {})
                self.assertEqual(owner['hp'], owner['hp_max'])
                self.assertEqual(battle._buff_value(owner, 'shield'), 60)

    def test_new_damage_affixes_with_hand_calculated_results(self):
        cases = ((25,128,135),(26,140,150),(28,124,130),(31,124,130),
                 (33,120,125),(34,420,400),(35,120,125),(40,140,150))
        for engine in (ReferenceBattle,SkillCompleteBattle):
            for kind,normal,ancient in cases:
                for quality,expected in ((False,normal),(True,ancient)):
                    with self.subTest(engine=engine.__name__,kind=kind,ancient=quality):
                        battle,owner,enemy = self.battle(kind,quality,engine)
                        source,target = owner,enemy
                        if kind==25: battle.a[1]['line'] = 1
                        if kind==26: battle.round_index = 7
                        if kind==31: battle._add_buff(owner,'shield',2,50)
                        if kind==34: source,target = enemy,owner
                        if kind==35: owner['hp'] = 490
                        if kind==40: owner['_equip_ally_deaths'] = 4
                        before = target['hp']
                        with casting(battle,source,'skill'):
                            battle._injured(target,500 if kind==34 else 100,1,source=source,is_crit=kind==33)
                        self.assertEqual(before-target['hp'],expected)

    def test_new_entry_heal_and_event_affixes_with_hand_calculated_results(self):
        for engine in (ReferenceBattle,SkillCompleteBattle):
            for ancient in (False,True):
                with self.subTest(engine=engine.__name__,ancient=ancient):
                    b,o,e = self.battle(29,ancient,engine)
                    self.assertEqual(b._buff_value(o,'purify'),2)
                    self.assertEqual(b._buff_value(o,'shield'),250 if ancient else 200)
                    b,o,e = self.battle(30,ancient,engine)
                    b._injured(b.a[1],1000,4,source=o)
                    self.assertEqual(b._buff_value(b.a[1],'shield'),500 if ancient else 400)
                    b,o,e = self.battle(32,ancient,engine)
                    for _ in range(2):
                        b._add_buff(o,'shield',2,100)
                        b._injured(o,100,1,source=e)
                    self.assertEqual(e['hp'],800 if ancient else 840)
                    b,o,e = self.battle(36,ancient,engine)
                    o['hp'] = 500
                    b._tick_buffs(o)
                    self.assertEqual(o['hp'],575 if ancient else 560)
                    b,o,e = self.battle(37,ancient,engine)
                    self.assertEqual((b.a[1]['hp'],b.a[1]['hp_max']),
                                     (550,1100) if ancient else (540,1080))
                    a, enemies = input_units(case_config(self.cfg),38,ancient)
                    a[1]['new_4attrs'].update(hit=100,crit=200)
                    b = engine(a,enemies,config=case_config(self.cfg))
                    initialize(b)
                    self.assertEqual((b.a[1]['new_4attrs']['hit'],b.a[1]['new_4attrs']['crit']),
                                     (114,229) if ancient else (112,224))
                    b,o,e = self.battle(39,ancient,engine)
                    b.a[1]['hp'] = 100
                    b._injured(o,2000,1,source=e)
                    self.assertEqual(b.a[1]['hp'],400 if ancient else 340)
                    self.assertEqual(b._buff_value(b.a[1],'purify'),1)
                    b,o,e = self.battle(27,ancient,engine)
                    o['skill'] = {'skid':'S_fixture_5','pl':[4,3,1000,0,1],'skills':[['damage',10,1]]}
                    o['_skill_cd'],o['hp'],e['hp'] = -1,500,50
                    self.assertTrue(b._use_skill_slot(o,[e],'skill','_skill_cd'))
                    self.assertEqual(o['_skill_cd'],2)
                    self.assertEqual(o['hp'],750 if ancient else 700)
                    b,o,e = self.battle(40,ancient,engine)
                    b._injured(b.a[1],2000,1,source=e)
                    self.assertEqual(o['_equip_ally_deaths'],1)

    def test_exported_b_cases_replay_identical_step_states(self):
        directory=ROOT/'docs/roguelite-abyss-equip-passive-cases'
        files=list(directory.glob('*.json'))
        self.assertEqual(len(files),59)
        for path in files:
            case=json.loads(path.read_text('utf-8'))
            actual=execute_case(self.cfg,case['kind'],case['ancient'],case)
            self.assertEqual(actual['expected'],case['expected'],path.name)


if __name__=='__main__':unittest.main()
