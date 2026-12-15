"""Run the AIR profile sync methods against mutable UI state and reordered replies."""
import json
import re
import unittest

import test_playtest_client as harness
from test_roster_magic_103_client import method


@unittest.skipUnless(harness.NODE, 'Node is required for AS behavior checks')
class ProfileDeltaClientTests(unittest.TestCase):
    run_js = harness.PlaytestClientTests.run_js

    def test_immutable_baseline_and_receipt_order(self):
        file = '001_GlobalData.as'
        source = (harness.STAGES / file).read_text(encoding='utf-8')
        fields = json.loads(re.search(r'var _required:Array = (\[.*?\]);', source).group(1))
        script = '''
const assert=require('node:assert/strict');
const fields=JSON.parse(require('fs').readFileSync(0,'utf8'));
class ByteArray {
  writeObject(value){ this.value=structuredClone(value); }
  readObject(){ return structuredClone(this.value); }
}
const unit={$userData:{uid:'u'},$profileSyncUid:'',$profileSyncRevision:-1,
  $profileSyncAppliedEnvelope:null,$explorationArmyTeam:null,$campaignDraft:null,
  $campaignMap:null,$tempTeam:null,profileFields:null,
  normalizeAbyssSlots104(d){d.abyss_relic_slots=[d.as_equips[0].pop()];}};
'''
        for name, params in [('expandProfileDelta','sync'), ('rememberProfileFields','sync'),
                             ('isValidProfileSyncEnvelope','param1,param2=null'),
                             ('seedProfileSync','param1'), ('applyProfileSnapshot','param1'),
                             ('clientProfileRevision','uid'), ('isCurrentProfileSyncEnvelope','param1')]:
            script += method(file, name, params)
        script = re.sub(r'([\w.]+) is (?:int|uint|Number)', r'typeof \1 === "number"', script)
        script += '''
const profile=Object.fromEntries(fields.map(k=>[k,{}]));
Object.assign(profile,{uid:'u',team:[['hero']],avatars:{hero:{lv:3},gone:{}},
  pending_limit_break:{},as_equips:[[1,2,3,4,5,6,'relic']]});
unit.seedProfileSync({uid:'u',revision:1,profile,delta_ready:true});
assert.equal(unit.clientProfileRevision('u'),1);
assert.equal(unit.clientProfileRevision('other'),-1);
unit.$userData.avatars.hero.lv=90;
const delta={uid:'u',base_revision:1,revision:2,changes:{coin:20},patches:{},removed:[]};
assert(unit.isValidProfileSyncEnvelope(delta));
assert(unit.applyProfileSnapshot(delta));
assert.equal(unit.$userData.avatars.hero.lv,3);
assert.deepEqual(unit.$userData.abyss_relic_slots,['relic']);
assert.equal(delta.powerChanged,false);
assert.equal(delta.rosterChanged,false);
const ack={uid:'u',revision:2,unchanged:true};
assert(unit.isCurrentProfileSyncEnvelope(ack));
assert(!unit.applyProfileSnapshot(ack));
assert(!unit.isValidProfileSyncEnvelope(ack,'u'));
assert(!unit.isValidProfileSyncEnvelope({...ack,uid:'other'}));
assert(!unit.isValidProfileSyncEnvelope({...ack,revision:3}));
const patch={uid:'u',base_revision:2,revision:3,changes:{},removed:['pending_limit_break'],
  patches:{avatars:{rows:{hero:{lv:4}},deleted:['gone']}}};
assert(!unit.isValidProfileSyncEnvelope({...patch,base_revision:1}));
assert(unit.applyProfileSnapshot(patch));
assert(patch.powerChanged && patch.rosterChanged);
assert.deepEqual(unit.$userData.avatars,{hero:{lv:4}});
assert(!('pending_limit_break' in unit.$userData));
assert(!unit.applyProfileSnapshot(delta));
const gear={uid:'u',base_revision:3,revision:4,changes:{squad_equips:[]},patches:{},removed:[]};
assert(unit.applyProfileSnapshot(gear));
assert(gear.powerChanged && !gear.rosterChanged);
assert.deepEqual(unit.$userData.avatars,{hero:{lv:4}});
assert.equal(unit.$userData.coin,20);
assert.deepEqual(unit.$userData.abyss_relic_slots,['relic']);
console.log(JSON.stringify(unit.clientProfileRevision('u')));
'''
        self.assertEqual(self.run_js(script, fields), 4)
