"""Small AMF replies must project the same authoritative state as the full protocol."""
import unittest
from pathlib import Path

from pyamf import remoting
from gateway import Backend, compact_profile


class ProfileDeltaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = Backend(':memory:', Path(__file__).resolve().parents[1] / 'config/reconstruction/full-config.json')
        cls.addClassCleanup(cls.backend.db.close)
        cls.addClassCleanup(cls.backend.clock.close)

    def setUp(self):
        self.store = self.backend.players
        login = self.store.login(self.id())
        self.auth = dict(uid=login['uid'], sessionid=login['sessionid'])
        self.revision = -1
        self.counter = 0

    def rpc(self, method='get_msg', action=None, legacy=False, **params):
        self.counter += 1
        request = dict(self.auth, method='user.'+method, params=dict(params, actionID=action or str(self.counter)))
        if not legacy:
            request.update(client_capabilities=['profile.delta.v1'], profile_revision=self.revision)
        envelope = remoting.Envelope(amfVersion=3)
        envelope['/1'] = remoting.Request('http_api', [request])
        encoded = self.backend.process(remoting.encode(envelope, strict=True).getvalue())
        reply = list(remoting.decode(encoded))[0][1].body
        self.assertEqual(reply['return_code'], 0, reply.get('data', {}).get('error_code') if isinstance(reply.get('data'), dict) else method)
        return reply['state_sync'], reply['data']

    def test_full_ack_patch_replay_and_lost_reply(self):
        full, _ = self.rpc()
        self.revision = full['revision']
        ack, _ = self.rpc()
        self.assertEqual(ack, dict(uid=self.auth['uid'], revision=self.revision, unchanged=True))
        iid = next(iter(full['profile']['avatars']))
        args = dict(action='lock', kind='hero', id=iid, locked=True, receipt_only=True)
        delta, receipt = self.rpc('inventory_lock', **args)
        self.assertNotIn('avatars', receipt)
        self.assertEqual(delta['base_revision'], self.revision)
        self.assertEqual(list(delta['patches']['avatars']['rows']), [iid])
        self.assertEqual(delta['patches']['avatars']['rows'][iid]['lock'], 1)
        # The client lost this reply. Retry with the same action and old baseline.
        recovered, receipt = self.rpc('inventory_lock', **args)
        self.assertTrue(receipt['replayed'])
        self.assertEqual(recovered['revision'], delta['revision'])
        self.assertEqual(recovered['profile']['avatars'][iid]['lock'], 1)
        self.revision = recovered['revision']
        self.assertTrue(self.rpc('inventory_lock', **args)[0]['unchanged'])
        self.assertIn('profile', self.rpc(legacy=True)[0])

    def test_card_form_round_trip_and_reconnect(self):
        from empyrean_varus import AID
        from gameplay_common import grant_reward
        def seed(p):
            p['attrs']['sp'] = [100]*5+[27]
            grant_reward(p, dict(heroes=[dict(aid=AID, num=1)]), self.backend.config, allow_skin=True)
            return p, {}
        self.store.atomic_update(self.auth['uid'], seed)
        sync, _ = self.rpc()
        self.revision = sync['revision']
        iid = next(k for k in sync['profile']['avatars'] if k.split('|')[0] == AID)
        for form in ('instant', 'hunt', 'ascendant'):
            patch, receipt = self.rpc('set_battle_form', id=iid, form=form, unlock=form != 'ascendant', receipt_only=True)
            self.assertEqual(receipt['battle_form'], form)
            self.assertEqual(patch['patches']['avatars']['rows'][iid]['battle_form'], form)
            self.revision = patch['revision']
        self.assertEqual(self.rpc(legacy=True)[0]['profile']['avatars'][iid]['battle_form'], 'ascendant')
        self.assertEqual(self.rpc(legacy=True)[0]['profile']['attrs']['sp'], [0]*5+[27])

    def test_presets_restore_saved_form_and_sync_even_when_team_is_unchanged(self):
        from empyrean_varus import AID
        from gameplay_common import grant_reward

        def seed(p):
            p['attrs']['sp'] = [100]*5+[38]
            grant_reward(p, dict(heroes=[dict(aid=AID, num=1)]), self.backend.config, allow_skin=True)
            iid = next(k for k in p['avatars'] if k.split('|')[0] == AID)
            p['team'] = [[None]*6, [None]*6, [iid]+[None]*5]
            p['attrs']['team_num'] = 2
            return p, {}
        self.store.atomic_update(self.auth['uid'], seed)
        sync, _ = self.rpc()
        self.revision = sync['revision']
        iid = sync['profile']['team'][2][0]

        def call(method, **params):
            patch, receipt = self.rpc(method, receipt_only=True, **params)
            self.revision = patch['revision']
            self.assertNotIn('avatars', receipt)
            return patch, receipt

        for slot, form in enumerate(('ascendant', 'instant', 'hunt'), 1):
            if slot > 1:
                call('set_battle_form', id=iid, form=form, unlock=True)
            _, result = call('team_preset_save', slot=slot, battle_forms={iid: 'forged'})
            self.assertEqual(result['attrs']['team_presets'][slot-1]['battle_forms'], {iid: form})

        for slot, form in ((2, 'instant'), (1, 'ascendant'), (3, 'hunt')):
            patch, _ = call('team_preset_load', slot=slot)
            self.assertEqual(patch['patches']['avatars']['rows'][iid]['battle_form'], form)
        self.assertEqual(self.rpc(legacy=True)[0]['profile']['avatars'][iid]['battle_form'], 'hunt')

    def test_feeding_receipts_only_include_target_and_consumption(self):
        def seed(p):
            p["gold"] = 1000000
            for iid, aid in (("target", "A_1001_3"), ("mat", "A_6992_4"), ("extra", "A_6992_5")):
                p["avatars"][iid] = dict(aid=aid, lv=1, slv=1)
            return p, {}
        self.store.atomic_update(self.auth["uid"], seed)
        self.revision = self.rpc()[0]["revision"]
        for method, params, consumed in (("swallow_avatar", dict(aids=["mat"]), "mat"),
                                         ("avatar_quick_skill_max", {}, "extra")):
            args = dict(action=method, aid="target", receipt_only=True, **params)
            delta, receipt = self.rpc(method, **args)
            self.assertNotIn("avatars", receipt)
            self.assertNotIn("my_equips", receipt)
            self.assertEqual(delta["patches"]["avatars"]["deleted"], [consumed])
            self.assertEqual(receipt["avatar"]["slv"], self.store.profile_raw(self.auth["uid"])["avatars"]["target"]["slv"])
            self.revision = delta["revision"]
            ack, repeated = self.rpc(method, **args)
            self.assertTrue(ack["unchanged"])
            self.assertEqual(receipt["gold"], repeated["gold"])

    def test_deletions_and_new_fields_match_full_state(self):
        full, _ = self.rpc()
        self.revision = full['revision']
        profile = full['profile']
        def grant(p):
            p['pending_limit_break'] = {'fight_id':'test','candidate_ids':[]}
            p['avatars']['A_1001_5|9999'] = dict(aid='A_1001_5|9999',lv=1,slv=1)
            return p, {}
        def remove(p):
            del p['pending_limit_break'], p['avatars']['A_1001_5|9999']
            return p, {}
        for mutate in (grant, remove):
            self.store.atomic_update(self.auth['uid'], mutate)
            delta, _ = self.rpc()
            self.assertEqual(delta['base_revision'], self.revision)
            self.revision = delta['revision']
            profile.update(delta['changes'])
            for key in delta['removed']:
                del profile[key]
            for key, patch in delta['patches'].items():
                profile[key].update(patch['rows'])
                for iid in patch['deleted']:
                    del profile[key][iid]
            expected = self.store.state_snapshot(self.auth['uid'])['profile']
            compact_profile(expected)
            self.assertEqual(profile, expected)

    def test_session_calendar_and_merged_reads(self):
        full, friends = self.rpc('get_friends', include_mail_badge=True)
        self.assertFalse(friends['mail_badge'])
        self.revision = full['revision']
        self.store.send_mail(self.id(), 'test', {'gold': 1}, 'test-badge')
        self.assertTrue(self.rpc('get_friends', include_mail_badge=True)[1]['mail_badge'])
        _, ranks = self.rpc('get_rank_list', include_raids=True)
        self.assertEqual(ranks[7], self.rpc('get_arena_raids')[1])
        self.assertEqual(len(self.rpc('get_rank_list', legacy=True)[1]), 7)
        self.revision = self.rpc()[0]['revision']
        self.backend.clock.advance(86400)
        self.assertIn('profile', self.rpc()[0])
        login = self.store.login('other')
        self.auth = dict(uid=login['uid'], sessionid=login['sessionid'])
        self.revision = self.store.state_revision(login['uid'])
        self.assertEqual(self.rpc()[0]['profile']['uid'], login['uid'])
