// Native AS methods execute unchanged apart from type/iteration syntax.
// Presentation and unrelated hero effects have neutral fixture primitives.
const assert = require('node:assert/strict');
const input=JSON.parse(require('node:fs').readFileSync(0,'utf8')),docs=input.docs;
const methods={},noop=()=>{},int=x=>Math.trunc(Number(x)||0),Tools={toInt:x=>int(Number(Number(x).toFixed(5))),clone:x=>x};
int.MAX_VALUE=2147483647;
const trace=noop,GameMapTools={gameTrace:noop,toPercentage:String};
const GameMapConfig={LINE_POS:3000,lineToPixel:()=>0,posToPixel:()=>0};
const GlobalLanguageStr={getLanguageStr:()=>''},DisplayTools={getAttrs:()=>({}),addBullet:noop};
const GlobalData={$mConfig_simple:{},skillBoo:false,baseModHeroId:id=>id};
const layer={delayCall:noop,effectLayer:{},infoLayer:new Proxy({},{get:()=>noop})};
const GameMapLayer={gl:layer};
const AvatarData={damageRate:()=>1};
const SIGN_DAMAGE_RATE=1.5,REAL_DAMAGE_RATE=.5;
const RAKAN_SHIELD='rakan_shield',RAKAN_SHIELD_PREFIX='rakan_shield_';
const CURSE_CHARGES_PER_LAYER106=2,CURSE_MAX_LAYERS106=3;
let MIN_DAMAGE_RATE=.1;
const ratioDamage104=()=>false;
const GameMap={roundNum:0,actionDelay:0,damageNum:0,currentAvatar:null,currentMap:null};
let roster=[],context=null,attack=[],rngCalls=0,attackContexts=0;
let randomValue=99;
const Random={getRandom:()=>{rngCalls++;return randomValue;}};
const currentAbilityAttack=()=>context;
const beginAbilityAttack=(owner,kind)=>{attackContexts++;return context={owner,kind};};
const endAbilityAttack=()=>{context=null;};
let buffSequence=0;
class Buff {
 constructor(type,round,value){Object.assign(this,{type,round,value,seq:Buff.nextSequence106()});}
 static nextSequence106(){return ++buffSequence;}
}
Buff.LIST_DEBUFF=['stun','silence','weak','sunder','poison','burn','curse','taunt','root'];
Buff.LIST_BUFF=['shield','strong','steel','armor','bless','purify','hitup','fleeup','critup','toughup'];
/*METHODS*/
/*SUMMON_POLICY*/
const Avatar=methods;
function unit(data){
 const u={...methods,id:data.aid,abyssToken104:data.instance_id,hp:data.hp,hpMax:data.hp_max,
 ap:data.ap,dePh:data.de_ph,deMa:data.de_ma,line:data.line,pos:data.pos,team:data.team||1,otherTeam:data.team===2?1:2,
 isLeader:!!data.leader,skill0:data.skill?{m_cooldownNum:data.skill.pl[0]}:null,skill1:data.leader_skill?{m_cooldownNum:data.leader_skill.pl[0]}:null,skillB:null,
 abyssStandardized104:!!data.abyss_standardized,
 hit:data.new_4attrs?.hit||0,crit:data.new_4attrs?.crit||0,
 buffs:{},abilityState:{},abilitySerial:0,manualSkillDots:{},kaisaRoot104:null,kaisaCast104:0,skin2:{},__avatar:true,avatarData:{id:data.aid,signType:0,skill_diff:0},fightRes:{parent:null},offset:0,
 fxPulse104:noop,beginParallelVisualBatch:()=>({animated:{}}),endParallelVisualBatch:noop,setParallelVisualWave:noop,abilityControl:noop,
 abilityFeedback:noop,removeIndependentShields104:noop,
 currentSkillKillContext:null,manualSkillDamageCapture:null,manualLethalFloor:null,tryndUndyingActive:false,camilleWild:false,
 dotPopup104:false,abyssReduction104:0,abyssRevived104:false,abyssRecovered104:false,
 abyssDodgeRound104:-1,abyssDodgeCount104:0,abyssDots104:null,abyssRelicA104:null,
 abyssBurstRound104:-1,abyssTriumphRound104:-1,abyssNormalCastDepth104:0,abyssCdRefund104:0,abyssMartyrUsed104:false,abyssAllyDeaths104:0,
 equipPassives104:data.equip_passives||null,
 abilityDirectMultiplier:()=>1,damageAttack104:()=>attack,checkTalent:()=>0,getTough:()=>0,
 getDamage(){return this.ap;},getHpMax(){return this.hpMax;},getType:()=>1,getEffectiveActionType:()=>1,
 getDePh(){return this.dePh||0;},getDeMa(){return this.deMa||0;},
 getPhysicalDefense(){return this.dePh||0;},getMagicDefense(){return this.deMa||0;},getRecoveryTalentMultiplier:()=>1,
 poisonReaction107:noop,skinReworkShieldReceived:noop,skinReworkIncoming:v=>v,skinReworkLethal:noop,skinReworkWanted:()=>false,
 getBookCombatBonus:()=>0,skin2Incoming:v=>v,yasuoDamage104:v=>v,yasuoImmune104:()=>false,demonImmune105:()=>false,
 mundoInterceptControl:()=>false,voliInterceptControl:()=>false,voliBlocksShield:()=>false,
 sixBatchKayleImmune105:()=>false,ftbWeakImmune106:()=>false,ftCastInterrupted106:()=>false,
 rangedIncoming106:v=>v,rakanIncoming:v=>v,champKaisaIncoming106:v=>v,ftMitigate106:v=>v,
 ftaIncoming106:v=>v,ftExtraDamage106:()=>0,ftbCriticalDamage106:v=>v,masterFloor106:v=>v,
 laughingBatmanRecord:noop,activeNumber106:()=>0,ftaAfterDamage106:noop,ftbAfterDamage106:noop,
 ftcAfterDamage106:noop,demonRecordDamage105:noop,rakanAid:noop,sixNextAfterDamage105:noop,
 ftaEnemySustain106:noop,purifyExhausted106:noop,sixBatchCurse105:noop,sixReactionPassive105:()=>null,
 demonLethal105:noop,decemberRescue106:noop,rangedLethal106:()=>false,ftaLethal106:()=>false,
 ftcLethal106:()=>false,empyreanDamageCredit:noop,rangedKind106:()=>null,
 empyreanInterrupt:noop,interruptSiphon106:noop,sixReactionStun105:noop,sixNextStun105:noop,rangedStunned106:noop,
 sixReactionBurnChanged105:noop,
 mundoTurn:noop,voliTurn:noop,rangedExpire106:noop,ftbTurn106:noop,
 clearManualSkillDots(){this.manualSkillDots={};},
 s2LiveMark:()=>false,
 s2AnnieImmune:()=>false,s2AnnieStatus:noop,
 hasManualDotKind(k){return !!this.buffs[k]||this.hasAbyssDot104(k);},skin2Lethal:noop,s2Family:()=>0,
 recordStatistics104:noop,emitNativeModEvent104:()=>false,yasuoCritical104:noop,abilityRecordDamage:noop,
 refreshHp:noop,dead:noop,showBuff:noop,queueNurseHealing:noop,queueVitalBar104:noop,
 showCurseImpact:noop,blessFade:noop,blessCure:noop,kaisaNotifyStun104:noop,
 removeAllDebuff(){for(const k of Buff.LIST_DEBUFF)delete this.buffs[k];this.abyssDots104=null;},
 getSummonPanelSnapshot(){return {hpMax:this.hpMax,ap:this.ap,dePh:this.dePh,deMa:this.deMa,hit:0,flee:0,crit:0,tough:0};}
 };
 for(const key of ['abyssEvents104','abyssOrigin104'])Object.defineProperty(u,key,{get:()=>methods[key],set:v=>methods[key]=v});
 return u;
}
// Backend clamps dead HP; AIR retains negative HP for death animation only.
function state(expanded){return Object.fromEntries(roster.map(u=>[u.abyssToken104,{hp:Math.max(0,u.hp),hp_max:u.hpMax,ap:u.ap,
 shield:u.shieldValue104(),buffs:Object.values(u.buffs).map(b=>b.type).sort(),
 leader_preparation:u.leaderPrepared?u.skill1.m_cooldownNum:null,
 ...(expanded?{normal_preparation:u.skill0?.m_cooldownNum??null,hit:u.hit,crit:u.crit,
  purify:u.buffs.purify?.value||0,ally_deaths:u.abyssAllyDeaths104}:{})}]));}
let passed=0;
for(const doc of docs){
 attack=Array(24).fill(0);attack[13]=1;Object.entries(doc.attack_overrides).forEach(([k,v])=>attack[k]=v);
 roster=[...doc.input.team_a.map(d=>unit({...d,team:1})),...doc.input.team_b.map(d=>unit({...d,team:2}))];
 GameMap.currentMap={roundNum:0,getAliveList:t=>roster.filter(u=>u.team===t&&u.hp>0),getTeamList:t=>roster.filter(u=>u.team===t)};
 methods.abyssEvents104=[];methods.abyssOrigin104=null;rngCalls=0;
 for(const [index,c] of doc.commands.entries()){
  const lookup=id=>roster.find(u=>u.abyssToken104===id),owner=lookup('owner');
  const source=c.source===null?null:lookup(c.source||'owner'),target=lookup(c.target||'owner');
  switch(c.op){
   case 'initialize':methods.abyssInitialize104(roster.filter(u=>u.team===1),roster.filter(u=>u.team===2));
    owner.leaderPrepared=!!owner.abyssEffect104(19);break;
   case 'round':GameMap.currentMap.roundNum=c.value;break;
   case 'hp':target.hp=c.value;break;
   case 'damage':
    if(c.normal)context={owner:source,kind:'active',skill:source.skill0};
    try { target.injured(c.amount,c.crit||1,null,1,null,false,source,null,c.dot_kind||''); }
    finally { context=null; }
    break;
   case 'heal':target.injured(c.amount,1,null,4,null,false,source);break;
   case 'buff':target.addBuff(c.kind,3,c.amount,0,-1,source);break;
   case 'dodge':owner.emitModEvent('dodge',lookup('enemy'),owner);break;
   case 'turn_regen':target.abyssTurnRegen104();break;
   case 'summon':{const s=unit({aid:'A_2001_4',instance_id:'summon',hp:1,hp_max:1,ap:1,team:1});
    s.inheritSummonPanel(owner,1);s.addBuff('summon',3,1);roster.push(s);break;}
   default:throw Error(c.op);
  }
  const actual={command:c,units:state(doc.kind>=25),equipment_events:methods.abyssEvents104,rng_calls:rngCalls};
  assert.deepEqual(actual,doc.expected[index],`kind ${doc.kind} ancient ${doc.ancient} command ${index}`);
 }
 passed++;
}
console.log(`AS settlement methods vs backend fixtures: ${passed}/${docs.length} passed (rendering/scheduler stubs).`);
{
 const source=unit(docs[0].input.team_a[0]);
 const observer=unit(docs[0].input.team_a[1]);
 const victim=unit({...docs[0].input.team_b[0],team:2});
 source.skill0={};
 source.abyssRelicA104={id:10,value:.4};
 observer.skillB={};
 observer.sixReactionPassive105=kind=>kind==='annie'?[null,null,null,'',1]:null;
 let stun=0;
 observer.abilityControl=(target,kind,rounds)=>{
  assert.equal(target,victim);
  assert.equal(kind,'stun');
  stun+=rounds;
 };
 victim.abilityAllEnemies=()=>[observer];
 victim.sixReactionBurnChanged105=methods.sixReactionBurnChanged105;
 victim.buffs.burn=new Buff('burn',2,10);
 victim.abilityState.sixReactionBurnLayers105=3;
 let damage=0;
 victim.injured=(amount,_crit,_fx,type)=>{
  assert.equal(type,3);
  damage+=amount;
 };
 context={owner:source,kind:'active',skill:source.skill0};
 victim.abyssAfterDamage104(source,10,0,1,'');
 assert.equal(damage,100,'relic burn is the fourth layer and contributes two ticks');
 assert.equal(stun,1);
 assert.equal(victim.buffs.burn,undefined);
 assert.equal(victim.hasAbyssDot104('burn'),false);
 context=null;
}
for(const c of input.conversion){
 const own=unit(docs[0].input.team_a[0]),enemy=unit(docs[0].input.team_b[0]);
 own.skill0={};own.abyssRelicA104={id:20,value:c.fraction};context={owner:own,kind:'active',skill:own.skill0};
 enemy.getDefenseAgainst=()=>7;MIN_DAMAGE_RATE=c.minimum;AvatarData.damageRate=()=>c.sign;
 assert.equal(methods.countDamage(own,enemy,c.raw,1,c.share)[0],c.expected,JSON.stringify(c));
}
context=null;
{
 const own=unit(docs.find(d=>d.kind===14&&!d.ancient).input.team_a[0]);
 context={manualEffectMultiplier:.37};own.addBuff('shield',3,3,0,-1,own);
 assert.equal(own.shieldValue104(),1,'shield: effect scaling before relic rounding');context=null;
}
{
 const own=unit(docs.find(d=>d.kind===5&&!d.ancient).input.team_a[0]);
 const enemy=unit({...docs[0].input.team_b[0],team:2});
 enemy.skin2Incoming=v=>int(v*.2);enemy.yasuoDamage104=v=>int(v*.2);enemy.abilityDirectMultiplier=()=>3;
 attack[21]=2;own.injured(100,1,null,1,null,false,enemy);
 assert.equal(enemy.hp,960,'reflect: one 20% share, bypass outgoing/context/skin multipliers');
}
console.log(`Additional parity: ${input.conversion.length} raw/element/split rounding boundaries, shield ordering and reflect scaling passed.`);
for(const ancient of [false,true]) {
 const own=unit(docs.find(d=>d.kind===4&&d.ancient===ancient).input.team_a[0]);
 const enemy=unit(docs[0].input.team_b[0]);own.hp=10;own.hpMax=100;
 own.abyssDots104=[enemy,{}].map(source=>({kind:'burn',source,amount:20,left:2}));
 own.abyssTickDots104();assert.equal(own.hp,ancient?62:50,'revive must cancel remaining copied DOT ticks');
}
for(const kind of ['bomb','zone','channel'])for(const ultimate of [false,true]) {
 const own=unit(docs[0].input.team_a[0]),enemy=unit(docs[0].input.team_b[0]);
 own.skill0={};own.abyssRelicA104={id:20,value:.4};
 context={owner:own,kind:'active',skill:ultimate?{}:own.skill0};
 const saved=methods.abyssCaptureContext104(own),hits=context.abyssHits104;
 assert.equal(saved===null,ultimate);
 // Transformation after the cast must not change a delayed hit's origin.
 own.skill0={};context=null;let count=0;
 own.abilityCandidates=own.abilityEnemies=()=>[enemy];
 own.abilityHit=()=>{
  assert.equal(own.abyssConversion104(),ultimate?0:.4,kind+' origin');
  if(!ultimate){assert.equal(context.abyssHits104,hits);context.abyssHits104.push(enemy);}
  count++;return true;
 };
 const state={owner:own,abyssRelicContext104:saved,coefficient:1,line:own.line,pos:own.pos,left:2};
 if(kind==='bomb') {enemy.abilityBombExplode(state);enemy.abilityBombExplode(state);}
 else {own.abilityState[kind]=state;own.abilityTurnStart();
  if(kind==='zone')own.abilityTurnStart();}
 assert.equal(count,kind==='channel'?1:2);
 if(!ultimate)assert.equal(saved.hits.length,count,'shared per-cast target history');
}
context=null;
console.log('Revive cleansing and delayed bomb/zone/channel cast provenance passed.');
{
 const own=unit(docs[0].input.team_a[0]),enemy=unit(docs[0].input.team_b[0]);
 own.abyssRelicA104={id:13,value:.2};own.skill0={skills:[['dragon_kaisa_q',0,0,0,1]],getNativeSetting:()=>1};
 own.kaisaLane104=()=>[enemy];own.kaisaProjectile104=noop;own.skinBondNumber104=()=>0;
 own.abilityHit=target=>{target.abyssAfterDamage104(own,1,0,2,'');return true;};
 rngCalls=attackContexts=0;
 assert(own.kaisaVolley104(own.skill0));assert.equal(attackContexts,3);assert.equal(rngCalls,1);
 assert(own.kaisaVolley104(own.skill0));assert.equal(attackContexts,8);assert.equal(rngCalls,2);
 // Targeted removal also works when there is no native poison/burn Buff.
 enemy.abyssDots104=[{kind:'burn'},{kind:'poison'},{kind:'phantasm'}];
 enemy.removeBuff('burn');assert.deepEqual(enemy.abyssDots104.map(d=>d.kind),['poison','phantasm']);
 enemy.yasuoCleanse104();assert.deepEqual(enemy.abyssDots104.map(d=>d.kind),['phantasm']);
 assert(!enemy.hasAbyssDot104('poison'));assert(!enemy.hasAbyssDot104('burn'));
}
console.log('KaiSa per-volley rolls and Yasuo targeted relic cleansing passed.');
for(const row of input.summons){
 const skill={getMechanismId:()=>row.source,getNativeSetting:()=>row.policy,skillSetData:{id:row.id}};
 assert(summonAllowed.call(skill),row.id+' must retain native summoning');
 if(row.id!==row.source){
  skill.getNativeSetting=()=>({...row.policy,skillId:row.source});
  assert(!summonAllowed.call(skill),'regression control: old mismatched policy must fail');
 }
}
console.log(`Native Zyra/Azir summon policy checks: ${input.summons.length} passed.`);
attack[21]=1;
for(const factor of [.37,2.5]) {
 const enemy=unit(docs[0].input.team_b[0]);
 let own=unit(docs.find(d=>d.kind===3&&d.ancient).input.team_a[0]);
 context={owner:enemy,manualEffectMultiplier:factor};own.injured(600,1,null,1,null,false,enemy);
 assert.equal(own.shieldValue104(),250);assert.equal(context.manualEffectMultiplier,factor);
 own=unit(docs.find(d=>d.kind===6&&d.ancient).input.team_a[0]);own.abyssOnDodge104();
 assert.equal(own.shieldValue104(),125);
 own=unit(docs.find(d=>d.kind===14&&!d.ancient).input.team_a[0]);own.abyssShield104(own,100,3,'test');
 assert.equal(own.shieldValue104(),150);
 const ally=unit(docs[0].input.team_a[0]);ally.addBuff('shield',3,100,0,-1,enemy);
 assert.equal(ally.shieldValue104(),100*factor,'ordinary shield keeps skill effect scaling');
 assert.equal(methods.abyssOrigin104,null);
}
context=null;
{
 const wearer=unit(docs.find(d=>d.kind===5&&!d.ancient).input.team_a[0]);
 const yasuo=unit({...docs[0].input.team_b[0],team:2});
 yasuo.yasuoDamage104=methods.yasuoDamage104;yasuo.yasuoNightRounds104=2;
 assert(yasuo.yasuoNight104());assert.equal(yasuo.yasuoDamage104(100,wearer),20);
 const before=yasuo.hp;wearer.injured(100,1,null,1,null,false,yasuo);
 assert.equal(before-yasuo.hp,20,'reflect must bypass actual night mitigation');
}
console.log('Triggered shields ignore foreign effect factors; actual Yasuo night reflect parity passed.');

// Apply two real client settlements in one small-skill attack context. A delayed
// call shares the admission set from the original cast, even across context swaps.
for(const ancient of [false,true]) for(const kind of [21,22,23,24]) {
 const own=unit(docs[0].input.team_a[0]);
 const enemy=unit({...docs[0].input.team_b[0],team:2,de_ph:100,de_ma:200});
 own.skill0={};
 const value=kind===23?(ancient?.75:.6):kind===24?(ancient?.4:.32):(ancient?.3:.24);
 own.abyssRelicA104={id:kind,value};
 context={owner:own,kind:'active',skill:own.skill0};
 if(kind===24) {
  own.getBookCombatBonus=key=>key==='penetration'?.25:0;
  enemy.addBuff('sunder',2,.2);
  assert.equal(enemy.getDefenseAgainst(own,1),ancient?45:51);
  assert.equal(enemy.getDefenseAgainst(own,2),ancient?90:102);
  context=null;
  assert.equal(enemy.getDefenseAgainst(own,1),75);
  continue;
 }
 const threshold=Math.trunc(value*1000000);
 randomValue=threshold-1;rngCalls=0;
 enemy.injured(10,1,null,1,null,false,own);
 const saved=methods.abyssCaptureContext104(own);
 context={owner:own,kind:'active'};
 methods.abyssRestoreContext104(context,saved);
 enemy.injured(10,1,null,1,null,false,own);
 const status={21:'sunder',22:'silence',23:'curse'}[kind];
 assert.equal(rngCalls,kind===21?0:1);
 assert(enemy.buffs[status],status);
 if(kind===21) {assert.equal(enemy.buffs.sunder.round,2);assert.equal(enemy.buffs.sunder.value,value/(1-value));}
 if(kind===22) assert.equal(enemy.buffs.silence.round,1);
 if(kind===23) assert.equal(enemy.buffs.curse.curseLayers106.length,1);
 enemy.removeBuff(status);
 enemy.addBuff('purify',1,0);
 context={owner:own,kind:'active',skill:own.skill0};
 enemy.injured(10,1,null,1,null,false,own);
 assert(!enemy.buffs[status] && !enemy.buffs.purify,'purify consumes one incoming status');
 if(kind!==21){
  randomValue=threshold;
  context={owner:own,kind:'active',skill:own.skill0};
  enemy.injured(10,1,null,1,null,false,own);
  assert(!enemy.buffs[status],'exact threshold is a miss');
 }
 context=null;
}
console.log('New A affixes: both qualities, penetration, shared delayed admission, purify and RNG thresholds passed.');

{
 const normalSkill={pl:[0,1]};
 const snapshots=[
  {aid:'A_1003_5',instance_id:'A_1003_5|1',hp:1000,hp_max:1000,ap:100,skill:{...normalSkill,abyss_relic_A:{id:11,value:.4}}},
  {aid:'A_1103_5',instance_id:'A_1103_5|2',hp:1000,hp_max:1000,ap:100,skill:{...normalSkill,abyss_relic_A:{id:11,value:.5}}},
  {aid:'A_1001_5',instance_id:'A_1001_5|3',hp:1000,hp_max:1000,ap:100,skill:normalSkill}
 ];
 const SoundManager={getOnlyExample:()=>({playSound:noop})};
 Object.assign(GlobalData,{$isExploration:false,$modRuntime:{}});
 for(const isPve of [true,false]){
  GlobalData.$isPVE=isPve;
  const fighters=snapshots.map(data=>Object.assign(unit(data),{id:data.instance_id}));
  const map={re:null,isLoad:false,team1List:fighters,friendAvatar:null,
   initByOrgin(reply){
    this.team1List=reply.data.orgin_team_a.map(data=>{const hero=unit(data);hero.loadAbyssPassives104(data);return hero;});
   },addRandom:noop,checkOrginTeam:noop,readyFight:noop};
  if(isPve){
   const Avatar=function(key,data){this.id=data.id;this.lv=data.lv;};
   const Tools={clone:data=>({...data})};
   /*OWNED_PVE*/
   const avatars={'A_1001_5':{lv:23},'A_1001_5|4':{id:'A_1001_5',lv:45},'A_1003_5|4':{lv:67}};
   GlobalData.$userData={avatars};
   for(const [key,row] of Object.entries(avatars)){
    const local=map.ownedPveAvatar(key);
    assert.equal(local.id,key);
    assert.equal(local.lv,row.lv);
   }
   assert.equal(avatars['A_1001_5|4'].id,'A_1001_5');
   delete GlobalData.$userData;
  }
  /*BATTLE_REPLY*/
  const origins=snapshots.slice().reverse();
  if(isPve){
   // A helper from another account can have the same id as the player's Ryze.
   const helper={...snapshots[0],skill:normalSkill,equip_passives:[{id:1,value:1}]};
   origins.push(helper);
   map.friendAvatar={reInit(data){this.snapshot=data;}};
   map.reSend({data:{seed:1,sign:0,orgin_team_a:origins,friend_avatar:helper}});
   assert.equal(map.friendAvatar.snapshot,helper);
  }else map.reSend({data:{seed:1,sign:0,orgin_team_a:origins}});
  assert.equal(map.team1List===fighters,isPve,'manual PvE keeps its local formation');
  for(const hero of map.team1List){
   const enemy=unit({...docs[0].input.team_b[0],team:2});
   methods.abyssEvents104=[];
   context={owner:hero,kind:'active',skill:hero.skill0};
   enemy.injured(10,1,null,2,null,false,hero);
   context=null;
   for(let turn=0;turn<3;turn++) enemy.abyssTickDots104();
   const ticks=methods.abyssEvents104.filter(event=>event.event==='dot_tick').map(event=>event.amount);
   assert.deepEqual(ticks,({'A_1003_5':[40,40],'A_1103_5':[50,50]})[hero.avatarData.id]||[]);
  }
  if(isPve){
   const bare=snapshots.map(s=>({...s,skill:normalSkill}));
   bare[2].equip_passives=[{id:1,value:1}];
   map.re=null; // Start another fight with reused local avatars.
   map.reSend({data:{seed:2,sign:0,orgin_team_a:bare}});
   assert.equal(fighters[0].abyssRelicA104,null);
   assert.equal(fighters[2].abyssEffect104(1).value,1);
   map.re=null;
   map.reSend({data:{seed:3,sign:0,orgin_team_a:bare.slice(0,2)}});
   assert.equal(fighters[2].abyssEffect104(1),null);
  }
 }
 console.log('Manual PvE and PvP battle initialization: Ryze and Malzahar each apply two relic poison ticks.');
}

{
 const own=unit(docs.find(d=>d.kind===27&&!d.ancient).input.team_a[0]);
 const enemy=unit({...docs[0].input.team_b[0],team:2});
 own.hp=500;enemy.hp=50;own.skill0.m_cooldownNum=3;own.abyssNormalCastDepth104=1;
 context={owner:own,kind:'active',skill:own.skill0};
 enemy.injured(100,1,null,1,null,false,own);
 assert.equal(own.hp,700);
 assert.equal(own.skill0.m_cooldownNum,3,'the active skill is still writing cooldown');
 assert.equal(own.abyssCdRefund104,1,'reserve the deduction until the normal skill returns');
 context=null;
}
