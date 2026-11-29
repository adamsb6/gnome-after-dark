// Behavioural regressions for changes grounded in the original 1992 footage.
// Reference URLs, watched timestamps and inferred limits are in docs/star-trek.md.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const root=new URL('../',import.meta.url);
const records=[];
const ctx=()=>new Proxy({
  measureText:value=>({width:String(value).length*7}),
  createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
  getImageData:(_x,_y,w,h)=>({data:new Uint8ClampedArray(w*h*4)}),
  drawImage(){},
}, {get:(target,key)=>key in target?target[key]:(...args)=>records.push([key,...args])});
const document={createElement:()=>({width:0,height:0,getContext:()=>ctx()})};
const window={addEventListener(){},AfterDark:{define(){},setting:(el,key)=>el.settings[key]??null,desktop:()=>({})},AfterDarkAudio:{effect:()=>Promise.resolve(true),catalog:()=>[]}};
vm.runInNewContext(readFileSync(new URL('all/modules/startrek.js',root),'utf8'),{window,document,console});
function fixture(slug,settings={}) {
  const data=JSON.parse(readFileSync(new URL(`all/art/startrek/${slug}/index.json`,root)));
  const sim=new window.AfterDarkStarTrek({settings:{...data.defaults,...settings,module:slug}});
  const images=Object.fromEntries(Object.entries(data.bitmaps).map(([id,meta])=>[id,{width:meta.w,height:meta.h}]));
  sim.loaded(data,images);sim.resize(640,360);
  const draws=[],texts=[];
  sim.draw=(_g,id,x,y,options={})=>draws.push({id:Number(id),x,y,options});
  sim.technicalText=(_g,text)=>texts.push(String(text));
  return {sim,data,draws,texts,g:ctx()};
}
{
  const {sim,draws,texts,g}=fixture('sickbay');
  sim.t=sim.stateTime=15;sim.sickbay(g,0);
  for(let id=1011;id<=1016;id++)assert.ok(draws.some(draw=>draw.id===id),`Sickbay scale ${id}`);
  assert.ok(draws.some(draw=>draw.id===1006||draw.id===1007),'Original red lamps');
  assert.ok(texts.includes('DIAGNOSIS:')&&texts.some(text=>text.includes('Elasian Tear Effect')),'Recovered diagnosis');
  assert.ok(!texts.some(text=>/VITAL SIGNS NOMINAL|BIOFUNCTION MONITOR/.test(text)),'No invented panel title/status');
}
{
  const {sim,draws,g}=fixture('scottys-files');
  sim.t=sim.stateTime=15;sim.scottys_files(g,0);
  const base=draws.find(draw=>draw.id===2933),interior=draws.find(draw=>draw.id===2935);
  assert.ok(base&&interior);assert.equal(base.options.tint,'#ffffff');
  assert.ok(interior.x<base.x-45,'Port interior uses measured left offset');
  assert.ok(interior.y>base.y+10,'Port interior uses measured lower offset');
  const pages=sim.lastScottyPages();
  for(const page of pages)for(const [id] of page.parts)assert.ok(sim.images[id],`${page.title}: absent bitmap ${id}`);
  const top=pages.find(page=>page.parts.some(([id])=>id===2946));
  assert.deepEqual(Array.from(top.parts,part=>part[0]),[2946,2947,2948],'Alternative Klingon views stay separate');
  const lyre=pages.find(page=>page.title==='VULCAN LYRETTE');
  assert.deepEqual(Array.from(lyre.parts,part=>part[0]),[2875,2876,2877]);
  assert.ok(pages.some(page=>page.phaser&&page.parts.length===0),'Missing bitmap uses an explicit reference trace');
}
{
  const {sim,draws,g}=fixture('space',{ships:'none',nebulae:'3'});
  sim.space(g,0);const canvas=sim.lastSpaceSky.canvas;
  assert.ok(draws.some(draw=>draw.id===43),'Recovered cross-shaped stars');
  draws.length=0;sim.space(g,.1);
  assert.equal(sim.lastSpaceSky.canvas,canvas);assert.equal(draws.length,0,'Stationary sky is cached');
  sim.resize(960,720);sim.space(g,0);assert.notEqual(sim.lastSpaceSky.canvas,canvas,'Sky changes with stage aspect');
}
{
  const {sim,draws,g}=fixture('spock');
  sim.stateTime=4;sim.spock(g,0);
  for(const id of [3200,3220,3247,3248,3280])assert.ok(draws.some(draw=>draw.id===id),`Standing body join ${id}`);
  assert.ok(!draws.some(draw=>draw.id===3215),'Bending pose is not used as standing body');
  draws.length=0;sim.stateTime=10;sim.spock(g,0);assert.ok(draws.some(draw=>draw.id===3301),'Lyrette encounter');
  draws.length=0;sim.stateTime=90;sim.spock(g,0);assert.ok(draws.some(draw=>draw.id===3310),'Original Nomad encounter');
}
{
  const {sim,draws,g}=fixture('tholian-web');
  records.length=0;sim.stateTime=12;sim.tholian_web(g,0);
  assert.ok(draws.some(draw=>draw.id===1811),'Perspective Enterprise');
  assert.ok(draws.some(draw=>draw.id===2405),'Actual Tholian ship artwork');
  const early=records.filter(([op])=>op==='lineTo').length;
  records.length=0;sim.stateTime=300;sim.tholian_web(g,0);
  assert.ok(records.filter(([op])=>op==='lineTo').length>early,'Threads build over minutes');
  assert.equal(records.filter(([op])=>op==='ellipse').length,0,'No invented ellipse/chord web');
  assert.equal(sim.stateTime,300,'No early 50-second reset');
}
{
  const {sim,draws,g}=fixture('tribbles',{reproduce:'Never',klingon:'Never'});
  for(let i=0;i<200;i++){sim.t+=.1;sim.stateTime+=.1;sim.tribbles(g,.1);}
  assert.equal(sim.people.length,1);assert.equal(sim.people[0].resting,true);
  assert.ok(draws.every(draw=>draw.options.scale===undefined),'New tribbles are full-size');
  const first=sim.people[0];sim.people.push({...first,id:1200,y:-50,vy:50,resting:false});
  for(let i=0;i<100;i++)sim.tribbles(g,.1);
  assert.ok(sim.people[1].resting&&sim.people[1].y<first.y-20,'Local pile collision');
}
console.log('ok — original last-eight monitor/schematics/stars/body joins/web/piles and cached sky regressions');
