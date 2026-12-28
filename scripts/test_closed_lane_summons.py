"""Exercise the client lane-close/settlement path without Flash rendering."""
import json
import re
import subprocess
import unittest

from test_avatar_passive import NODE, ROOT, method_body


HARNESS = r'''
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {methods, avatar} = JSON.parse(fs.readFileSync(0, 'utf8'));
const GameMapConfig = {lineOffset: 1200, LINE_POS: 3000};
const GlobalData = {$isPVE: false, $userData: {}};
const int = Math.trunc;
const queued = [];
const GameMapLayer = {gl: {delayCall(fn) { queued.push(fn); }, closeLine() {}}};
const unit = (line, type = 1, summon = false, rooted = false) => ({
    line, hp: 1, isManualSummonUnit: summon,
    getEffectiveActionType() { return type; },
    reline(lane, pos, offset, a, b, forced) { if (!rooted || forced) this.line = lane; },
    deadFast() {},
});
function map(a, b, wins) {
    const state = {
        gameMapData: {line: wins.length, win: [-3]}, winnerList: wins, winner: 0,
        relineList: wins.map(() => 0), currentAvatar: null, actionDelay: 0,
        getLineAliveList(team, line = -1) {
            return (team === 1 ? a : b).filter(u => u.hp > 0 && (line < 0 || u.line === line));
        },
        autoPos() {}, autoSort() {}, nextAction() {}, endFight() { state.ended = true; },
    };
    for (const [name, [params, body]] of Object.entries(methods))
        state[name] = new Function(...params, `with (this) { ${body} }`).bind(state);
    return state;
}

// A native stationary summon on an already-closed lane must not keep its side alive.
const stationary = unit(0, 3);
const winner = unit(1);
const finished = map([stationary], [winner], [2, 0]);
finished.endAction();
assert.equal(stationary.hp, 0);
assert.equal(finished.winner, 2);
assert.equal(finished.ended, true);

// A rooted mobile fighter transfers, while a stranded summoned object is retired.
const rooted = unit(0, 1, false, true);
const anchored = unit(0, 3, true);
const activeSummon = unit(1, 3, true);
const continuing = map([rooted, anchored, activeSummon], [unit(1)], [0, 0]);
assert.equal(continuing.checkLineLose(2, 0), true);
continuing.endAction();
assert.equal(rooted.line, 1);
assert.equal(anchored.hp, 0);
assert.equal(activeSummon.hp, 1);
assert.equal(continuing.winner, 0);

// Final-lane settlement still runs when there is no lane to transfer to.
const trophy = unit(1, 3, true);
const lastLane = map([unit(1), trophy], [], [2, 0]);
assert.equal(lastLane.checkLineLose(2, 1), true);
lastLane.endAction();
assert.equal(trophy.hp, 0);
assert.equal(lastLane.winner, 1);
assert.equal(lastLane.ended, true);

// Use the actual Avatar movement gate and turn entry, including the case
// where the original transfer was missed and the lane is already closed.
const noop = () => {};
const GameMap = {actionDelay: 0};
const DisplayTools = {getAttrs: () => ({}), formatAttrs: noop};
function Tween() { this.scaleTo = this.fadeTo = noop; }
const trace = noop;
Object.assign(GameMapLayer.gl, {addTween: noop, juggler: {removeTweens: noop}});
for (const mode of ['normal', 'legacy', 'missed']) {
    const shots = [], departures = [];
    const v = Object.assign(unit(0, 2), {
        team: 1, otherTeam: 2, pos: 1050, offset: 0, fightRes: {}, buffs: {}, skin2: {},
        abilityState: {empyreanChannel: 18}, abilitySerial: 0, manualFocusTarget: null,
        isLeader: false, camilleWild: false, skill0: null, skill1: null, skill2: null, skillB: null,
        getScale: () => 1, linkHidden107: () => false, mundoPassive: noop, skin2Moved: noop, rangedMoved106: noop,
        skinReworkMoved: noop, rakanAid: noop, refreshReline: noop, rakanSlide: noop,
        summitAction: noop, summitPreAction: noop,
        summitDeparture(from, pos) { departures.push([from, this.line]); },
        laughingBatmanAction: noop, camilleAction: noop, champKaisaAction: noop,
        advanceManualOwnerAction: noop, refreshIcon: noop, sennaTryDawn: noop,
        kaisaTryCaptain104: noop, getTeamHp: noop, laughingBatmanShield: noop,
        emitModEvent: noop, ftaRenekPreControl106: noop, ftbPreControl106: noop,
        checkBuffOfSkillB: noop, heroFxStop106: noop,
        abilityTurnStart() { this.empyreanTurn(); return true; },
        empyreanPierce(power) { shots.push([this.line, power]); },
    });
    for (const [name, [params, body]] of Object.entries(avatar))
        v[name] = new Function(...params, 'with (this) {' + body + '}').bind(v);
    const m = GameMap.currentMap = map([v], [unit(1), unit(2)], [0, 0, 0]);
    m.startAction = noop;
    m.getAliveList = m.getLineAliveList;
    v.reline(1);
    assert.equal(v.line, 0, 'charging still blocks voluntary movement');
    assert.equal(m.checkLineLose(2, 0), true);
    if (mode === 'normal') m.endAction();
    if (mode === 'legacy') v.reline(1, -2147483648, 0, 2, 0);
    if (mode !== 'missed') assert.equal(v.line, 1, mode);
    assert.equal(v.abilityState.empyreanChannel, 18);
    v.checkAction();
    assert.deepEqual(departures, [[0, 1]], mode);
    assert.deepEqual(shots, [[1, 18]], mode);
    assert.equal(v.pos, 3000);
    assert.equal(v.abilityState.empyreanChannel, undefined);
}
'''


@unittest.skipUnless(NODE, 'Node is needed for the ActionScript control-flow harness')
class ClosedLaneSummonTests(unittest.TestCase):
    def test_cleanup_transfer_and_settlement(self):
        source = (ROOT / 'client/src/stages/175_GameMap.as').read_text(encoding='utf-8')
        signatures = {
            'checkLineLose': ['param1', 'param2'], 'relineAvatar': ['param1', 'param2'],
            'retireClosedLineSummons': [], 'hasFightingUnits': ['team'], 'checkWin': [],
            'signLineWin': ['param1', 'param2'], 'getNaerestFightLine': ['param1'],
            'isEnd': ['param1 = -1'], 'endAction': [],
        }
        methods = {name: (params, re.sub(r'for each\s*\(((?:var )?\w+) in ', r'for(\1 of ',
                                        method_body(source, name)))
                   for name, params in signatures.items()}
        source = (ROOT / 'client/src/stages/137_Avatar.as').read_text(encoding='utf-8')
        avatar = {}
        for name in ('reline', 'checkAction', 'empyreanTurn', 'empyreanInterrupt'):
            params = re.search(r'function ' + name + r'\(([^)]*)\)', source).group(1)
            args = re.sub(r':\w+', '', params).split(',') if params else []
            body = re.sub(r'for each\s*\(((?:var )?\w+) in ', r'for(\1 of ', method_body(source, name))
            avatar[name] = (args, body)
        result = subprocess.run([NODE, '-e', HARNESS], input=json.dumps(dict(methods=methods, avatar=avatar)),
                                capture_output=True, text=True, encoding='utf-8', timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
