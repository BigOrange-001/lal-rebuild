"""Exercise live energy and resource settlement on disposable player profiles."""
import sqlite3
import unittest
from unittest.mock import patch

from battle_intents import validate_snapshots
from game_calendar import game_day, next_daily_reset
from gameplay_combat import GameplayCombat
from gameplay_competition import GameplayCompetition
from gameplay_economy import GameplayEconomy
from gameplay_roster import GameplayRosterEquipment
from gameplay_energy import energy_state
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from player_store import GameplayFault, PlayerStore
from prepared_config import SOURCE


class Clock:
    value = 1792411200

    def now(self):
        return self.value


class CombatEconomySequences(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_game_config(SOURCE, Clock.value)
        cls.cfg = cls.doc['cfg']

    def setUp(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        self.clock = Clock()
        self.store = PlayerStore(db, self.doc, self.clock)
        self.uid = self.store.login(self.id())['uid']
        self.comp = GameplayCompetition(self.store, self.doc)
        self.combat = GameplayCombat(self.store, self.doc)
        self.team = [[aid, i, .25] for i, aid in enumerate(self.profile()['team'][0][:3])]

    def profile(self):
        return self.store.profile_raw(self.uid)

    def raid(self, i):
        params = dict(uid='b_001', eid=self.comp.side['fragment_eids'][0], fragment_index=0,
                      team=self.team[:1], actionID=f'enter-{i}')
        return self.comp.dispatch(self.uid, 'user.pk_combat_fragment', params)

    def test_offline_raids_stop_at_visible_cap_and_recover_on_tick(self):
        self.clock.value += 86400 + 1799
        for i in range(12):
            fight = self.raid(i)
            if i == 0:
                self.assertEqual(self.raid(i)['fight_id'], fight['fight_id'])
            result = SkillCompleteBattle(fight['orgin_team_a'], fight['orgin_team_b'], seed=fight['seed'],
                                         config=self.cfg, max_rounds=60).run()
            self.comp.dispatch(self.uid, 'user.battle_finish', dict(
                fight_id=fight['fight_id'], fight_kind='fragment', metadata=fight['metadata'],
                sign=result['winner'], actionID=f'end-{i}'))
            p = self.profile()
            self.assertEqual(p['fragment_energy'], p['attrs']['fragment_energy'])
            self.assertEqual(self.comp._fragment_energy(p)['energy'], 11 - i)
        before = self.profile()
        for elapsed in (0, 1799):
            self.clock.value += elapsed
            with self.assertRaises(GameplayFault) as error:
                self.raid(12)
            self.assertEqual(error.exception.code, 'InsufficientFragmentEnergy')
            self.assertEqual(self.profile(), before)
        self.clock.value += 1
        self.raid(12)
        self.assertEqual(self.comp._fragment_energy(self.profile())['energy'], 0)

    def test_refill_preserves_bonuses_and_resets_price_at_midnight(self):
        economy = GameplayEconomy(self.store, self.doc)
        self.clock.value = next_daily_reset(self.clock.now()) - 1

        def empty(p):
            p['attrs'].update(fragment_energy={'$date': self.clock.now()}, fragment_energy_extra=2)
            return p, {}

        def seed(p):
            p['coin'] = 2000
            p['records']['fragment_energy_times'] = 4
            return empty(p)
        self.store.atomic_update(self.uid, seed)
        result = economy.full_fragment_energy(self.uid, {'actionID': 'fifth'})
        self.assertEqual((result['coin'], result['fragment_energy_times']), (1700, 5))
        self.assertEqual(result['attr_fragment_energy_extra'], 2)
        self.assertEqual(self.comp._fragment_energy(self.profile())['energy'], 14)
        self.raid('bonus')
        self.assertEqual(self.comp._fragment_energy(self.profile())['energy'], 13)
        self.store.atomic_update(self.uid, empty)
        with self.assertRaises(GameplayFault) as error:
            economy.full_fragment_energy(self.uid, {'actionID': 'sixth'})
        self.assertEqual(error.exception.code, 'FragmentEnergyPurchaseLimit')
        self.clock.value += 1
        result = economy.full_fragment_energy(self.uid, {'actionID': 'next'})
        self.assertEqual((result['coin'], result['fragment_energy_times']), (1600, 1))
        self.assertEqual(result['shared_daily_day'], game_day(self.clock.now()))
        self.assertTrue(economy.full_fragment_energy(self.uid, {'actionID': 'next'})['replayed'])
        self.assertEqual(self.profile()['coin'], 1600)

    def test_battle_and_sweep_one_second_before_recovery(self):
        cid = 'M_001_1'
        cost = self.cfg['combat_main'][cid]['energy']

        def seed(p):
            p['energy'] = {'$date': self.clock.now() - 50 * 300 - 299}
            return p, {}
        self.store.atomic_update(self.uid, seed)
        start = self.combat._start_main(self.uid, dict(cid=cid, diff=0, team=self.team, actionID='start'))
        self.combat._finish(self.uid, dict(cid=cid, diff=0, fight_id=start['fight_id'], sign=1,
                                           combat_star=3, actionID='clear'))
        self.combat.dispatch(self.uid, 'user.stage_sweep', dict(
            cid=cid, diff=0, times=3, max_coin=0, actionID='repeat'))
        for seconds in (0, 1):
            state = energy_state(self.profile(), self.doc, self.clock.now() + seconds)
            self.assertEqual(state['current'], 50 - 4 * cost + seconds)

    def pending_last_win(self, diff, *, competing_sweep=False):
        cid = 'M_001_1'
        bucket = 'combat_main_hard' if diff else 'combat_main'
        limit = self.cfg['combat_main'][cid]['limit'][diff]

        def seed(p):
            p['lv'] = 125
            p['attrs']['energy_extra'] = 100
            p['records']['daily_stage_attempts'][bucket] = {cid: limit-1}
            if competing_sweep:
                p['combat_score']['hard' if diff else 'normal']['M_001'] = ['0', [3, 0, 0, 0, 0]]
            return p, {}
        self.store.atomic_update(self.uid, seed)

        def enter(i):
            battle = self.combat._start_main(self.uid, dict(
                cid=cid, diff=diff, team=self.team, actionID=f'enter-{diff}-{i}'))
            return dict(cid=cid, diff=diff, sign=1, combat_star=3,
                        fight_id=battle['fight_id'], actionID=f'finish-{diff}-{i}')

        pending = enter(1)
        if competing_sweep:
            self.combat.dispatch(self.uid, 'user.stage_sweep', dict(
                cid=cid, diff=diff, times=1, max_coin=0, actionID=f'sweep-{diff}'))
        else:
            first = enter(2)
            self.assertFalse(self.combat._finish(self.uid, first)['replayed'])
            earned = self.profile()
            self.assertTrue(self.combat._finish(self.uid, first)['replayed'])
            self.assertEqual(self.profile(), earned)
        self.assertEqual(self.profile()['records']['daily_stage_attempts'][bucket][cid], limit)
        return pending

    def test_paid_sweep_and_material_attempt_count_as_coin_spending(self):
        import stage_sweep
        from material_attempts_103 import BUY_COST
        def prepare(p):
            p.update(lv=125, coin=1000)
            p['attrs']['energy_extra'] = 100
            p['combat_score']['normal']['M_001'] = ['0', [3, 0, 0, 0, 0]]
            stage_sweep.daily_state(p, self.clock.now())['used'] = stage_sweep.free_limit(p)-1
            return p, {}
        economy = GameplayEconomy(self.store, self.doc)
        def spending():
            return economy.dispatch(self.uid, 'user.get_consume_ranks', {})['my_coin_num']
        before = spending()
        self.store.atomic_update(self.uid, prepare)
        bid = next(k.rsplit('_', 1)[0] for k, stage in self.cfg['combat_ploy'].items()
                   if stage.get('activity_kind') == 'material')
        for method, params in (
            ('user.stage_sweep', dict(cid='M_001_1', diff=0, times=3, max_coin=40, actionID='paid-sweep')),
            ('user.material_buy_attempt', dict(bid=bid, actionID='extra-attempt')),
        ):
            self.combat.dispatch(self.uid, method, params)
            self.combat.dispatch(self.uid, method, params)
        paid = BUY_COST + 2*stage_sweep.EXTRA_COST
        self.assertEqual(1000 - self.profile()['coin'], paid)
        self.assertEqual(spending() - before, paid)

    def test_pending_clear_cannot_claim_the_last_win_twice(self):
        for diff in (0, 1):
            with self.subTest(diff=diff):
                pending = self.pending_last_win(diff)
                before = self.profile()
                with self.assertRaises(GameplayFault) as error:
                    self.combat._finish(self.uid, pending)
                self.assertEqual(error.exception.code, 'NoAttempts')
                self.assertEqual(self.profile(), before)
                loss = self.combat._finish(self.uid, dict(pending, sign=2, combat_star=0))
                self.assertEqual(loss['sign'], 2)
                self.assertEqual(self.profile()['gold'], before['gold'])

    def test_sweep_uses_last_win_and_midnight_refreshes_pending_fight(self):
        self.clock.value = next_daily_reset(self.clock.now()) - 1
        pending = self.pending_last_win(0, competing_sweep=True)
        before = self.profile()
        with self.assertRaises(GameplayFault) as error:
            self.combat._finish(self.uid, pending)
        self.assertEqual(error.exception.code, 'NoAttempts')
        self.assertEqual(self.profile(), before)
        self.clock.value += 1
        result = self.combat._finish(self.uid, pending)
        self.assertFalse(result['first_clear'])
        self.assertEqual(self.profile()['records']['daily_stage_attempts']['combat_main']['M_001_1'], 1)

    def test_native_health_range_after_ryze_drain_and_lethal_hits(self):
        # Two final snapshots from elite campaigns (58-2 and 60-5).
        def check(hp, hp_max):
            validate_snapshots({'team_a': [dict(aid='A_1203_6', hp=hp, hp_max=hp_max)]}, {})
        check(1_039_960_004, 1_039_960_004)
        check(1_300_051_027, 1_345_521_153)
        check(2_147_483_647, 2_147_483_647)
        check(-2_147_483_648, 1)
        for hp, hp_max in ((1, 0), (1, -1), (2, 1), (0, 2_147_483_648),
                           (-2_147_483_649, 1), (True, 1), (0, True),
                           (float('nan'), 1), (1, float('inf')), (0, 10**500)):
            with self.subTest(hp=hp, hp_max=hp_max), self.assertRaises(GameplayFault):
                check(hp, hp_max)

    def test_mark_tiers_pay_whole_washes_on_clear_and_sweep(self):
        # Isolate receipts with reported wins, not an assertion about team strength.
        def seed(p):
            p['lv'] = 125
            p['attrs']['energy_extra'] = 100
            return p, {}
        self.store.atomic_update(self.uid, seed)
        for tier, washes in enumerate((1, 3, 6, 10, 20), 1):
            cid = f'P_104_{tier}'
            amount = self.cfg['system_simple']['equip_wash_mark_cost'] * washes
            self.assertIn(f'印记×{amount}；', self.cfg['combat_ploy'][cid]['info'])
            before = self.profile()['mark']
            start = self.combat._start_main(self.uid, dict(cid=cid, diff=0, team=self.team, actionID='start'+cid))
            self.combat._finish(self.uid, dict(cid=cid, diff=0, fight_id=start['fight_id'], sign=1,
                                               combat_star=3, actionID='clear'+cid))
            self.assertEqual(self.profile()['mark'] - before, amount)
            self.combat.dispatch(self.uid, 'user.stage_sweep', dict(
                cid=cid, diff=0, times=1, max_coin=0, actionID='again'+cid))
            self.assertEqual(self.profile()['mark'] - before, 2 * amount)

    def test_one_owned_hero_cannot_fill_all_lanes_or_cost_an_attempt(self):
        iid = self.team[0][0]
        rows = [[iid, i % 3, .37 - .15 * (i // 3)] for i in range(6)]
        before = self.profile()
        for handler, method, params in (
                (self.combat, 'user.pk_combat', dict(cid='M_001_1', diff=0)),
                (self.comp, 'user.pk_combat_fragment',
                 dict(uid='b_001', eid=self.comp.side['fragment_eids'][0], fragment_index=0))):
            with self.assertRaises(GameplayFault) as error:
                handler.dispatch(self.uid, method, dict(params, team=rows, actionID=method))
            self.assertEqual(error.exception.code, 'InvalidFormation')
            self.assertEqual(self.profile(), before)

    def test_helper_with_same_instance_id_has_its_own_slot(self):
        iid = self.team[0][0]
        hero = GameplayRosterEquipment.for_config(self.store, self.doc).battle_attributes(self.profile(), iid)
        assist = dict(avatar_id=iid, avatar=dict(hero, aid=iid.split('|')[0]))
        team = self.team + [None, None, [iid, 1, .4, 'other-player', 0]]
        with patch('gameplay_social.GameplaySocial.lookup_assist', return_value=assist):
            fight = self.combat._start_main(self.uid, dict(cid='M_001_1', diff=0, team=team, actionID='assist'))
        self.assertEqual(len(fight['orgin_team_a']), 4)
        self.assertEqual(fight['orgin_team_a'][0]['aid'], fight['orgin_team_a'][-1]['aid'])

    def test_reconnecting_is_not_a_new_login_day(self):
        economy = GameplayEconomy(self.store, self.doc)
        economy.task_done(self.uid, dict(task_key='login_total', task_code=0, actionID='one'))
        for _ in range(2):
            self.store.login(self.id())
        self.assertEqual(self.profile()['attrs']['login_total'], 1)
        with self.assertRaises(GameplayFault) as error:
            economy.task_done(self.uid, dict(task_key='login_total', task_code=1, actionID='retry'))
        self.assertEqual(error.exception.code, 'TaskNotComplete')
        for gap, streak in ((1, 2), (2, 1)):
            self.clock.value += gap * 86400
            self.store.login(self.id())
            self.assertEqual(self.profile()['catena'], streak)
        self.assertEqual(self.profile()['attrs']['login_total'], 3)
        before = self.profile()['coin']
        economy.task_done(self.uid, dict(task_key='login_total', task_code=1, actionID='three'))
        self.assertEqual(self.profile()['coin'] - before, 60)

    def test_chapter_task_matches_next_stage_after_boss(self):
        economy = GameplayEconomy(self.store, self.doc)
        tier = self.cfg['task']['pass_map_main']['content'][0]
        self.assertEqual(tier['need'], 'M_001')
        for i in range(self.cfg['battle_main']['M_001']['combat']):
            with self.assertRaises(GameplayFault) as error:
                economy.task_done(self.uid, dict(task_key='pass_map_main', task_code=0, actionID='early'+str(i)))
            self.assertEqual(error.exception.code, 'TaskNotComplete')
            cid = self.profile()['cid']
            start = self.combat._start_main(self.uid, dict(cid=cid, diff=0, team=self.team, actionID='enter'+cid))
            self.combat._finish(self.uid, dict(cid=cid, diff=0, fight_id=start['fight_id'], sign=1,
                                               combat_star=3, actionID='clear'+cid))
        self.assertEqual(self.profile()['cid'], 'M_002_1')
        before = self.profile()['gold']
        economy.task_done(self.uid, dict(task_key='pass_map_main', task_code=0, actionID='chapter'))
        self.assertEqual(self.profile()['gold'] - before, tier['gift']['gold'])
        with self.assertRaises(GameplayFault):
            economy.task_done(self.uid, dict(task_key='pass_map_main', task_code=1, actionID='too-early'))

    def test_free_draws_start_available_and_cannot_be_reset_by_login(self):
        roster = GameplayRosterEquipment.for_config(self.store, self.doc)
        before = self.profile()
        for kind in ('coin', 'score'):
            params = dict(wager_type=kind, times=1, free=1, actionID=kind)
            roster.dispatch(self.uid, 'user.wager_avatar', params)
            self.store.login(self.id())
            with self.assertRaises(GameplayFault) as error:
                roster.dispatch(self.uid, 'user.wager_avatar', dict(params, actionID=kind+'-retry'))
            self.assertEqual(error.exception.code, 'WagerCooldown')
            self.assertEqual(self.profile()[kind], before[kind])
        self.assertEqual(len(self.profile()['avatars']), len(before['avatars']) + 2)
        result = self.store.adventure.claim_all(self.uid, {'actionID': 'login-and-draw'})
        self.assertEqual(result['claimed_count'], 2)
        self.assertEqual(self.profile()['coin'] - before['coin'], 3500)
        self.clock.value += 86400
        roster.dispatch(self.uid, 'user.wager_avatar', dict(params, actionID='next-day'))
        self.assertEqual(len(self.profile()['avatars']), len(before['avatars']) + 3)
