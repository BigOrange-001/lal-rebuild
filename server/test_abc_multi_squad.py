"""ABC assignment and mainline multi-wave regression tests."""
import copy
import random
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from abyss_relics import mutate_relic, new_relic
from battle_engine import serialize_player_team, serialize_stage_team, validate_team_lane_coverage
from campaign_expansion_106 import HP_LIMIT, MINIONS, POOL
from campaign_workbook_overlay import _power
from gameplay_combat import GameplayCombat
from gameplay_roster import GameplayRosterEquipment
from gateway import load_game_config
from player_store import GameplayFault, PlayerStore
from power_balance_104 import normalize_team_power
from squad_roster import equipment_rows, normalize_equipment, normalize_team


class ABCMultiSquadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_game_config(Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json')

    def setUp(self):
        self.db = sqlite3.connect(':memory:', check_same_thread=False)
        self.addCleanup(self.db.close)
        self.store = PlayerStore(self.db, self.config)
        self.uid = self.store.login('abc-campaign-player')['uid']
        self.roster = GameplayRosterEquipment(self.store, self.config)
        self.combat = GameplayCombat(self.store, self.config)
        self.ids = list(POOL[:9])
        self.teams = [self.ids[i:i+3] + [None] * 3 for i in range(0, 9, 3)]
        self.edit(lambda p: p.update(cid='M_060_5', hid='M_060_5',
                                     team=copy.deepcopy(self.teams),
                                     avatars={aid: {'aid': aid, 'lv': 1} for aid in self.ids}))

    def edit(self, apply):
        def mutate(p):
            apply(p)
            return p, {}
        self.store.atomic_update(self.uid, mutate)

    def profile(self):
        return self.store.profile_raw(self.uid)

    def start(self, cid, **params):
        return self.combat.dispatch(self.uid, 'user.pk_combat', {'cid': cid, **params})

    def settle(self, fight, index, stars, **params):
        return self.combat.dispatch(self.uid, 'user.pve_finish', {
            'cid': fight['cid'], 'diff': fight['diff'], 'fight_id': fight['fight_id'],
            'wave_index': index, 'sign': 1 if stars else 2, 'combat_star': stars, **params})

    def test_legacy_migration_prioritizes_active_and_preserves_inventory_and_progress(self):
        p = self.profile()
        dup = self.ids[0] + '|2'
        p['avatars'][dup] = dict(p['avatars'][self.ids[0]])
        p['attrs']['team_num'] = 1
        p['team'][1][0] = dup
        p.pop('squad_equips')
        p['as_equips'] = [['gear', None, None, None, None, None, 'relic']]
        avatars = copy.deepcopy(p['avatars'])
        scores = copy.deepcopy(p['combat_score'])
        normalize_equipment(p)
        normalize_team(p, self.config)
        self.assertEqual(p['team'][0][0], self.ids[1])
        self.assertEqual(p['team'][1][0], dup)
        self.assertEqual(p['squad_equips'][1][0][::6], ['gear','relic'])
        self.assertFalse(any(item for row in p['squad_equips'][0] for item in row))
        self.assertEqual(p['avatars'], avatars)
        self.assertEqual(p['combat_score'], scores)
        once = copy.deepcopy(p)
        normalize_equipment(p)
        normalize_team(p, self.config)
        self.assertEqual(p, once)

    def test_cross_squad_swap_captain_refill_and_family_rejection(self):
        draft = copy.deepcopy(self.teams)
        draft[0][0] = self.ids[3]
        answer = self.roster.dispatch(self.uid, 'user.fix_team', {'team': draft, 'team_num': 0})
        self.assertEqual(answer['team'][0][0], self.ids[3])
        self.assertEqual(answer['team'][1][0], self.ids[0])
        draft = copy.deepcopy(answer['team'])
        draft[0][3] = self.ids[6]
        answer = self.roster.dispatch(self.uid, 'user.fix_team', {'team': draft, 'team_num': 0})
        self.assertEqual(answer['team'][2][0], self.ids[7])
        dup = self.ids[3] + '|2'
        self.edit(lambda p: p['avatars'].update({dup: {'aid': self.ids[3]}}))
        draft = copy.deepcopy(answer['team'])
        draft[2][3] = dup
        with self.assertRaisesRegex(GameplayFault, '同一英雄家族'):
            self.roster.dispatch(self.uid, 'user.fix_team', {'team': draft, 'team_num': 0})

    def test_gear_relic_access_and_atomic_transfer(self):
        gear = 'eq0'
        self.edit(lambda p: p['my_equips'].update({gear: {'eid':'E_1001_3','lv':30}}))
        data = equipment_rows([[gear]])
        self.roster.dispatch(self.uid,'user.equip_dress',{'data':data,'squad_index':1})
        p = self.profile()
        hero = self.ids[3]
        before = self.roster.battle_attributes(p, hero)
        without = copy.deepcopy(p)
        without['squad_equips'][1][0][0] = None
        self.assertGreater(before['ap'], self.roster.battle_attributes(without, hero)['ap'])
        snapshots = serialize_player_team(self.config['cfg'],p,1,[[hero,0,.3]],self.roster.battle_attributes)
        self.assertEqual(snapshots[0]['ap'], before['ap'])
        with self.assertRaises(GameplayFault):
            self.roster.dispatch(self.uid, 'user.equip_dress', {'data':data,'squad_index':2})
        answer = self.roster.dispatch(self.uid,'user.equip_dress',{'data':data,'squad_index':2,'allow_swap':True})
        self.assertIsNone(answer['squad_equips'][1][0][0])
        self.assertEqual(answer['squad_equips'][2][0][0],gear)
        self.assertIsNone(answer['as_equips'][0][0])

    def test_preset_locks_each_squad_and_skips_missing_relic(self):
        rng = random.Random(123)
        relic = new_relic(self.config['cfg'], rng, kind=1)
        iid = relic['id']
        self.edit(lambda p: p['abyss_relics'].update({iid: relic}))
        def equip(p):
            result = mutate_relic(p, 'user.abyss_relic_equip',
                                  {'item_id':iid, 'slot':0, 'squad_index':2}, self.config['cfg'])
            self.assertEqual(result['squad_equips'][2][0][6],iid)
        self.edit(equip)
        p = self.profile()
        equipped = self.roster.battle_attributes(p, self.ids[6])
        self.assertEqual(equipped['relic_contribution']['item_id'], iid)
        self.assertNotIn('relic_contribution',self.roster.battle_attributes(p, self.ids[0]))
        snapshot = self.roster.dispatch(self.uid,'user.team_preset_save',{'slot':1})
        self.assertEqual(snapshot['attrs']['team_presets'][0]['schema'],2)
        self.assertEqual(snapshot['attrs']['team_presets'][0]['preview_squads'][2][0]['id'],self.ids[6])
        self.assertEqual(self.profile()['abyss_relics'][iid]['lock'],1)
        self.assertTrue(all(self.profile()['avatars'][hero]['lock'] == 1 for hero in self.ids))
        self.edit(lambda p: p['abyss_relics'].pop(iid))
        loaded = self.roster.dispatch(self.uid,'user.team_preset_load',{'slot':1})
        self.assertEqual(loaded['missing']['missing_relics'], 1)
        self.assertIsNone(loaded['squad_equips'][2][0][6])

    def test_relic_unlocked_after_preset_can_be_used_as_reroll_material(self):
        rng = random.Random(124)
        cfg = self.config['cfg']
        frozen = new_relic(cfg, rng, kind=1)
        target = new_relic(cfg, rng, kind=2)
        iid = frozen['id']
        self.edit(lambda p: p['abyss_relics'].update({iid:frozen, target['id']:target}))
        def equip(p):
            mutate_relic(p, 'user.abyss_relic_equip',
                         {'item_id':iid, 'slot':0, 'squad_index':2}, cfg)
        self.edit(equip)
        self.roster.dispatch(self.uid,'user.team_preset_save',{'slot':1})
        def unequip(p):
            mutate_relic(p, 'user.abyss_relic_unequip', {'item_id':iid, 'squad_index':2}, cfg)
        self.edit(unequip)
        self.roster.dispatch(self.uid,'user.team_preset_delete',{'slot':1})
        def reroll(p):
            mutate_relic(p, 'user.abyss_relic_reroll',
                         {'item_id':target['id'], 'substat_index':0, 'material_id':iid}, cfg)
        with self.assertRaises(GameplayFault) as raised:
            self.edit(reroll)
        self.assertEqual(raised.exception.code,'EquipmentLocked')
        receipt = self.roster.dispatch(self.uid,'user.inventory_lock',{'kind':'relic','id':iid,'locked':False})
        self.assertFalse(receipt['locked'])
        self.edit(reroll)
        self.assertNotIn(iid,self.profile()['abyss_relics'])

    def test_single_team_default_for_legacy_mainline(self):
        self.edit(lambda p: p['attrs'].update(team_num=2))
        cid = 'M_039_1'
        stage = self.config['cfg']['combat_main'][cid]
        members = [[iid,i % stage['line'][0],.2] for i,iid in enumerate(self.ids[6:])]
        fight = self.start(cid,team=members)
        self.assertNotIn('multi_wave',fight)
        self.assertEqual([unit['instance_id'] for unit in fight['orgin_team_a']],self.ids[6:])
        result = self.settle(fight,None,3)
        self.assertEqual(result['combat_star'],3)
        self.assertNotIn('multi_wave',result)
        with self.assertRaises(GameplayFault):
            self.combat.dispatch(self.uid,'user.stage_sweep',{'cid':cid,'diff':0,'count':1})

    def test_relics_follow_owners_across_manual_and_multi_wave_battles(self):
        from squad_roster import mirror_equipment
        shield, poison = [new_relic(self.config['cfg'], random.Random(i), i) for i in (1, 11)]
        def equip(profile):
            profile['attrs']['team_num'] = 2
            for squad, item in ((0, shield), (2, poison)):
                profile.setdefault('abyss_relics', {})[item['id']] = item
                profile['squad_equips'][squad][0][6] = item['id']
            mirror_equipment(profile)
        self.edit(equip)
        members = [[iid, i, .2] for i, iid in enumerate(reversed(self.ids[6:]))]
        manual = self.start('M_039_1', team=members)
        units = manual['orgin_team_a']
        self.assertEqual(units[2]['instance_id'], self.ids[6])
        self.assertEqual(units[2]['skill']['abyss_relic_A']['id'], 11)
        self.assertNotIn('relic_contribution', units[0])
        self.settle(manual, None, 3)
        fight = self.start('M_040_1', squad_order=[2, 0])
        self.assertEqual(fight['orgin_team_a'][0]['skill']['abyss_relic_A']['id'], 11)
        next_wave = self.settle(fight, 0, 3)['multi_wave']['next_battle']
        captain = next_wave['orgin_team_a'][0]
        self.assertEqual(captain['instance_id'], self.ids[0])
        self.assertEqual(captain['equip_passives'][0]['id'], 1)
        self.assertNotIn('abyss_relic_A', captain['skill'])
        self.assertEqual(captain['hp_max'], self.roster.battle_attributes(self.profile(), self.ids[0])['hp'])

    def test_invalid_formation_or_missing_squad_spends_no_energy(self):
        before = self.profile()
        with self.assertRaises(GameplayFault):
            self.start('M_040_1', squad_order=[0,0])
        with self.assertRaises(GameplayFault):
            self.start('M_040_1', wave_teams=[[[self.ids[0],0,.2]],None])
        self.assertEqual(self.profile(),before)
        self.edit(lambda p: p['team'].__setitem__(2,[None]*6))
        before = self.profile()
        with self.assertRaises(GameplayFault) as raised:
            self.start('M_050_1')
        self.assertEqual(raised.exception.code,'EmptySquad')
        self.assertEqual(self.profile(),before)

    def test_two_waves_lose_second_no_rewards_or_attempts_and_replay(self):
        cid = 'M_040_1'
        self.edit(lambda p: p.update(cid=cid))
        before = self.profile()
        fight = self.start(cid,squad_order=[2,0])
        self.assertEqual(fight['multi_wave'],{'index':0,'total':2,'squad':2})
        self.assertFalse(self.store.state_snapshot(self.uid)['profile']['pending_pve'][fight['fight_id']].get('reward_seed'))
        with self.assertRaises(GameplayFault):
            self.settle(fight,1,3)
        after_start = self.profile()
        self.assertNotEqual(after_start['energy'],before['energy'])
        first = self.settle(fight,0,3,actionID='first')
        self.assertEqual(first['multi_wave']['next_battle']['multi_wave']['squad'],0)
        self.assertEqual(first['multi_wave'], self.settle(fight,0,3,actionID='retry')['multi_wave'])
        end = self.settle(fight,1,0)
        after = self.profile()
        self.assertFalse(end['multi_wave']['completed'])
        self.assertEqual(end['multi_wave']['wave_stars'],[3,0])
        self.assertEqual(after['cid'],cid)
        self.assertEqual(after['gold'],before['gold'])
        self.assertEqual(after['records'].get('daily_stage_attempts'), before['records'].get('daily_stage_attempts'))
        self.assertEqual(after['energy'],after_start['energy'])
        self.assertTrue(self.settle(fight,1,0)['replayed'])

    def test_three_waves_all_win_take_minimum_star_and_settle_once(self):
        cid = 'M_050_1'
        self.edit(lambda p: p.update(hid=cid))
        fight = self.start(cid,diff=1,squad_order=[1,2,0])
        after_start = self.profile()
        for index, stars in enumerate((3,2)):
            self.assertTrue(self.settle(fight,index,stars)['multi_wave']['continued'])
            self.assertEqual(self.profile()['gold'],after_start['gold'])
        final = self.settle(fight,2,3)
        self.assertEqual(final['combat_star'],2)
        self.assertTrue(final['multi_wave']['completed'])
        self.assertEqual(final['multi_wave']['wave_stars'],[3,2,3])
        p = self.profile()
        self.assertEqual(p['hid'],'M_050_2')
        self.assertEqual(p['combat_score']['hard']['M_050'][1][0],2)
        self.assertEqual(p['records']['daily_stage_attempts']['combat_main_hard'][cid],1)
        self.assertEqual(p['energy'],after_start['energy'])
        self.assertGreater(p['gold'],after_start['gold'])
        self.assertTrue(self.settle(fight,2,3)['replayed'])
        self.assertEqual(self.profile(),p)

    def test_assist_is_serialized_only_in_its_chosen_wave(self):
        helper = ['friend',0,.2,'friend-uid',1]
        formations = [None, [[iid,i,.2] for i,iid in enumerate(self.ids[3:6])]+[None,None,helper], None]
        solo = self.start('M_050_1')
        assist = {'battle_snapshot':copy.deepcopy(solo['orgin_team_a'][0]),'friend_avatar':{'name':'Friend'}}
        with patch.object(self.combat,'_resolve_assist',return_value=assist) as resolved:
            fight = self.start('M_050_1',assist_wave=1,friend_uid='friend-uid',wave_teams=formations)
            resolved.assert_called_once()
        self.assertNotIn('friend_avatar',fight)
        second = self.settle(fight,0,3)['multi_wave']['next_battle']
        self.assertEqual(second['friend_avatar'],assist['friend_avatar'])
        third = self.settle(fight,1,3)['multi_wave']['next_battle']
        self.assertNotIn('friend_avatar',third)

    def test_all_campaign_waves_have_expected_power_and_unique_heroes(self):
        cfg = self.config['cfg']
        minions = set(MINIONS.values())
        for chapter in range(31,61):
            for stage_no in range(1,6):
                stage = cfg['combat_main'][f'M_{chapter:03d}_{stage_no}']
                if chapter < 40:
                    self.assertNotIn('waves',stage)
                    continue
                targets = (78,100) if chapter < 50 else (72,85,100)
                waves = stage['waves']
                self.assertEqual(len(waves),len(targets))
                self.assertEqual(waves[-1]['team2'],stage['team2'])
                for diff in ('0','1'):
                    seen = set()
                    for wave, scale in zip(waves,targets):
                        team = wave['team2_by_diff'].get(diff,wave['team2'])
                        stats = wave['enemy_unit_stats_by_diff'][diff]
                        units = serialize_stage_team(cfg,team,team=2)
                        self.assertTrue(validate_team_lane_coverage(units,wave['line'][0]))
                        self.assertEqual(sum(r[5] for r in team),1)
                        self.assertTrue(all(0 < r[4] <= .5 for r in team))
                        families = {row[0].rsplit('_',1)[0] for row in team if row[0] not in minions}
                        self.assertFalse(seen & families)
                        seen.update(families)
                        shown = round(stage['recommended_power_by_diff'][diff] * scale / 100)
                        self.assertEqual(wave['recommended_power_by_diff'][diff],shown)
                        actual = normalize_team_power(_power(cfg,team,stats))
                        self.assertLess(abs(actual-shown),max(1,shown)*0.00001)
                        self.assertLess(max(r['hp'] for r in stats),HP_LIMIT)


if __name__ == '__main__':
    unittest.main()
