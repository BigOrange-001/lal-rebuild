from pathlib import Path
import unittest
from unittest.mock import patch

from battle_engine import base_unit
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from winter_skin_battle_106 import melodies


class WinterSkinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_game_config(Path(__file__).resolve().parents[1]/'config/reconstruction/full-config.json')['cfg']

    def battle(self, family):
        def unit(number, lane, team):
            return base_unit(self.cfg, f'A_{number}_6', 50, 10, lane, .5, True, team)
        return SkillCompleteBattle([unit(family,0,1),unit(1001,0,1),unit(1002,1,1)],
                                   [unit(1004,0,2),unit(1005,0,2),unit(1006,1,2)], config=self.cfg)

    def test_siphon_interrupt_and_overflow(self):
        b = self.battle(1218)
        owner, ally, other = b.a
        self.assertEqual(b._get_speed(owner), 0)
        owner['_skill_cd'] = -1
        self.assertTrue(b._use_skill_slot(owner, b.b, 'skill', '_skill_cd'))
        self.assertEqual(owner['_skill_cd'], -1)
        b._add_buff(owner,'silence',1)
        with patch.object(b, '_native_damage', wraps=b._native_damage) as damage:
            b._emit_mod_event(owner,'turn_end',owner,owner)
            self.assertEqual([id(c.args[1]) for c in damage.call_args_list], list(map(id,b.b)))
        b._add_buff(owner,'stun',1)
        self.assertFalse(b.state(owner).get('fiddle_drain'))
        self.assertEqual(owner['_skill_cd'],1)
        ally['hp'] -= 100
        b._emit_mod_event(owner,'healed',owner,owner,0,80)
        self.assertEqual(ally['hp'],ally['hp_max']-60)
        ally['hp'] = ally['hp_max']
        old = b._purify_layers(ally)
        b._emit_mod_event(owner,'healed',owner,owner,0,80)
        self.assertEqual(b._purify_layers(ally),old+1)
        self.assertEqual(b._purify_layers(other),0)

    def test_ghost_resolves_exact_half_as_low(self):
        b=self.battle(1218)
        owner=b.a[0]
        above, equal, below=b.b
        for unit, hp in zip(b.b,(501,500,499)):
            unit.update(hp=hp,hp_max=1000)
            b._add_buff(unit,'shield',2,100,source=unit)
        b._add_buff(owner,'silence',2)
        b._apply_native_skill(owner,b.b,'leader_skill')
        b._add_buff(owner,'stun',2)
        self.assertFalse(b._buff(owner,'silence') or b._buff(owner,'stun'))
        with patch.object(b,'_native_damage') as hit:
            b._emit_mod_event(owner,'turn_start',owner,owner)
        self.assertEqual([id(c.args[1]) for c in hit.call_args_list],[id(equal),id(below)])
        self.assertTrue(b._buff(above,'curse'))
        self.assertFalse(b._buff(above,'shield'))
        self.assertTrue(all(b._buff(u,'silence').round==2 for u in (equal,below)))

    def test_dj_unlocks_in_order_and_finale(self):
        b=self.battle(1228)
        dj, ally, other=b.a
        dj['new_4attrs'].update(hit=400,crit=400,tough=300,flee=200)
        self.assertEqual(list(melodies(b,dj)),['hit'])
        self.assertEqual(b._get_hit(ally)-ally['new_4attrs']['hit'],200)
        self.assertEqual(b._get_hit(other)-other['new_4attrs']['hit'],0)
        for i in range(3):
            b._apply_native_skill(dj,b.b,'leader_skill')
        self.assertEqual(list(melodies(b,dj)),['hit','crit','tough','flee'])
        other['hp']=1
        b._apply_native_skill(dj,b.b)
        self.assertGreater(other['hp'],1)
        self.assertTrue(b._buff(other,'bless'))
        self.assertEqual(b._purify_layers(other),3)
        self.assertTrue(ally.get('_dj_dodge'))
        self.assertFalse(other.get('_dj_dodge'))
        self.assertTrue(any(b.state(u).get('dj_crit')==2 for u in (dj,ally)))
        with patch.object(b,'_native_damage') as hit:
            b._apply_native_skill(dj,b.b,'leader_skill')
        self.assertEqual(len(hit.call_args_list),3)
        self.assertTrue(all(b._buff(u,'stun').round==2 for u in b.b))
        dj['hp']=0
        self.assertEqual(b._get_hit(ally),ally['new_4attrs']['hit'])

    def test_all_star_dj_starts_with_two_melodies_and_reaches_finale_one_cast_earlier(self):
        from bonds_104 import active_bonds, skill_ids
        b = self.battle(1228)
        dj, ally, other = b.a
        active = active_bonds(self.cfg, dj['aid'], [dj['aid'], 'A_1213_6', 'A_1207_6'])
        dj['bonds_104'] = [bond['id'] for bond in active]
        self.assertEqual(dj['bonds_104'], ['b087'])
        benefit = active[0]['benefits']['A_1228']
        self.assertEqual(set(benefit), {'mechanics', 'info'})
        self.assertIn('第二高', benefit['info'])
        self.assertEqual(skill_ids(self.cfg, dj['aid'], active), {})
        dj['new_4attrs'].update(hit=400, crit=400, tough=300, flee=500)
        self.assertEqual(list(melodies(b,dj)), ['flee', 'hit'])
        self.assertEqual(b._get_hit(ally)-ally['new_4attrs']['hit'], 200)
        self.assertEqual(b._get_flee(ally)-ally['new_4attrs']['flee'], 250)
        self.assertEqual(b._get_flee(other)-other['new_4attrs']['flee'], 0)
        other['hp'] = 1
        self.assertTrue(b._apply_native_skill(dj, b.b))
        self.assertTrue(ally.get('_dj_dodge'))
        self.assertGreater(other['hp'], 1)
        with patch.object(b, '_native_damage') as hit:
            for count in (3,4):
                self.assertTrue(b._apply_native_skill(dj,b.b,'leader_skill'))
                self.assertEqual(len(melodies(b,dj)), count)
                hit.assert_not_called()
            self.assertTrue(b._apply_native_skill(dj,b.b,'leader_skill'))
            self.assertEqual(hit.call_count, len(b.b))

    def test_annie_shields_bear_on_summon_and_recast(self):
        b=self.battle(1221)
        owner=b.a[0]
        for _ in range(2):
            b._apply_native_skill(owner,b.b,'leader_skill')
            bear=b.state(owner)['tibbers']
            for unit in (owner,bear):
                shield=b._buff(unit,'shield')
                self.assertEqual(shield.round,3)
                self.assertGreater(shield.value,0)
            self.assertEqual(sum(u is bear for u in b.a),1)

    def test_annie_firecrackers_and_pet_command_work_without_passive(self):
        for rarity in (5, 6):
            owner = base_unit(self.cfg, f'A_1221_{rarity}', 50, 10, leader=True)
            foes = [base_unit(self.cfg, 'A_1001_2', 50, team=2) for _ in range(2)]
            for unit in foes:
                unit.update(hp=500000, hp_max=500000)
            b = SkillCompleteBattle([owner], foes, config=self.cfg)
            owner = b.a[0]
            b.rng.get_random = lambda *args: 99
            self.assertTrue(b._apply_native_skill(owner, b.b, 'leader_skill'))
            bear = b.state(owner)['tibbers']
            before = [u['hp'] for u in b.b]
            self.assertTrue(b._apply_native_skill(owner, b.b, 'skill'))
            self.assertTrue(all(u['hp'] < hp for u, hp in zip(b.b, before)))
            self.assertIs(b.state(bear)['tibbers_command'], owner)
            b._basic_attack(bear, bear['_ability_focus'])
            self.assertNotIn('tibbers_command', b.state(bear))

    def test_white_opening_requires_ready_normal_and_a_cursed_enemy_in_lane(self):
        b=self.battle(1227)
        owner=b.a[0]
        front,target,remote=b.b
        for u,hp in zip(b.b,(800000,400000,1)):
            u.update(hp=hp,hp_max=1000000)
        owner['_skill_cd_b']=-1
        b.add_purify_charges(owner,1)
        self.assertFalse(b._use_turn_start_passive(owner,b.b))
        b._add_buff(target,'curse',2,source=owner)
        owner['_skill_cd']=1
        self.assertFalse(b._use_turn_start_passive(owner,b.b))
        owner['_skill_cd']=-1
        self.assertTrue(b._use_turn_start_passive(owner,b.b))
        self.assertLess(target['hp'],400000)
        self.assertEqual(front['hp'],800000)
        self.assertEqual(remote['hp'],1)

    def test_critical_blessing_counts_casts_and_attacks(self):
        b=self.battle(1228)
        dj=b.a[0]
        dj['new_4attrs']['crit']=1000
        dj['ap']=max(u['ap'] for u in b.a)*4
        b._apply_native_skill(dj,b.b)
        self.assertEqual(b.state(dj)['dj_crit'],2)
        b._apply_native_skill(dj,b.b,'leader_skill')
        self.assertEqual(b.state(dj)['dj_crit'],1)
        with patch.object(b,'_roll_attack',wraps=b._roll_attack) as rolls:
            b._basic_attack(dj,b.b[0])
        self.assertTrue(rolls.call_args_list[0].kwargs['force_crit'])
        self.assertEqual(b.state(dj)['dj_crit'],0)

    def test_dodge_is_an_additive_single_use_bonus(self):
        b=self.battle(1228)
        dj=b.a[0]
        dj['new_4attrs']['flee']=900
        b._apply_native_skill(dj,b.b)
        with patch('battle_engine.miss_chance',return_value=5), patch('battle_engine.roll_percent',return_value=False) as roll:
            b._roll_attack(b.b[0],dj,no_crit=True)
            b._roll_attack(b.b[0],dj,no_crit=True)
        self.assertEqual([c.args[1] for c in roll.call_args_list],[20,5])

    def test_tour_transfers_only_heroes_and_leaves_skillless_images(self):
        b=self.battle(1207)
        owner, ally, other=b.a
        pet=b._spawn_summon(owner,owner['aid'],.5,4)
        target=b.b[2]
        owner['hp']=100
        b._add_buff(owner,'bless',1)
        b._injured(owner,1000,3,source=target)
        self.assertGreater(owner['hp'],100)
        self.assertEqual(target['_tour_output'],100)
        with patch('winter_skin_battle_106.lane_focus') as focus:
            self.assertTrue(b._apply_native_skill(owner,b.b,'leader_skill'))
            self.assertIs(focus.call_args.args[2],target)
        self.assertEqual([u['line'] for u in (owner,ally,other,pet)], [1,1,1,0])
        images=b.a[4:]
        self.assertEqual(len(images),2)
        self.assertTrue(all(u['line']==0 and not u['skill'] and not u['skillB'] and not u['leader_skill']
                            and b._buff(u,'summon').round==2 for u in images))

    def test_idol_focus_ignores_range_and_restores_lane(self):
        from winter_skin_battle_106 import lane_focus
        b=self.battle(1207)
        owner,ally,other=b.a
        target=b.b[0]
        owner['pos']=ally['pos']=3000
        target['pos']=0
        for u in b.a:
            u['hp']-=1000
        before=[u['hp'] for u in b.a]
        def hit(unit,victim,ratio,kind):
            self.assertIs(unit,owner)
            self.assertEqual((ratio,kind),(1.75,2))
            victim['hp']-=100
        with patch.object(b,'_native_damage',side_effect=hit) as calls:
            lane_focus(b,owner,target)
        self.assertEqual(calls.call_count,2)
        self.assertEqual([u['hp']-v for u,v in zip(b.a,before)],[132,132,0])

    def test_hunter_clone_and_wall_hits(self):
        b=self.battle(1223)
        owner=b.a[0]
        self.assertTrue(b._apply_native_skill(owner,b.b,'leader_skill'))
        clone=b.a[-1]
        self.assertEqual(clone['line'],1)
        self.assertEqual(clone['skillB']['skills'][0][1],'dec_hunter_p')
        self.assertEqual(clone['skill']['skills'][0][1],'dec_hunter_n')
        self.assertFalse(clone['leader_skill'])
        self.assertEqual(b._buff(clone,'summon').round,4)
        target=b.b[2]
        target.update(pos=150,hp=1000000,hp_max=1000000)
        clone['pos']=1000
        with patch.object(b,'_roll_attack',return_value=1), patch.object(b,'_native_damage',wraps=b._native_damage) as hit:
            b._apply_native_skill(clone,b.b,'skill')
        self.assertEqual([c.args[3] for c in hit.call_args_list],[3,1]*3)
        self.assertEqual(target['pos'],0)
        self.assertTrue(b._buff(target,'stun'))

    def test_santa_assist_on_summon_but_not_expiration(self):
        b=self.battle(1217)
        owner,ally=b.a[:2]
        def summon():
            return b._spawn_summon(b.b[0],b.b[0]['aid'],.5,2)
        victim=summon()
        b._injured(victim,20,3,source=owner)
        b._injured(victim,10**9,3,source=ally)
        self.assertEqual(b.state(owner)['santa_kills'],1)
        victim=summon()
        b._injured(victim,20,3,source=owner)
        b._emit_mod_event(victim,'death',None,victim)
        self.assertEqual(b.state(owner)['santa_kills'],1)
        with patch.object(b,'hit',return_value=True) as hits:
            b._apply_native_skill(owner,b.b)
        self.assertEqual(hits.call_count,2)
        action=owner['skill']['skills'][1]
        for _ in range(8):
            b._add_manual_battle_stack(owner,*action[1:4])
        self.assertGreater(b._get_manual_battle_stack(owner,'attack'),action[2]*5)

    def test_idol_sunder_lasts_one_turn_and_dispels_only_two(self):
        b=self.battle(1207)
        owner=b.a[0]
        target=b.b[0]
        target.update(pos=2000,hp=10**8,hp_max=10**8)
        for key in ('strong','armor','hitup'):
            b._add_buff(target,key,3,.2,source=target)
        with patch('winter_skin_battle_106.lane_focus') as focus:
            self.assertTrue(b._apply_native_skill(owner,b.b))
            self.assertIs(focus.call_args.args[2],target)
        self.assertEqual(sum(bool(b._buff(target,k)) for k in ('strong','armor','hitup')),1)
        self.assertEqual((b._buff(target,'sunder').value,b._buff(target,'sunder').round),(1,1))
        self.assertEqual(b._get_de_ph(target),int(b._get_de_ph(target,ignore_sunder=True)*.5))

    def test_five_star_inherited_active_skills_resolve(self):
        for family in (1218,1137):
            owner=base_unit(self.cfg,f'A_{family}_5',50,10,0,.5,True,1)
            if family==1137:
                from native_skill_snapshot import _native_skill_snapshot
                variant=self.cfg['system_simple']['bond_skill_variants_104']['A_1137_5']['b055']
                owner['leader_skill']=_native_skill_snapshot(self.cfg,variant['leader_skill'],1)
            enemy=base_unit(self.cfg,'A_1001_6',50,10,0,.5,True,2)
            b=SkillCompleteBattle([owner],[enemy],config=self.cfg)
            owner,enemy=b.a[0],b.b[0]
            owner['new_4attrs']['hit']=100000
            if family==1218:
                self.assertTrue(b._apply_native_skill(owner,b.b))
                before=enemy['hp']
                b._emit_mod_event(owner,'turn_end',owner,owner)
                self.assertLess(enemy['hp'],before)
                self.assertTrue(b._apply_native_skill(owner,b.b,'leader_skill'))
                b._emit_mod_event(owner,'turn_start',owner,owner)
                self.assertFalse(b.state(owner).get('fiddle_ghost'))
            else:
                enemy['hp']=1
                self.assertTrue(b._apply_native_skill(owner,b.b,'leader_skill'))
                self.assertEqual(len(b.a),2)
                self.assertEqual(b.a[-1]['hp_max'],int(enemy['_dec_entry']['hp_max']*1.5))

    def test_focus_command_preserves_front_target(self):
        from winter_skin_battle_106 import lane_focus
        b=self.battle(1206)
        owner=b.a[0]
        front,rear=b.b[:2]
        front['pos'],rear['pos']=1600,800
        self.assertIs(b._autonomous_target(owner,front),rear)
        with patch.object(b,'_native_damage',wraps=b._native_damage) as hit:
            lane_focus(b,owner,front)
        self.assertIs(next(call.args[1] for call in hit.call_args_list if call.args[0] is owner),front)
