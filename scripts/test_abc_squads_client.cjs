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
            .replace(/:\s*(?:Array|Object|String|Boolean|int|void|Avatar|Event|LOL_Scale9Button|Quad|TextField|ItemEquip|Sprite)\b/g, '')
            .replace(/\bas Array\b/g, '')
            .replace(/\bis Array\b/g, 'instanceof Array')
            .replace(/for each\(var (\w+) in ([^)]+)\)/g, 'for (var $1 of $2)');
    }).join('\n');
}

const context = vm.createContext({ int: (n) => Number(n) | 0 });
const run = (source) => vm.runInContext(source, context);
run(extractMethods('001_GlobalData.as', ['normalizeAbyssSlots104', 'heroSquadIndex', 'equippedSquadIndex', 'activeSquad', 'squadName']));
run(extractMethods('170_GlobalFunction.as', ['isEquipUsedByOtherSquad', 'getHeroSquadIndex', 'changeDNteam']));
run(extractMethods('180_PanelPVEembattle.as', ['coversCampaignLanes', 'startCampaign']));
run(extractMethods('175_GameMap.as', ['applyCampaignFormation', 'campaignFormation']));
run(extractMethods('028_PanelCenterMain.as', ['refreshSquadButtons', 'onUpdateHomeTeamStats']));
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
run(`
    var mSquadButtons = {
        children: [],
        addChild(button) { this.children.push(button); },
        removeChildren() { this.children = []; }
    };
    var mPanelTeamSet = { update() {} };
    function LOL_Scale9Button(label, width, height, skin, highlight = true, autoDispose = true) {
        Object.assign(this, {label, skin, autoDispose, drawn: true});
        this.addEventListener = (type, handler) => { this.trigger = handler; };
    }
    function selectSquad() {}
    function homeLeavesStage() {
        // The native button clears its background and text on removedFromStage by default.
        for (const button of mSquadButtons.children) {
            if (button.autoDispose) button.drawn = false;
        }
    }
    GlobalData.activeSquad = activeSquad;
    GlobalData.squadName = squadName;
    Tools.formateNum = String;
    GlobalFunction.getSquadPower = (index) => $userData.team[index].filter(Boolean).length * 100;
    GlobalFunction.uiButton = (label, width, height, kind, parent) => {
        const button = new LOL_Scale9Button(label, width, height, kind);
        parent.addChild(button);
        return button;
    };
    $userData.team = [['a','b'], ['c'], []];
    $userData.attrs.team_num = 0;
    refreshSquadButtons();
    homeLeavesStage();
`);
assert.equal(run('mSquadButtons.children.filter(button => button.drawn).length'), 3,
    'Returning to a cached homepage must not leave disposed buttons');
run(`
    $userData.team = [['a'], ['c','d'], []];
    $userData.attrs.team_num = 1;
    onUpdateHomeTeamStats(null);
`);
assert.equal(run('mSquadButtons.children.map(button => button.label).join(",")'), 'A队 100,B队 200,C队 0');
assert.equal(run('mSquadButtons.children.filter(button => button.skin === "UI_btn_enterGame_0_0000")[0].name'), '1');
assert.equal(run('mSquadButtons.children.every(button => button.trigger === selectSquad)'), true);

run(extractMethods('187_PanelTeamListInfo.as', ['getTeamData', 'UPDATE_PANELINFO']));
run(extractMethods('143_LOL_DetailAvatar.as', ['updatePower', 'updateEquip']));
run(`
    var _index = 0;
    var detailHero;
    var _detailAvatar = {bind(avatar) { detailHero = avatar.id; }, updatePower};
    function checkGuide() {}
    function updateAvatar() {}
    $userData.avatars = {a: {name: '安妮'}, b: {name: '盖伦'}, c: {name: '艾希'}, replacement: {name: '赵信'}};
    $userData.team = [['a'], ['b'], ['c']];
    $userData.attrs.team_num = 1;
    GlobalData.$tempTeamSelect = getTeamData(0);
    GlobalData.$tempTeamPowerTemp = 200;
    GlobalFunction.getSquadPower = (index) => [900, 250, 500][index];
    GlobalLanguageStr.getLanguageStr = () => '战力';
`);
assert.equal(run('getTeamData(0).name'), '盖伦');
assert.equal(run('getTeamData(1).id'), undefined);
run('$userData.team[1][0] = "replacement"; UPDATE_PANELINFO({data: {id: "a"}});');
assert.equal(run('detailHero'), 'replacement');
assert.equal(run('GlobalData.$tempTeamPowerTemp'), 250);
assert.equal(run('notices.at(-1)'), '战力[+50]');
run('$userData.attrs.team_num = 2');
assert.equal(run('getTeamData(0).name'), '艾希');

run(`
    $userData.attrs.team_num = 1;
    $userData.as_equips = [['other-slot-gear'], []];
    $userData.my_equips = {'other-slot-gear': {}};
    GlobalData.$tempTeamSelect = {indexID_s: 0};
    GlobalData.$mConfig = {system_simple: {equip_show: [1,1,1,1,1,1]}};
    var _type = 'show_type_team';
    var _data = {indexID_s: 1};
    var _avatar = null;
    var _icon = {y: 300};
    var _topXY = {y: 0, height: 70};
    var _width = 640;
    var _euqipMain = {children: [], addChild(child) { this.children.push(child); }};
    var StarlingTools = {removeChildrenClear(container) { container.children = []; }};
    var mTxt_destiny = {reInit() {}};
    var RELIC_SLOT_TOP_GAP_104 = 70;
    var PanelActivityExploration = {createRelicSlotView104: slot => ({slot})};
    function setDestinyTxts() {}
    function ItemEquip() {}
    updateEquip();
`);
assert.equal(run('_euqipMain.children.filter(item => item.data && item.data.id === null).length'), 6);
assert.equal(run('_euqipMain.children.at(-1).slot'), 1);

const badgeSource = fs.readFileSync(path.join(__dirname, '../client/src/stages/186_ItemAvatarForTeam.as'), 'utf8');
const palette = badgeSource.match(/SQUAD_COLORS:Array\s*=\s*(\[[^\]]+\])/)[1];
run(extractMethods('186_ItemAvatarForTeam.as', ['showSquadBadge']));
run(`
    var SQUAD_COLORS = ${palette};
    var W_H_MAX = 104;
    var badge = {children: [], addChild(child) { this.children.push(child); }, showSquadBadge};
    function addChild(child) { badge.addChild(child); }
    function Quad(width, height, color) { Object.assign(this, {width, height, color}); }
    GlobalFunction.uiText = (text, size, color, align, width, height, target, x, y) => {
        const label = {text, size, color, align, width, height, x, y};
        target.addChild(label);
        return label;
    };
    [0, 1, 2].forEach(index => badge.showSquadBadge(index));
    var labels = badge.children.filter(child => child.text);
`);
assert.equal(run('labels.map(label => label.text).join("")'), 'ABC');
assert.equal(run('new Set(labels.map(label => label.color)).size'), 3);
assert.equal(run('labels.every(label => label.bold && label.size > 16 && label.x + label.width === 100 && label.y === 3)'), true);
console.log('ABC equipment mirrors, campaign requests, Destiny transfers, restored formations, home buttons, hero details, and squad badges passed.');
