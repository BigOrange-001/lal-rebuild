"""Execute the client branches that differ from the simulator's infrastructure."""
import re
import subprocess
from pathlib import Path
from unittest import TestCase

from test_skin_revision_native_104 import balanced


ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / 'client/src'


def method(source, name):
    signature = re.search(rf'function {name}\((.*?)\)\s*:\s*\w+\s*\{{', source, re.S)
    start = signature.end() - 1
    body = source[start + 1:balanced(source, start)]
    args = re.sub(r':\w+', '', signature[1])
    body = re.sub(r'(\bvar \w+):(?:Vector\.<\w+>|\w+|\*)', r'\1', body)
    body = re.sub(r'new Vector\.<\w+>\(\)', '[]', body)
    body = re.sub(r'\s+as\s+Avatar', '', body)
    body = re.sub(r'function\((\w+):Avatar\):void', r'function(\1)', body)
    body = body.replace('for each(', 'for(')
    body = re.sub(r'\b(attack|foe|target) in ', r'\1 of ', body)
    return f'function {name}({args}) {{\n{body}\n}}'


class FighterTankNativeTests(TestCase):
    def test_dominus_expiry_scoped_taunt_and_legacy_true_damage(self):
        a, b, c = ((CLIENT / f'fighter_tank_{part}_106.aspart').read_text(encoding='utf8') for part in 'abc')
        dominus = re.search(r'abilityState\.ftaDominus = (\{[^\n]+\});', a)[1]
        setup = r'''
const assert = require('node:assert/strict');
const int = Math.trunc;
let hpMax = 1300, hp = 1220, manualOwnerActionSerial = 4, refreshes = 0;
let bonus = 300, action = [0,0,0,0,.3,1.4,.35], effect = 'FX';
const abilityState = {};
const queueVitalBar104 = () => ++refreshes;
const camilleWild = false;
const near = {pos:90,hp:20,buffs:{taunt:true}};
const rammus = {pos:190,hp:40,buffs:{}};
let pos = 100, targets = [near,rammus];
const sixStarLane105 = () => targets.slice();
const ftcTauntTarget106 = () => rammus;
let legacy = true, hit;
const trueSkillCoefficient104 = ratio => legacy ? ratio / 0.3 : ratio;
const ftHit106 = (target,ratio,type,effect,bonus,raw) => (hit = {ratio,type,raw});
'''
        tests = r'''
manualOwnerActionSerial = 8;
for (const key in abilityState)
  if (abilityState[key].until !== undefined && manualOwnerActionSerial > abilityState[key].until)
    delete abilityState[key];
ftaTurn106();
assert.equal(hpMax, 1000);
assert.equal(hp, 1000);
assert.equal(refreshes, 1);
assert.equal(abilityState.ftaDominus, undefined);
assert.equal(ftbCurrentTarget106(300), rammus);
targets = [near];
assert.equal(ftbCurrentTarget106(100), near);
ftcStrike106(near, 4.2, 3, effect);
assert.ok(Math.abs(hit.ratio * 0.3 - 4.2) < 1e-10);
legacy = false;
ftcStrike106(near, 4.2, 3, effect);
assert.equal(hit.ratio, 4.2);
'''
        source = '\n'.join([setup, f'abilityState.ftaDominus = {dominus};', method(a, 'ftaTurn106'),
                            method(b, 'ftbCurrentTarget106'), method(c, 'ftcStrike106'), tests])
        result = subprocess.run(['node'], input=source, text=True, encoding='utf8', capture_output=True, cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_native_attack_scaling_and_guard_apply_to_separate_components(self):
        common = (CLIENT / 'fighter_tank_common_106.aspart').read_text(encoding='utf8')
        avatar = (CLIENT / 'stages/137_Avatar.as').read_text(encoding='utf8')
        damage_lines = [line.strip() for line in avatar.splitlines()
                        if line.strip().startswith(('var directMultiplier:Number', 'var fighterExtra:int'))]
        self.assertEqual(len(damage_lines), 2)
        damage = '\n'.join(damage_lines).replace(':Number', '').replace(':int', '')
        setup = r"""
const assert = require('node:assert/strict');
const int = Math.trunc;
const hp = 100;
const target = {hp:100};
const GameMapConfig = {LINE_POS:3000};
const attack = {owner:globalThis,hitSerial:0};
const currentAbilityAttack = () => attack;
let raw;
const attackAimList = (...args) => { raw = args[11]; ++attack.hitSerial; };
const ftExtraDamage106 = () => 200;
const param7 = {}, param4 = 1, derivedDamage104 = false, dotKind = '';
const abyssOrigin104 = '';
let guard = 0;
const abilityDirectMultiplier = () => guard;
"""
        cases = r"""
assert.equal(ftHit106(target, 1.2, 1, 'FX'), true);
assert.equal(raw, -1);
assert.equal(ftHit106(target, 1, 1, 'FX', 0, 300), true);
assert.equal(raw, 300);
assert.equal(guardedBonus(), 0);
guard = 0.45;
assert.equal(guardedBonus(), 90);
"""
        source = '\n'.join([setup, method(common, 'ftHit106'),
                            f'function guardedBonus() {{ {damage} return fighterExtra; }}', cases])
        result = subprocess.run(['node'], input=source, text=True, encoding='utf8', capture_output=True, cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_nested_context_cannot_restart_an_interrupted_casters_damage(self):
        common = (CLIENT / 'fighter_tank_common_106.aspart').read_text(encoding='utf8')
        setup = r'''
const assert = require('node:assert/strict');
const owner = {}, responder = {};
const abilityContexts = [{owner, ftMoveInterrupted106:true}];
'''
        cases = r'''
abilityContexts.push({owner});
assert.equal(ftCastInterrupted106.call(owner), true);
abilityContexts.push({owner:responder});
assert.equal(ftCastInterrupted106.call(responder), false);
abilityContexts.length = 0;
assert.equal(ftCastInterrupted106.call(owner), false);
'''
        result = subprocess.run(['node'], input='\n'.join([setup, method(common, 'ftCastInterrupted106'), cases]),
                                text=True, encoding='utf8', capture_output=True, cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
