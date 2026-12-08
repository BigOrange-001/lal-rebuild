"""Exercise the client's captain skill with open and settled lanes."""
import json
import subprocess
import unittest

from test_avatar_passive import NODE, ROOT
from test_summon_panel_103_client import translated


HARNESS = r'''
const assert = require('node:assert/strict');
const {avatar, map, scenario} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const int = Math.trunc;
const GameMapLayer = {isFastest: scenario.fastest ?? true};
const GameMapConfig = {SUMMON_POS: 500, LINE_POS: 3000, offsetToPixel: x => x, posToPixel: x => x};
class Tween {
    scaleTo() {}
    fadeTo() {}
    animate() {}
}
const GlobalData = {$mConfig_simple: {skill_effect_radius_scale: 1.4}};
const bats = [];
const kind = scenario.kind || 'car';
const action = ['manual_ability', 'laughing_batman_' + kind, 1, '', ...(
    kind === 'car' ? [1.75, .50, 3, 'A_2901225_6'] : [4000, 1, 300, 4.44])];
const attach = (target, methods) => {
    for (const [name, [params, body]] of Object.entries(methods)) {
        target[name] = new Function(...params, `with (this) { ${body} }`);
    }
};
class Avatar {
    constructor(id) { this.id = id; }
    goFight(team, line) { this.line = line; }
    inheritSummonPanel(owner, ratio) { return true; }
    addBuff() {}
}
const team = scenario.team || 1;
const foes = (scenario.foes || scenario.winners.flatMap((winner, line) => winner ? [] : [[line, 1800]]))
    .map(([line, pos], abilityIndex) => ({line, pos, hp: 100, offset: 0, abilityIndex}));
const battle = {
    winner: 0, winnerList: scenario.winners,
    gameMapData: {line: scenario.winners.length},
    getAliveList(whichTeam) { return whichTeam === team ? [owner] : foes; },
    addAvatar(bat, team, line, pos) {
        assert.equal(bat.line, line);
        bats.push(bat);
    },
};
attach(battle, map);
const GameMap = {currentMap: battle, actionDelay: 0};
const pending = [];
let deathAnimation = null;
let ended = false;
const layer = {
    delayCall(callback, time) { pending.push([time, callback]); },
    addTween() {},
    juggler: {removeTweens() { deathAnimation = null; }},
};
battle.endAction = () => { ended = true; };
const owner = {
    line: scenario.origin, hp: 100, lv: 60, pos: 1500, team, otherTeam: 3 - team,
    camilleWild: false, buffs: {}, abilityState: {}, offset: 0,
    resolveAreaImpact106(targets, impact) { targets.forEach(impact, this); },
    heroFx106() {}, addBuff() {}, getScale() { return 1; }, fightRes: {visible: true},
    dead() {
        assert.equal(this.hp, 0);
        layer.delayCall(() => {
            if (GameMapLayer.isFastest) this.fightRes.visible = false;
            else deathAnimation = () => { this.fightRes.visible = false; };
        }, GameMap.actionDelay);
    },
    skinBondNumber104(k, fallback = 0) { return fallback; },
    abilityDash(foe) { assert.equal(foe, foes[1]); },
    abilityHit(foe, coefficient, damageType) {
        if (scenario.closeOnHit) {
            foe.hp = 0;
            battle.winnerList[foe.line] = 1;
        }
        if (kind === 'explosion') {
            assert.equal(coefficient, 4.44);
            assert.equal(damageType, 2);
            foe.hp -= 20;
        }
    },
};
attach(owner, avatar);
assert.equal(owner.laughingBatmanCast(kind, {skills: [action]}), true);
if (kind === 'car') assert.deepEqual(bats.map(bat => bat.line), scenario.expected);
else {
    assert.deepEqual(foes.map(foe => foe.hp), scenario.expected);
    assert.equal(owner.hp, 0);
    owner.finishAction(layer, battle);
    pending.sort((a,b) => a[0]-b[0]).forEach(([,callback]) => callback());
    if (deathAnimation) deathAnimation();
    assert.equal(owner.fightRes.visible, false);
    assert.equal(ended, true);
    assert.equal(owner.laughingBatmanCanCast('explosion'), false);
}
'''


@unittest.skipUnless(NODE, 'Node is required for the actual ActionScript methods')
class LaughingBatmanClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        avatar = (ROOT / 'client/src/stages/137_Avatar.as').read_text(encoding='utf-8')
        game_map = (ROOT / 'client/src/stages/175_GameMap.as').read_text(encoding='utf-8')
        avatar_methods = {
            'laughingBatmanAction': ['skill', 'ability'], 'laughingBatmanCanCast': ['kind'],
            'laughingBatmanSpawn': ['aid', 'lane', 'ratio', 'lifetime'],
            'laughingBatmanCast': ['kind', 'skill'], 'abilityAllEnemies': [],
            'sixStarLane105': ['distance = 3000', 'front = false', 'forward = false'],
            'abilityCandidates': ['whichTeam', 'lane', 'position', 'distance', 'maximum', 'heroOnly = false',
                                  'order = "nearest"', 'excluded = null', 'forward = false'],
            'abilityEnemies': ['distance', 'center = null', 'maximum = 1', 'heroOnly = false',
                               'order = "nearest"', 'excluded = null', 'forward = false'],
            'skillAreaRadius': ['value'],
        }
        map_methods = {'getLaneCount': [], 'isEnd': ['param1 = -1'], 'getNaerestFightLine': ['param1']}
        cls.methods = dict(
            avatar={name: (params, translated(avatar, name).replace('function(a:Avatar,b:Avatar)', 'function(a,b)'))
                    for name, params in avatar_methods.items()},
            map={name: (params, translated(game_map, name)) for name, params in map_methods.items()},
        )

        ending = 'GameMap.actionDelay = Math.max(GameMap.actionDelay,0.3);'
        turn = translated(avatar, 'checkAction')
        cls.methods['avatar']['finishAction'] = (
            ['_gl', '_currentMap'], 'var _fun;\n' + ending + turn.rsplit(ending, 1)[1])

    def run_scenario(self, scenario):
        result = subprocess.run([NODE, '-e', HARNESS], input=json.dumps(dict(self.methods, scenario=scenario)),
                                capture_output=True, text=True, encoding='utf-8', timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_captain_summons_in_open_lanes(self):
        scenarios = (
            dict(winners=[0], origin=0, expected=[0, 0, 0]),
            dict(winners=[1, 0, 2], origin=1, expected=[1, 1, 1]),
            dict(winners=[0, 2, 0], origin=2, expected=[0, 2, 2]),
            dict(winners=[0, 0, 0], origin=1, expected=[0, 1, 2]),
            dict(winners=[1, 0, 2], origin=0, expected=[1, 1, 1]),
            dict(winners=[0, 0, 2], origin=0, closeOnHit=True, expected=[1, 1, 1]),
            dict(winners=[0], origin=0, closeOnHit=True, expected=[]),
        )
        for scenario in scenarios:
            with self.subTest(scenario=scenario):
                self.run_scenario(scenario)

    def test_explosion_hits_all_enemies_in_scaled_radius(self):
        for team, direction, fastest in ((1, -1, False), (1, -1, True), (2, 1, False), (2, 1, True)):
            with self.subTest(team=team, fastest=fastest):
                self.run_scenario(dict(kind='explosion', winners=[0, 0], origin=1, team=team, fastest=fastest,
                                       foes=[(1, 1500 + direction * 420), (1, 1500),
                                             (1, 1500 + direction * 421), (0, 1500)],
                                       expected=[80, 80, 100, 100]))

    def test_janna_dodge_aura_doubles_once_for_batman(self):
        avatar_src = (ROOT / 'client/src/stages/137_Avatar.as').read_text(encoding='utf-8')
        methods = {
            name: (params, translated(avatar_src, name))
            for name, params in (
                ('laughingBatmanAction', ['skill', 'ability']),
                ('laughingBatmanSecondary', ['value']),
                ('rangedFlee106', ['value']),
                ('getFlee', []),
            )
        }
        script = r'''
const assert = require('node:assert/strict');
const methods = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const int = Math.trunc;
const Tools = {toInt: v => int(Number(Number(v).toFixed(5)))};
const GameMap = {currentMap: {}};
const Buff = {};
const batman = {
  flee: 1000, hpMax: 100000, initializingFightAttributes: false, camilleWild: false,
  buffs: {}, abilityState: {},
  skillB: {skills: [['manual_ability', 'laughing_batman_armor', 1, '', 2.0]]},
  getManualBattleStack() { return 0; },
  teamTalentFlat() { return 0; },
  ftbFleeStat106(v) { return v; },
  ftcFlee106(v) { return v; },
  djAura106() { return 0; },
  rangedWind106() { return true; },
};
for (const [name, [params, body]] of Object.entries(methods)) {
  batman[name] = new Function(...params, `with (this) { ${body} }`);
}
// 1000 * 2 (batman base) + 3000 * 2 (Janna aura) = 8000 (not 4000 or 10000).
assert.equal(batman.getFlee(), 8000);
batman.camilleWild = true;
// Wild suppresses secondary multiplier -> 1000 + 3000 = 4000.
assert.equal(batman.getFlee(), 4000);
'''
        result = subprocess.run([NODE, '-e', script], input=json.dumps(methods),
                                capture_output=True, text=True, encoding='utf-8', timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
