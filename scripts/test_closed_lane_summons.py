"""Exercise the client lane-close/settlement path without Flash rendering."""
import json
import re
import subprocess
import unittest

from test_avatar_passive import NODE, ROOT, method_body


HARNESS = r'''
const assert = require('node:assert/strict');
const fs = require('node:fs');
const methods = JSON.parse(fs.readFileSync(0, 'utf8'));
const GameMapConfig = {lineOffset: 1200};
const GlobalData = {$isPVE: false};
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
        result = subprocess.run([NODE, '-e', HARNESS], input=json.dumps(methods),
                                capture_output=True, text=True, encoding='utf-8', timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
