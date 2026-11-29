// Behavioral regressions established from the original Windows recordings.
// See docs/star-trek-references.md for sources and fidelity limits.
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const root=new URL('../',import.meta.url),read=p=>JSON.parse(readFileSync(new URL(p,root)));
const log=[];
const ctx=new Proxy({measureText:s=>({width:String(s).length*8}),createRadialGradient:()=>({addColorStop(){}})},
  {get:(o,k)=>k in o?o[k]:(...args)=>log.push([k,...args])});
const document={createElement:()=>({width:0,height:0,getContext:()=>ctx})};
const window={addEventListener(){},AfterDarkAudio:{effect(){}},AfterDark:{define(){},desktop:()=>({}),setting:(el,k)=>el.settings[k]??null}};
vm.runInNewContext(readFileSync(new URL('all/modules/startrek.js',root),'utf8'),{window,document,console});
function make(slug,extra={}){
  const data=read('all/art/startrek/'+slug+'/index.json');
  const settings={...data.defaults,...extra,module:slug};
  const sim=new window.AfterDarkStarTrek({settings});
  sim.loaded(data,Object.fromEntries(Object.entries(data.bitmaps).map(([id,b])=>[id,{width:b.w,height:b.h}])));sim.resize(640,480);
  sim.cue=()=>{};return sim;
}
const brain=make('brain-cells',{'max-cells':'Swarms','clear-every':'Never'});
brain.brain_cells(ctx,.1);assert.equal(brain.people.length,0,'Brain Cells must start empty and arrive progressively');
for(let i=0;i<300;i++){brain.t+=.1;brain.brain_cells(ctx,.1);}
assert.ok(brain.people.length>0&&brain.people.length<21);
const cell=brain.people[0];cell.x=200;cell.vx=15;brain.brain_cells(ctx,1);
assert.equal(cell.x,215,'Cells continue traveling after 24 seconds');
brain.el.settings['clear-every']='1 Minute';brain.stateTime=61;brain.brain_cells(ctx,.1);
assert.ok(brain.brainPurge&&brain.people.length,'Clear Every detaches cells instead of deleting them immediately');
const drop=brain.people[0],dropY=drop.y;brain.t+=.3;brain.brain_cells(ctx,.3);
assert.ok(drop.y>dropY,'A purged cell travels toward the bottom');
assert.ok(log.some(entry=>entry[0]==='fillRect'&&entry[1]===0&&entry[2]===0&&entry[3]===640&&entry[4]===480),'The palette flash covers the scene');
for(let i=0;i<100;i++){brain.t+=.1;brain.brain_cells(ctx,.1);if(!brain.brainPurge)break;}
assert.equal(brain.people.length,0);assert.equal(brain.brainPurge,null,'The clear cycle finishes after cells drop off');

const horta=make('horta',{horta:'3',fertility:'Never','red-shirts':'0'});
for(let i=0;i<1200;i++){horta.t+=.25;horta.horta(ctx,.25);}
assert.equal(horta.people.length,3);assert.equal(horta.marks.length,0);
for(const path of horta.hortaPaths){
  assert.ok(path.points.length<=Math.ceil(640/3)+1,'Persistent tube history must stay bounded');
  assert.ok(path.points.every(p=>Math.abs(p.y-path.y)<=7),'Tunnels stay on horizontal levels');
}
const old=horta.hortaPaths;horta.resize(640,480);horta.horta(ctx,.1);
assert.notEqual(horta.hortaPaths,old,'Same-size resize creates fresh tube artwork');

const frontier=make('final-frontier',{'show-title':'yes'}),draws=[],texts=[];
frontier.draw=(_g,id,x,y,o)=>draws.push({id,x,y,o});frontier.text=(_g,text)=>texts.push(text);
frontier.stateTime=90;frontier.final_frontier(ctx,.1);
assert.ok(draws.some(d=>d.id===1880&&d.y>350),'The title belongs at the bottom of the original scene');
assert.ok(!texts.length,'No unobserved actor credits');
const globes=[];
frontier.firstFrontierGlobe=(id,angle,crescent)=>{globes.push({id,angle,crescent});return {width:256,height:crescent?256:50};};
frontier.el.settings['spin-planets']='no';frontier.stateTime=220;frontier.final_frontier(ctx,1);
assert.equal(globes.at(-1).id,2010,'The partial horizon uses original red frame 2010');
const fixedAngle=frontier.firstFrontierState.angle;
frontier.final_frontier(ctx,1);assert.equal(frontier.firstFrontierState.angle,fixedAngle,'Disabled spin freezes the texture, without hiding its planet');
frontier.el.settings['spin-planets']='yes';frontier.final_frontier(ctx,1);
assert.equal(frontier.firstFrontierState.angle,(fixedAngle+20)%360,'Spin Planets rotates the partial globe');
frontier.stateTime=260;frontier.final_frontier(ctx,1);assert.equal(globes.at(-1).id,2011,'Crescent scene uses original blue frame 2011');
const crescentAngle=frontier.firstFrontierState.angle;frontier.final_frontier(ctx,1);
assert.equal(frontier.firstFrontierState.angle,(crescentAngle-20+360)%360,'Crescent spins in the opposite direction');
frontier.el.settings['spin-planets']='no';frontier.final_frontier(ctx,1);const frozen=frontier.firstFrontierState.angle;
frontier.final_frontier(ctx,1);assert.equal(frontier.firstFrontierState.angle,frozen,'Live disabling spin preserves the current orientation');

const mission=make('mission'),groups=[],sprites=[];
mission.group=(_g,id)=>groups.push(id);mission.draw=(_g,id)=>sprites.push(id);
mission.stateTime=10;mission.mission(ctx,.1);
assert.ok(groups.includes(3430)&&groups.includes(3450)&&groups.includes(3400));
assert.ok(!groups.includes(3330),'Scotty is absent from the Kirk camera');
groups.length=0;sprites.length=0;mission.stateTime=120;mission.mission(ctx,.1);
assert.ok(groups.includes(3330));assert.ok(!groups.includes(3430),'Kirk is absent from the Jefferies tube camera');
groups.length=0;sprites.length=0;mission.stateTime=140;mission.mission(ctx,.1);
assert.ok(sprites.includes(4232));assert.ok(!groups.includes(3430)&&!groups.includes(3330),'Viewscreen is a separate camera');

const comms=make('communications',{style:'Subspace 24'}),commsSprites=[];
comms.draw=(_g,id)=>commsSprites.push(id);comms.stateTime=10;comms.communications(ctx,.1);
assert.ok(commsSprites.includes(2605),'Subspace messages carry the original Starfleet delta');
comms.el.settings.style='Hortavetica 22';commsSprites.length=0;comms.communications(ctx,.1);
assert.ok(commsSprites.some(id=>id>=1640&&id<=1642),'Hortavetica is drawn by the Horta, not a monochrome redshirt sprite');
assert.ok(!commsSprites.includes(2605));

const panels=make('ship-panels');panels.panel=()=>assert.fail('Original instruments do not use a generic title frame');
for(const display of ['Chronometer','Coolant Temp.','Eng. Panel','Food Disp.','Intercom','M-5 Computer','Shuttle Panel',"Spock's Screen"]){panels.el.settings.display=display;panels.ship_panels(ctx,.1);}
const panelImages=[];panels.draw=(_g,id)=>panelImages.push(id);
panels.el.settings.display='M-5 Computer';panels.ship_panels(ctx,.1);
assert.ok(panelImages.includes(3600),'The original M-5 display uses resource3600/frame0');
panelImages.length=0;panels.el.settings.display='Food Disp.';panels.ship_panels(ctx,.1);
assert.ok(panelImages.includes(3601),'Food dispenser props use resource3600/frame1, not the M-5 sphere');
console.log('ok — original-reference arrivals, bounded horizontal tubes, title placement, separate cameras, transmission actors and instrument framing');
