"""Run a live campaign battle through the client's own result builder and back."""
import json
import sqlite3
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from gameplay_combat import GameplayCombat
from gateway import load_game_config
from manual_ability_sim import SkillCompleteBattle
from player_store import GameplayFault, PlayerStore
from prepared_config import SOURCE
from test_abyss_ui_104 import method

ROOT = Path(__file__).resolve().parents[1]


def native_finish(battle, result):
    source = (ROOT / 'client/src/stages/175_GameMap.as').read_text('utf-8')
    def units(side):
        return [{k: u[k] for k in ('aid', 'hp', 'hp_max', 'instance_id') if k in u}
                for u in result[side]]
    data = {key: battle[key] for key in ('fight_id', 'fight_kind', 'orgin_team_a', 'orgin_team_b')}
    payload = [data, units('team_a'), units('team_b'), result['winner']]
    script = 'const [data,own,foes,winner]=' + json.dumps(payload) + ';' + """
const SendServiceAMFFun={send_user_battle_finish:(done,request)=>console.log(JSON.stringify(request))};
const actor=u=>({hp:u.hp,toDataObj:()=>u});
const panel={re:{data},gameMapData:{id:'M_004_1'},diff:0,winner,
             team1List:own.map(actor),team2List:foes.map(actor)};
"""
    script += 'panel.submit=' + method(source, 'submitBattleFinish', '') + ';panel.submit();'
    sent = subprocess.run(['node'], input=script, cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if sent.returncode:
        raise AssertionError(sent.stderr[-1200:])
    return json.loads(sent.stdout)


class CampaignSummonScoreTest(unittest.TestCase):
    def test_two_survivors_cannot_unlock_three_star_sweeps_with_spiders(self):
        doc = load_game_config(SOURCE, prepared_metadata={})
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        store = PlayerStore(db, doc)
        uid = store.login('summoner')['uid']
        combat = GameplayCombat(store, doc)
        ids = ['A_1103_6|11', 'A_1036_6|12', 'A_1002_3|14']
        cid = 'M_004_1'
        def seed(p):
            p.update(lv=99, cid=cid, team=[ids+[None]*3, [None]*6, [None]*6])
            for i, iid in enumerate(ids):
                hero = dict(id=iid, aid=iid, lv=1, slv=1, phase=0, morph=0)
                if i < 2:
                    hero.update(lv=99, slv=10, battle_form='spec2', unlocked_forms=['spec2'])
                p['avatars'][iid] = hero
            return p, {}
        store.atomic_update(uid, seed)
        with patch('gameplay_combat.secrets.randbelow', return_value=410):
            battle = combat.dispatch(uid, 'user.pk_combat', dict(cid=cid, diff=0,
                team=[[iid, i, .34] for i, iid in enumerate(ids)]))
        result = SkillCompleteBattle(battle['orgin_team_a'], battle['orgin_team_b'],
                                     seed=battle['seed'], max_rounds=30, config=doc['cfg']).run()
        self.assertEqual(result['winner'], 1)
        self.assertFalse(any(u['hp'] > 0 for u in result['team_b']))
        self.assertEqual(sum(u['hp'] > 0 for u in result['team_a'][:3]), 2)
        self.assertTrue(any(u['hp'] > 0 for u in result['team_a'][3:]))
        request = native_finish(battle, result)
        request['actionID'] = 'claim'
        awarded = combat.dispatch(uid, 'user.pve_finish', request)
        self.assertEqual(awarded['combat_star'], 2)
        self.assertEqual(len(request['teams']['team_a']), 3)
        self.assertEqual(store.profile_raw(uid)['combat_score']['normal']['M_004'][1][0], 2)
        self.assertTrue(combat.dispatch(uid, 'user.pve_finish', request)['replayed'])
        with self.assertRaises(GameplayFault) as denied:
            combat.dispatch(uid, 'user.stage_sweep', dict(cid=cid, diff=0, times=1,
                                                         max_coin=0, actionID='sweep'))
        self.assertEqual(denied.exception.code, 'SweepLocked')
