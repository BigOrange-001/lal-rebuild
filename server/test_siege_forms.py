"""Runtime regressions for both branches of the three engineering kits."""
from pathlib import Path
import unittest

from battle_engine import base_unit
from battle_forms import form_snapshot
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
import siege_battle


class SiegeFormsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json')['cfg']

    def hero(self, number, team=1, lane=0, spec=0):
        return base_unit(self.cfg, f'A_{number}_6', 60, 10, lane, .5, True, team,
                         overrides={'battle_form': f'spec{spec}' if spec else 'balanced'})

    def battle(self, number, spec=2, *, extra=None, enemies=None):
        b = SkillCompleteBattle([self.hero(number, spec=spec), *(extra or [])],
                                enemies or [self.hero(1001,2), self.hero(1004,2)], config=self.cfg)
        for i, foe in enumerate(b.b):
            foe.update(hp_max=10000000, hp=10000000, pos=1250-100*i, de_ph=0, de_ma=0, ap=1000*(i+1))
            foe['new_4attrs']['flee']=0
        b.a[0]['pos']=1500
        return b, b.a[0]

    def test_engineering_form_ownership_and_growth(self):
        b, h = self.battle(1014, 1)
        first = b.a[1]
        self.assertEqual(1, first['_siege_grade'])
        self.assertTrue(b._apply_native_skill(h,b.b))
        self.assertEqual(len(b.a), 3)
        self.assertEqual(first['hp'], b.a[2]['hp'])
        for grades in [(2,1), (2,2), (3,2), (3,3)]:
            self.assertTrue(b._apply_native_skill(h,b.b))
            self.assertEqual(tuple(t['_siege_grade'] for t in b.a[1:]), grades)
        before = [t['hp'] for t in b.b]
        b._apply_native_skill(h,b.b)
        self.assertEqual([t['_siege_shots'] for t in b.a[1:]], [1,1])
        self.assertTrue(all(t['hp'] < amount for t,amount in zip(b.b,before)))
        first['hp']=0
        b._apply_native_skill(h,b.b)
        self.assertEqual([t['_siege_grade'] for t in b.a[1:] if t['hp']>0], [3,1])

    def test_boost_preserves_levels_and_victory_moves_the_same_turret(self):
        b,h=self.battle(1014,1,extra=[self.hero(1021,lane=1)], enemies=[self.hero(1001,2),self.hero(1004,2,1)])
        tower=b.a[2]
        b._apply_native_skill(h,b.b,'leader_skill')
        self.assertEqual(tower['_siege_boost'],2)
        self.assertEqual(len(b.a),4)
        tower['hp'] -= 17
        hp=tower['hp']
        self.assertFalse(b._reline(tower,1,forced=True))
        b.b[0]['hp']=0
        siege_battle.end_action(b)
        self.assertEqual((tower['line'],tower['hp'],tower['_siege_grade'],tower['_siege_boost']),(1,hp,1,2))
        self.assertIs(b.a[2],tower)
        for _ in range(2):
            b._run_unit_turn(tower,{1:b.a,2:b.b},1)
        self.assertEqual((tower['_siege_grade'],tower['_siege_boost']), (1,0))
        self.assertEqual(tower['_siege_shots'],4)

    def test_team_two_victory_transfers_before_next_actor_and_skips_closed_lane(self):
        opponents = [self.hero(1001, lane=i) for i in range(3)]
        engineer = self.hero(1014, 2, 1, 1)
        b = SkillCompleteBattle(opponents, [engineer, self.hero(1004, 2, 0), self.hero(1004, 2, 2)],
                                config=self.cfg)
        tower = b.b[-1]
        tower.update(_siege_grade=3, _siege_shots=5)
        b.a[1]['hp'] = 0
        # The engineer and his tower have not taken a turn.
        b._run_unit_turn(b.b[2], {1: b.a, 2: b.b}, 2)
        self.assertEqual((tower['line'], tower['pos']), (0, 0))
        self.assertEqual((tower['_siege_grade'], tower['_siege_shots']), (3, 5))
        b._kaisa_closed_lanes.add(1)
        b.a[0]['hp'] = 0
        self.assertFalse(b._reline(tower, 1, forced=True))
        siege_battle.end_action(b)
        self.assertEqual(tower['line'], 2)

    def test_borrowed_bomb_belongs_to_caster_without_conferring_the_passive(self):
        b, caster = self.battle(1001, 0)
        spell = self.hero(1125, spec=2)['skill']
        with b._extra_slot(caster, 'skill', spell, 'spec2'):
            b._apply_native_skill(caster, b.b)
            bomb = b.a[-1]
            self.assertIs(bomb['_siege_bomb'], caster)
            pet = b._spawn_summon(caster, 'A_2001_4', .5, 1)
            pet.update(pos=1300, hp=0)
            before = b.b[0]['hp']
            b.death(pet)
            self.assertEqual(b.b[0]['hp'], before)
        bomb['hp'] = 0
        b.death(bomb)
        self.assertLess(b.b[0]['hp'], before)

    def test_ziggs_death_and_natural_expiry_exactly_once(self):
        b,h=self.battle(1125)
        b._apply_native_skill(h,b.b)
        bomb=b.a[-1]
        self.assertIn('_siege_due',bomb)
        before=b.b[0]['hp']
        b._run_unit_turn(bomb,{1:b.a,2:b.b},1)
        self.assertEqual(b.b[0]['hp'],before)
        b.round_index+=1
        b._run_unit_turn(bomb,{1:b.a,2:b.b},1)
        self.assertEqual(bomb['hp'],0)
        self.assertLess(b.b[0]['hp'],before)
        self.assertIn('batch_ziggs_wound',b.state(b.b[0]))
        after=b.b[0]['hp']
        b.death(bomb)
        self.assertEqual(b.b[0]['hp'],after)
        # Ordinary summons use the same callback, including natural expiry.
        for expiry in (True, False):
            pet=b._spawn_summon(h,'A_2001_4',.5,1,action_type=3)
            pet['pos']=1300
            before=b.b[0]['hp']
            if expiry:
                b._buff(pet,'summon').round=0
                b._run_unit_turn(pet,{1:b.a,2:b.b},1)
            else:
                b._injured(pet,pet['hp']*10,3,source=b.b[0])
            self.assertLess(b.b[0]['hp'],before)

    def test_ziggs_captain_other_lane_does_not_consume_pets(self):
        b,h=self.battle(1125,extra=[self.hero(1021,lane=1)], enemies=[self.hero(1001,2),self.hero(1004,2,1)])
        remote=b._spawn_summon(b.a[1],'A_2001_4',.5,2)
        remote['pos']=1250
        b._apply_native_skill(h,b.b,'leader_skill')
        self.assertLess(b.b[1]['hp'],b.b[0]['hp'])
        self.assertEqual(remote['hp'],remote['hp_max'])
        self.assertEqual(b._buff(remote,'summon').round,2)
        hp=b.b[1]['hp']
        remote['hp']=0
        b.death(remote)
        self.assertEqual(b.b[1]['hp'],hp)

    def test_orianna_hostile_actions_and_target_loss(self):
        b,h=self.battle(1071)
        front,back=b.b
        b._apply_native_skill(h,b.b)
        self.assertIs(b.state(h)['siege_host'],back)
        self.assertTrue(b._buff(back,'sunder'))
        before=back['hp']
        b._basic_attack(front,h)
        self.assertEqual(back['hp'],before)
        b._basic_attack(back,h)
        self.assertLess(back['hp'],before)
        b._apply_native_skill(h,b.b,'leader_skill')
        self.assertEqual(front['pos'],back['pos'])
        self.assertTrue(b._buff(front,'stun'))
        before=front['hp']
        b._basic_attack(back,h)
        self.assertLess(front['hp'],before)
        back['hp']=0
        b._basic_attack(front,h)
        self.assertIs(b.state(h)['siege_host'],front)

    def test_rank_and_equipment_variants_use_the_same_form(self):
        for family,spec,field in ((1014,1,4),(1071,2,4),(1125,2,5)):
            aid=f'A_{family}_6'
            hero=self.cfg['avatar'][aid]
            form=hero['battleForms'][spec]
            for slot in (10,11):
                sid=hero['pl'][slot]
                rates=self.cfg['system_simple']['equipment_skill_variants_104'][aid][sid]
                base=form_snapshot(self.cfg,form,sid,10)['skills'][0]
                self.assertTrue(base[1].startswith('siege_'))
                index=field if slot==10 else 4
                equipped=[form_snapshot(self.cfg,form,v,10)['skills'][0] for v in rates.values()]
                effect = next(row for row in self.cfg['system_simple']['equipment_bonds_104'][aid]
                              if row['slot'] == ('normal' if slot == 10 else 'captain'))
                private = form['skillOverrides'][sid]
                desc = effect['reworks'][private['name']]['info']
                self.assertIn(private['name'], desc)
                self.assertIn(f"{effect['strength']:.2%}", desc)
                self.assertTrue(equipped)
                for action in equipped:
                    self.assertEqual(action[:index], base[:index])
                    self.assertEqual(action[index + 1:], base[index + 1:])
                    self.assertAlmostEqual(action[index], base[index] * (1 + effect['strength']))
            self.assertNotEqual(hero['battleForms'][3-spec]['name'],form['name'])
