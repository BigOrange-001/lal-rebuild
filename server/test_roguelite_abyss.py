"""Mode contracts: real store, seed domains, state machine and settlement races."""
import concurrent.futures
import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from pyamf import remoting
from battle_intents import validate_snapshots
from gateway import Backend
from player_store import GameplayFault, PlayerStore
from roguelite_abyss import (apply_abyss_config, generate_map, hero_record,
    standard_team, unlocked_pool, candidates, rules)

ROOT = Path(__file__).resolve().parents[1]


class AbyssTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        backend = Backend(':memory:',ROOT/'config/reconstruction/full-config.json')
        cls.document = backend.config
        cls.cfg = cls.document['cfg']
        backend.db.close()

    def setUp(self):
        self.db = sqlite3.connect(':memory:',check_same_thread=False)
        self.addCleanup(self.db.close)
        self.store = PlayerStore(self.db,self.document)
        self.login = self.store.login('abyss-test')
        self.uid = self.login['uid']
        self.seq = 0

    def call(self, name, **params):
        self.seq += 1
        params.setdefault('actionID',str(self.seq))
        return self.store.dispatch({**self.login,'method':'user.abyss_'+name,'params':params})

    def start(self, **params):
        return self.call('start',difficulty=1,deck='blade',seed=123,**params)['abyss_run']

    def enter(self, run):
        return self.call('route',node_id=run['available_nodes'][0])['abyss_run']

    def combat(self, run):
        return self.call('combat',team=[[hid,i%3,.2] for i,hid in enumerate(list(run['pool'])[:5])])

    def finish(self, battle, sign=1, **extra):
        return self.call('finish',fight_id=battle['fight_id'],fight_kind='abyss',
                         metadata=battle['metadata'],sign=sign,**extra)

    def test_map_seed_and_every_act_has_rest_elite_and_boss(self):
        for difficulty in (1,5,10):
            first = generate_map(17,difficulty,self.cfg)
            self.assertEqual(first,generate_map(17,difficulty,self.cfg))
            self.assertNotEqual(first,generate_map(18,difficulty,self.cfg))
            for act in range(1,4):
                nodes = [n for n in first if n['act']==act]
                kinds = {n['type'] for n in nodes if n['layer']<=6}
                self.assertIn('rest',kinds); self.assertIn('elite',kinds)
                self.assertEqual([n['type'] for n in nodes if n['layer']==7],['rest'])
                self.assertEqual([n['type'] for n in nodes if n['layer']==8],['boss'])

    def test_config_decks_unique_and_initial_pool_twenty_five(self):
        plan = rules(self.cfg)
        self.assertEqual(len(plan['initial_purple']),25)
        # Kha'Zix belongs to the T2 skin pool despite its A_10xx id.
        self.assertEqual(len(plan['eligible_ordinary_purple']), 62)
        self.assertNotIn('A_1097_5', plan['eligible_ordinary_purple'])
        self.assertIn('A_1097_5', plan['skin_purple'])
        self.assertTrue(set(plan['initial_purple'])<=set(plan['eligible_ordinary_purple']))
        unlocked = self.call('query')['unlocked']
        self.assertTrue({a[:-1]+'6' for a in plan['initial_purple']}<=set(unlocked['orange']))
        members = [a for d in plan['decks'].values() for a in d['members']]
        self.assertEqual(len(members),len(set(members)))
        self.assertTrue(set(members)<=set(plan['initial_purple']))
        self.assertTrue(all(a[:-1]+'6' in self.cfg['avatar'] for a in plan['skin_purple']))

    def test_standardized_level_quality_bonds_and_no_external_growth(self):
        heroes = {a:hero_record(a) for a in ('A_1001_5','A_1007_5','A_1009_5')}
        units = standard_team(self.cfg,heroes,[[a,i,.2] for i,a in enumerate(heroes)])
        self.assertTrue(units[0]['bonds_104'])
        self.assertTrue(all(u['lv']==99 and u['talent'] is None and 'limit_break' not in u for u in units))
        self.assertEqual(sum(u['leader'] for u in units),1)
        self.assertTrue(all(u['leader_skill'] is None for u in units[1:]))
        base = standard_team(self.cfg,{'a':hero_record('A_1002_5'),'b':hero_record('A_1003_5'),'c':hero_record('A_1004_5')},[['a',0,.2],['b',1,.2],['c',2,.2]])
        self.assertEqual(base[0]['ap'],int(self.cfg['avatar']['A_1002_5']['pl'][2]+98*self.cfg['avatar']['A_1002_5']['pl'][3]))

    def test_orange_panel_uses_purple_99_times_one_point_four_and_orange_skills(self):
        from combat_math import level_stats, to_int
        from battle_engine import _native_skill_snapshot
        for aid in ('A_1002_6',rules(self.cfg)['skin_purple'][0][:-1]+'6',rules(self.cfg)['skin_orange_only'][0]):
            heroes = {'owner':hero_record(aid),'b':hero_record('A_1003_5'),'c':hero_record('A_1004_5')}
            unit = standard_team(self.cfg,heroes,[['owner',0,.2],['b',1,.2],['c',2,.2]])[0]
            purple = aid[:-1]+'5'
            source = purple if purple in self.cfg['avatar'] else aid
            ratio = 1.4 if source==purple else .7
            raw = level_stats(self.cfg['avatar'][source],99,enforce_cap=False)
            for key,stat in zip(('hp','ap','de_ph','de_ma'),('health','attack','physical_defense','magic_defense')):
                expected=to_int(raw[stat]*ratio)
                if aid.rsplit('_',1)[0] in rules(self.cfg)['skin_families']:expected=int(expected*.66)
                self.assertEqual(unit[key],expected,aid)
            pl = self.cfg['avatar'][aid]['pl']
            level=3 if aid.rsplit('_',1)[0] in rules(self.cfg)['skin_families'] else 5
            self.assertEqual(unit['skill'],_native_skill_snapshot(self.cfg,pl[10],level))
            self.assertEqual(unit['skillB'],_native_skill_snapshot(self.cfg,pl[13]))
            self.assertNotIn('limit_break',unit)

    def test_initial_orange_rest_needs_no_appearance_and_external_heroes_do(self):
        response = self.call('query')
        self.assertFalse(response['abyss_account']['appeared'])
        run = self.start()
        self.assertTrue(all(h['can_orange'] for h in run['pool'].values()))
        p = self.store.profile_raw(self.uid)
        outside = next(a for a in rules(self.cfg)['eligible_ordinary_purple'] if a not in rules(self.cfg)['initial_purple'])
        p['avatars']['outside']={'aid':outside+'|outside'}
        purple,orange,_ = unlocked_pool(p,self.cfg)
        self.assertIn(outside,purple)
        self.assertNotIn(outside[:-1]+'6',orange)
        p['abyss_account']['appeared'].append(outside)
        self.assertIn(outside[:-1]+'6',unlocked_pool(p,self.cfg)[1])

    def test_elite_has_five_distinct_choices_and_guaranteed_oranges_near_capacity(self):
        p = self.store.profile_raw(self.uid)
        for count in (5,14,19):
            for difficulty in (1,3,10):
                pool = {a.rsplit('_',1)[0]:hero_record(a) for a in rules(self.cfg)['initial_purple'][:count]}
                run={'pool':pool,'seed':53,'difficulty':difficulty}
                choice=candidates(p,run,{'id':'2-5-0','type':'elite'},self.cfg)
                self.assertEqual(len(choice['options']),5)
                self.assertEqual(len({h['id'] for h in choice['options']}),5)
                self.assertGreaterEqual(sum(h['quality']==6 for h in choice['options']),2 if difficulty==1 else 1)
                self.assertTrue(all(h['id'] not in pool for h in choice['options']))

    def test_nonhero_materials_do_not_enter_hero_pool(self):
        p=self.store.profile_raw(self.uid)
        p['avatars']['material']={'aid':'A_6992_5|material'}
        cfg={**self.cfg,'avatar':{**self.cfg['avatar'],'A_6992_5':self.cfg['avatar']['A_1001_5']}}
        self.assertNotIn('A_6992_5',unlocked_pool(p,cfg)[0])

    def test_migration_before_sale_after_award_and_repeat_load(self):
        before = self.store.profile_raw(self.uid)
        before.pop('abyss_account',None)
        before['avatars'] = {'x':{'aid':'A_1201_5|1'}}
        self.db.execute('UPDATE players SET profile=? WHERE uid=?',(json.dumps(before),self.uid)); self.db.commit()
        def sale(p): p['avatars']={}; return p,{}
        self.store.atomic_update(self.uid,sale)
        self.assertIn('A_1201_5',self.store.profile_raw(self.uid)['abyss_account']['obtained'])
        def award(p): p['avatars']['gift']={'aid':'A_1202_6|gift'}; return p,{}
        self.store.atomic_update(self.uid,award)
        self.assertIn('A_1202_6',self.store.profile_raw(self.uid)['abyss_account']['obtained'])
        first = self.store.profile(self.uid)['abyss_account']
        self.assertEqual(first,self.store.profile(self.uid)['abyss_account'])
        self.assertEqual(len(first['obtained']),len(set(first['obtained'])))

    def test_first_load_backfills_existing_roster(self):
        p = self.store.profile_raw(self.uid); p.pop('abyss_account',None)
        self.db.execute('UPDATE players SET profile=? WHERE uid=?',(json.dumps(p),self.uid)); self.db.commit()
        first = self.store.profile(self.uid)
        self.assertTrue(first['abyss_account']['obtained'])
        revision = self.store.state_revision(self.uid)
        self.assertEqual(first['abyss_account'],self.store.profile(self.uid)['abyss_account'])
        self.assertEqual(revision,self.store.state_revision(self.uid))

    def test_direct_reward_source_records_mail_hero_before_later_consumption(self):
        from gameplay_common import grant_reward
        p=self.store.profile_raw(self.uid)
        aid='A_1022_5'
        self.assertNotIn(aid,p['abyss_account']['obtained'])
        grant_reward(p,{'avatar':{aid:1}},self.document)
        self.assertIn(aid,p['abyss_account']['obtained'])
        p['avatars']={}
        self.assertIn(aid,p['abyss_account']['obtained'])

    def test_locked_deck_and_difficulty_roll_back(self):
        for params in ({'difficulty':2,'deck':'blade'},{'difficulty':1,'deck':'summon'}):
            before = self.store.profile_raw(self.uid)
            with self.assertRaises(GameplayFault): self.call('start',seed=10,**params)
            self.assertEqual(before,self.store.profile_raw(self.uid))

    def test_invalid_formations_and_routes_rollback(self):
        run = self.enter(self.start()); heroes = list(run['pool'])
        for team in ([],[[heroes[0],0,.2]],[[heroes[0],0,.2]]*3,
                     [[heroes[i],i,float('nan')] for i in range(3)],
                     [[heroes[i],i,True] for i in range(3)],
                     [[heroes[i],True,.2] for i in range(3)]):
            before = self.store.profile_raw(self.uid)
            with self.assertRaises(GameplayFault): self.call('combat',team=team)
            self.assertEqual(before,self.store.profile_raw(self.uid))
        with self.assertRaises(GameplayFault): self.call('route',node_id='3-8-0')

    def test_loss_preserves_enemy_map_pool_and_twenty_retries_then_terminal(self):
        run = self.enter(self.start())
        for index in range(21):
            battle = self.combat(run)
            result = self.finish(battle,2)
            after = result['abyss_run']
            self.assertEqual(after['map'],run['map'])
            self.assertEqual({k:v['aid'] for k,v in after['pool'].items()},{k:v['aid'] for k,v in run['pool'].items()})
            self.assertEqual(after['retries'],max(0,19-index))
            self.assertEqual(after['status'],'failed' if index==20 else 'active')
            if index==0:
                self.assertTrue(set(h['aid'] for h in run['pool'].values())<=set(result['abyss_account']['appeared']))
            run = after

    def test_replay_payload_conflict_and_parallel_settlement(self):
        run = self.enter(self.start()); battle = self.combat(run)
        params = {'fight_id':battle['fight_id'],'metadata':battle['metadata'],'sign':1,'actionID':'concurrent'}
        with concurrent.futures.ThreadPoolExecutor(2) as executor:
            results = list(executor.map(lambda _:self.call('finish',**params),range(2)))
        self.assertEqual(sorted(r['replayed'] for r in results),[False,True])
        before = self.store.profile_raw(self.uid)
        with self.assertRaises(GameplayFault) as caught: self.call('finish',**{**params,'sign':2})
        self.assertEqual(caught.exception.code,'RequestKeyConflict')
        with self.assertRaises(GameplayFault): self.finish(battle)
        self.assertEqual(before,self.store.profile_raw(self.uid))

    def test_legacy_summon_heavy_loss_settles_once_and_allows_new_formation_after_reload(self):
        run = self.enter(self.start()); battle = self.combat(run)
        teams = {name:copy.deepcopy(battle['orgin_'+name]) for name in ('team_a','team_b')}
        for side in teams:
            teams[side].extend({'aid':'A_2326_5','hp':-100,'hp_max':1000} for _ in range(80))
        params = dict(fight_id=battle['fight_id'],fight_kind='abyss',metadata=battle['metadata'],
                      sign=2,teams=teams,actionID='summon-heavy-loss')
        # Exercise the native battle_finish route and AMF3 array/object types.
        envelope = remoting.Envelope(amfVersion=3)
        envelope['/1'] = remoting.Request('http_api',[
            {**self.login,'method':'user.battle_finish','params':params}])
        request = remoting.decode(remoting.encode(envelope,strict=True).getvalue())['/1'].body[0]
        result = self.store.dispatch(request)
        self.assertIsNone(result['abyss_run']['battle'])
        self.assertEqual(result['abyss_run']['retries'],run['retries']-1)
        self.assertEqual(result['abyss_run']['attempt'],1)
        self.assertTrue(self.store.dispatch(request)['replayed'])
        reloaded = PlayerStore(self.db,self.document)
        query = reloaded.dispatch({**self.login,'method':'user.abyss_query','params':{'actionID':'after-loss-reload'}})
        self.assertIsNone(query['abyss_run']['battle'])
        self.assertFalse(self.store.profile_raw(self.uid)['pending_battles']['abyss'])
        formation = [[hid,i%3,.7] for i,hid in enumerate(reversed(list(run['pool'])))]
        next_battle = reloaded.dispatch({**self.login,'method':'user.abyss_combat',
                                       'params':{'actionID':'changed-formation','team':formation}})
        self.assertNotEqual(next_battle['fight_id'],battle['fight_id'])
        self.assertEqual([u['aid'] for u in next_battle['orgin_team_a']],
                         [run['pool'][row[0]]['aid'] for row in formation])

    def test_legacy_summon_snapshots_keep_validation_and_terminal_loss(self):
        run = self.enter(self.start()); battle = self.combat(run)
        unit = {'aid':'A_2326_5','hp':-100,'hp_max':1000}
        # The legacy allowance belongs to Abyss, not every gameplay mode.
        validate_snapshots({'team_a':[unit]*30},{})
        with self.assertRaises(GameplayFault):
            validate_snapshots({'team_a':[unit]*31},{})
        for invalid in ({}, [unit]*4097, [dict(unit,hp=float('nan'))],
                        [dict(unit,hp_max=0)], [dict(unit,hp=1001)], [dict(unit,aid=None)]):
            before = self.store.profile_raw(self.uid)
            with self.subTest(invalid_type=type(invalid).__name__), self.assertRaises(GameplayFault):
                self.finish(battle,2,teams={'team_a':invalid,'team_b':[]})
            self.assertEqual(before,self.store.profile_raw(self.uid))
        def last_retry(p):
            p['abyss_run']['retries']=0
            return p,{}
        self.store.atomic_update(self.uid,last_retry)
        result = self.finish(battle,2,teams={'team_a':[unit]*4096,'team_b':[]})
        self.assertEqual(result['abyss_run']['status'],'failed')
        self.assertEqual(result['abyss_run']['retries'],0)
        self.assertIsNone(result['abyss_run']['battle'])

    def test_legacy_summon_heavy_win_still_opens_choice(self):
        battle = self.combat(self.enter(self.start()))
        units = [{'aid':'A_2326_5','hp':100,'hp_max':1000} for _ in range(31)]
        result = self.finish(battle,teams={'team_a':units,'team_b':units})['abyss_run']
        self.assertIsNone(result['battle'])
        self.assertIsNotNone(result['pending_choice'])
        self.assertTrue(next(n for n in result['map'] if n['id']==result['current_node'])['completed'])

    def test_pending_choice_blocks_route_and_weak_takes_up_to_three(self):
        run = self.enter(self.start()); battle = self.combat(run)
        result = self.finish(battle)['abyss_run']; choice = result['pending_choice']
        self.assertEqual((len(choice['options']),choice['count'],choice['can_skip']),(6,3,True))
        with self.assertRaises(GameplayFault): self.call('route',node_id=result['available_nodes'][0])
        ids = [h['id'] for h in choice['options']]
        for bad in ([], ids[:4], [ids[0],ids[0]], ['missing']):
            before = self.store.profile_raw(self.uid)
            with self.assertRaises(GameplayFault): self.call('choose',heroes=bad)
            self.assertEqual(before,self.store.profile_raw(self.uid))
        after = self.call('choose',heroes=ids[:2])['abyss_run']
        self.assertEqual(len(after['pool']),7)
        self.assertEqual(after['pending_choice'],None)

    def test_resume_saved_candidates_and_active_battle(self):
        run = self.enter(self.start()); battle = self.combat(run)
        reloaded = PlayerStore(self.db,self.document)
        response = reloaded.dispatch({**self.login,'method':'user.abyss_query','params':{'actionID':'reload'}})
        self.assertEqual(battle['orgin_team_a'],response['abyss_run']['battle']['orgin_team_a'])
        self.assertEqual(battle['fight_id'],response['abyss_run']['battle']['fight_id'])
        before = self.store.profile_raw(self.uid)
        with self.assertRaises(GameplayFault): self.combat(run)
        self.assertEqual(before,self.store.profile_raw(self.uid))
        self.finish(battle)
        self.assertEqual(self.call('query')['abyss_run']['pending_choice'],self.call('query')['abyss_run']['pending_choice'])

    def test_orange_unlock_and_temporary_star_is_not_acquisition(self):
        def unlock(p): p['abyss_account']['cleared']=[1,2,3,4,5]; return p,{}
        self.store.atomic_update(self.uid,unlock)
        first = self.call('start',difficulty=6,deck='star',seed=28)
        temporary = next(h for h in first['abyss_run']['pool'].values() if h['temporary'])
        self.assertNotIn(temporary['aid'],first['abyss_account']['obtained'])
        self.assertNotIn(temporary['aid'],first['unlocked']['purple'])
        self.assertEqual(first['abyss_run']['pool'],self.call('query')['abyss_run']['pool'])
        run = self.enter(first['abyss_run']); battle = self.combat(run)
        final = self.finish(battle,2)
        self.assertIn(temporary['aid'][:-1]+'6',final['unlocked']['orange'])
        self.assertNotIn(temporary['aid'],final['unlocked']['purple'])

    def test_full_run_boss_clear_unlock_and_abandon(self):
        run = self.start()
        while run['status']=='active':
            if run['pending_choice']:
                choice = run['pending_choice']
                run = self.call('choose',heroes=[h['id'] for h in choice['options'][:choice['count']]])['abyss_run']
                self.assertLessEqual(len(run['pool']),20)
                continue
            run = self.enter(run)
            node = next(n for n in run['map'] if n['id']==run['current_node'])
            if node['type']=='rest':
                hero = next(h for h in run['pool'].values() if h['slv']==5)
                run = self.call('rest',hero_id=hero['id'],option='skill')['abyss_run']
            else:
                run = self.finish(self.combat(run))['abyss_run']
        self.assertEqual(run['status'],'cleared')
        self.assertGreaterEqual(len(run['rewards']),1)
        account = self.call('query')['abyss_account']
        self.assertEqual(account['max_difficulty'],2)
        self.assertIn('venom',account['decks'])
        self.call('start',difficulty=2,deck='venom',seed=10)
        self.assertEqual(self.call('abandon')['abyss_run']['status'],'abandoned')

    def test_orange_rest_and_pool_cap_and_standalone_elite(self):
        run = self.start()
        p = self.store.profile_raw(self.uid)
        hero = next(iter(run['pool'].values()))
        p['abyss_account']['appeared']=[]
        p['abyss_run']['current_node']=next(n['id'] for n in p['abyss_run']['map'] if n['type']=='rest')
        self.db.execute('UPDATE players SET profile=? WHERE uid=?',(json.dumps(p),self.uid)); self.db.commit()
        after = self.call('rest',hero_id=hero['id'],option='orange')['abyss_run']
        self.assertEqual(after['pool'][hero['id']]['quality'],6)
        battle = self.combat(self.enter(after))
        promoted = next(u for u in battle['orgin_team_a'] if u['aid']==hero['aid'][:-1]+'6')
        from combat_math import level_stats, to_int
        raw = level_stats(self.cfg['avatar'][hero['aid']],99,enforce_cap=False)
        self.assertEqual(promoted['ap'],to_int(raw['attack']*1.4))
        for aid in rules(self.cfg)['initial_purple']:
            after['pool'][aid.rsplit('_',1)[0]]=hero_record(aid)
            if len(after['pool'])>=20: break
        self.assertIsNone(candidates(p,after,{'id':'2-1-0','type':'normal'},self.cfg))
        standalone = rules(self.cfg)['skin_orange_only']
        if standalone:
            p['abyss_account']['obtained']+=standalone
            purple, orange, unlocked = unlocked_pool(p,self.cfg)
            self.assertEqual(set(unlocked),set(standalone))
            self.assertFalse(set(standalone)&set(purple+orange))


if __name__=='__main__': unittest.main()
