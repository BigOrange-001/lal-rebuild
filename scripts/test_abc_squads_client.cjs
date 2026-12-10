// Run the pure parts of the checked-in AS3 logic in a stand-in for the native UI.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function extractMethods(file, names) {
    const source = fs.readFileSync(path.join(__dirname, '../client/src/stages', file), 'utf8');
    return names.map((name) => {
        const start = source.indexOf("function " + name + "(");
        assert.notEqual(start, -1, name);
        const body = source.indexOf('{', start);
        let depth = 1;
        let end = body + 1;
        while (depth > 0) {
            const char = source[end++];
            assert.ok(char, "Unterminated function " + name);
            if (char === '{') depth++;
            if (char === '}') depth--;
        }
        return source.slice(start, end)
            .replace(/\)\s*:\s*\w+\s*\{/g, ') {')
            .replace(/:\s*(?:Array|Object|String|Boolean|int|void|Avatar)\b/g, '')
            .replace(/\bas Array\b/g, '')
            .replace(/\bis Array\b/g, 'instanceof Array')
            .replace(/for each\(var (\w+) in ([^)]+)\)/g, 'for (var $1 of $2)');
    }).join('\n');
}

const context = vm.createContext({ int: (n) => Number(n) | 0 });
const run = (source) => vm.runInContext(source, context);
run(extractMethods('001_GlobalData.as', ['normalizeAbyssSlots104', 'heroSquadIndex', 'equippedSquadIndex']));
run(extractMethods('170_GlobalFunction.as', ['isEquipUsedByOtherSquad', 'getHeroSquadIndex', 'changeDNteam']));
run(extractMethods('180_PanelPVEembattle.as', ['coversCampaignLanes', 'startCampaign']));
run(extractMethods('175_GameMap.as', ['applyCampaignFormation', 'campaignFormation']));
run(`
    var $userData = {
        attrs: { team_num: 1 },
        team: [['a','b'], ['c','d','e'], ['f','g']],
        squad_equips: [
            [['gear-a',null,null,null,null,null,'relic-a']],
            [['gear-b',null,null,null,null,null,'relic-b']],
            [['gear-c',null,null,null,null,null,'relic-c']]
        ]
    };
    var GlobalData = {$userData, heroSquadIndex, equippedSquadIndex, $isNoFriendToPVE: true};
    normalizeAbyssSlots104($userData);
`);
assert.equal(run('$userData.as_equips[0].length'), 6);
assert.equal(run('$userData.as_equips[0][0]'), 'gear-b');
assert.equal(run('$userData.abyss_relic_slots[0]'), 'relic-b');
assert.equal(run('$userData.squad_equips[1][0].length'), 7);
assert.equal(run('heroSquadIndex("f")'), 2);
assert.equal(run('isEquipUsedByOtherSquad("relic-a", 1)'), true);
assert.equal(run('isEquipUsedByOtherSquad("gear-b", 1)'), false);
run('$userData.attrs.team_num = 2; normalizeAbyssSlots104($userData)');
assert.equal(run('$userData.as_equips[0][0]'), 'gear-c');
assert.equal(run('$userData.abyss_relic_slots[0]'), 'relic-c');
assert.equal(run('coversCampaignLanes([["a",0],["b",1]], 2)'), true);
assert.equal(run('coversCampaignLanes([["a",0],["b",0]], 2)'), false);

run(`
    var mCampaign = { stage: {id: 'M_040_1', waves: [{line:[2]}, {line:[3]}]}, order: [2,1] };
    var mWaveIndex = 0;
    var mAssistWave = 0;
    var mWaveFormations = [null, [['c',0,.2],['d',1,.2],['e',2,.2]]];
    var GameMap = {currentMap: {campaignFormation: () => [['f',0,.2],['g',1,.2]]}};
    var dispatches = [];
    var notices = [];
    GlobalData.$mEventDispatcher = {dispatchEventWith: (type) => dispatches.push(type)};
    var LayoutUIAnimation = { getOnlyExample: () => ({popWords: (text) => notices.push(text)}) };
    function changeCampaignWave(index) { mWaveIndex = index; }
    startCampaign();
`);
assert.equal(run('dispatches.join(",")'), 'stage_game');
assert.equal(run('GlobalData.$campaignDraft.cid'), 'M_040_1');
assert.equal(run('GlobalData.$campaignDraft.order.join(",")'), '2,1');
assert.equal(run('GlobalData.$campaignDraft.formations[1][2][1]'), 2);
assert.equal(run('GlobalData.$campaignDraft.assist'), null);
run('mWaveFormations[1] = [["c",0,.2]]; startCampaign();');
assert.equal(run('dispatches.length'), 1);
assert.equal(run('notices.length'), 1);
assert.equal(run('mWaveIndex'), 1);
run(`
    var savedTeam;
    var savedNodes;
    var Tools = {strIsNull: (value) => !value};
    var GlobalFunction = {getTeamLeaderShip: (members) => members.filter(Boolean).length, getLeaderShip: () => 5};
    var SendAndSelect = {checkRepeat: () => false};
    var GlobalLanguageStr = {getLanguageStr: (code) => code};
    function Avatar() { this.getLeadership = () => 1; this.clear = () => {}; }
    function popError() {}
    function check_dn_had_avatarID(id) { return -1; }
    function formateTeamToObj() {}
    function copyDnSaveTeam(value) { return value.map(row => row.slice()); }
    function copyDnSaveNodes(value) { return JSON.parse(JSON.stringify(value)); }
    function sendFixTeamWithRollback() {
        savedTeam = copyDnSaveTeam($userData.team);
        savedNodes = copyDnSaveNodes($userData.attrs.dn);
    }
    $userData.attrs.dn = {"1":[1,null], "2":[1,"bench"], "3":[1,null]};
`);
assert.equal(run('changeDNteam("1","c")'), true);
assert.equal(run('savedTeam[1][0]'), 'd');
assert.equal(run('savedTeam[1].includes("c")'), false);
assert.equal(run('savedNodes[1][1]'), 'c');
assert.equal(run('changeDNteam("2","g")'), true);
assert.equal(run('savedTeam[2][1]'), 'bench');
assert.equal(run('savedNodes[2][1]'), 'g');
assert.equal(run('changeDNteam("3","a")'), false);

run(`
    $userData.team = [['a','b'], ['c','d','e'], ['f','g']];
    mWaveIndex = 0;
    GlobalData.$isNoFriendToPVE = false;
    mWaveFormations[1] = [['c',0,.2],['d',1,.2],['e',2,.2]];
    startCampaign();
`);
assert.equal(run('dispatches.length'), 2);
assert.equal(run('GlobalData.$campaignDraft.assist'), null);

run(`
    var myList = [];
    var teamMyList = [
        {id:"a",indexID_s:0,actionNum:0},
        {id:"b",indexID_s:1,actionNum:1},
        {id:"e",indexID_s:2,actionNum:2}
    ];
    var mArr_drag = ['a','b','e','helper'];
    var friendAvatar = {id:"helper",actionNum:3};
    GlobalData.$tempHelpAvatar = {uid:"account",isF:1};
    var rendered = [];
    function clearAvatarList() { rendered = []; }
    function initAvatar() { rendered = myList.filter(Boolean).map(row => row[0]); }
    function getLaneCount() { return 2; }
    function autoPos() {}
    applyCampaignFormation([["a",0,.2], null, ["e",1,.2], null, null, null]);
    var restoredWithoutHelper = campaignFormation();
    var restoredUnits = rendered.join(",");
    // Native dragging uses actionNum both for the renderer and the board row.
    var surviving = teamMyList[2];
    var dragged = mArr_drag[surviving.actionNum];
    myList[surviving.actionNum] = [dragged,0,.35];
`);
assert.equal(run('restoredUnits'), 'a,e');
assert.equal(run('restoredWithoutHelper[5]'), null);
assert.equal(run('myList[1]'), null);
assert.equal(run('dragged'), 'e');
assert.equal(run('campaignFormation()[2][2]'), .35);
run('applyCampaignFormation([["a",0,.2],null,["e",1,.2],null,null,["helper-card",1,.2,"account",1]]);');
assert.equal(run('rendered.join(",")'), 'a,e,helper');
assert.equal(run('campaignFormation()[5].join(",")'), 'helper,1,0.2,account,1');
console.log('ABC equipment mirrors, campaign requests, Destiny transfers, and restored formations passed.');
