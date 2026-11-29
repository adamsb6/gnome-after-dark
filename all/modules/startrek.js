/** Star Trek Edition (Windows, 1992): original bitmap, text and sound resources.
 * Behaviour and scene layout are reconstructed in JavaScript; the Windows code
 * is never loaded. See docs/star-trek.md for the per-module fidelity notes. */
(function () {
  'use strict';
  const AD = window.AfterDark;
  const rand = (a,b) => a + Math.random()*(b-a);
  const pick = values => values[Math.floor(Math.random()*values.length)];
  const clamp = (n,a,b) => Math.max(a,Math.min(b,n));
  function seconds(value, fallback=30) {
    value=String(value||'').toLowerCase();
    if (value==='never') return Infinity;
    if (value==='none' || value==='minimal') return 0;
    const matches=Array.from(value.matchAll(/(\d+)\s*(sec(?:onds?)?|min(?:utes?)?|hr|hours?)?/g));
    if (!matches.length) return fallback;
    const unit=matches.at(-1)[2]||'sec';
    const values=matches.map(m=>Number(m[1])*(String(m[2]||unit).startsWith('min')?60:/hr|hour/.test(m[2]||unit)?3600:1));
    return values.length>1 ? rand(values[0],values[1]) : values[0];
  }
  function shuffled(values) {
    const out=values.slice();
    for(let i=out.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[out[i],out[j]]=[out[j],out[i]];}
    return out;
  }
  class Trek {
    constructor(el) {
      this.el=el;this.mode=AD.setting(el,'module');this.t=0;this.stateTime=0;this.frame=0;
      this.data=null;this.images={};this.tints={};this.error='';this.interactive=false;this.index=0;this.score=0;
      this.stars=Array.from({length:180},()=>({x:Math.random(),y:Math.random(),size:rand(0.4,1.8)}));
      this.people=[];this.marks=[];this.next=0;this.speech=0;this.soundIndex=0;
      window.addEventListener('keydown',event=>this.key(event));
    }
    setting(name,fallback) {return AD.setting(this.el,name) ?? this.data?.defaults?.[name] ?? fallback;}
    flag(name,fallback=false) {return !['no','off','false','0'].includes(String(this.setting(name,fallback?'yes':'no')).toLowerCase());}
    duration(name,fallback) {return seconds(this.setting(name,''),fallback);}
    cue(id,options={}) {return window.AfterDarkAudio?.effect(String(id),options);}
    frames(group) {return this.data?.groups[String(group)]?.frames||[];}
    resize(w,h) {
      this.nativeW=w;this.nativeH=h;this.scale=Math.min(w/640,h/480);this.w=w/this.scale;this.h=h/this.scale;
      this.desktop=AD.desktop(w,h);
      this.layer=document.createElement('canvas');this.layer.width=Math.ceil(this.w);this.layer.height=Math.ceil(this.h);
      this.people=[];this.marks=[];this.stateTime=0;
      if(this.mode==='horta' && this.flag('clear-screen-first',true)) {
        const g=this.layer.getContext('2d');g.fillStyle='#402c20';g.fillRect(0,0,this.w,this.h);
        for(let i=0;i<1500;i++){g.fillStyle=pick(['#4c3624','#281c18','#59402b']);g.fillRect(rand(0,this.w),rand(0,this.h),rand(2,14),rand(2,10));}
      }
    }
    loaded(data,images) {
      this.data=data;this.images=images;
      if(this.mode==='final-exam')this.questions=Object.entries(data.strings).filter(([id,items])=>Number(id)>=2001 && items.length>=5 && items[0]).map(([,items])=>items.slice(0,5));
      this.resetQuestion();
    }
    image(id) {
      id=String(id);const image=this.images[id],meta=this.data?.bitmaps[id];
      if(!image || !meta?.monochrome)return image;
      if(!this.tints[id]) {
        const c=document.createElement('canvas');c.width=image.width;c.height=image.height;
        const g=c.getContext('2d');g.drawImage(image,0,0);const pixels=g.getImageData(0,0,c.width,c.height);
        for(let i=0;i<pixels.data.length;i+=4){const on=pixels.data[i]>128;pixels.data[i]=80;pixels.data[i+1]=215;pixels.data[i+2]=255;pixels.data[i+3]=on?255:0;}
        g.putImageData(pixels,0,0);this.tints[id]=c;
      }
      return this.tints[id];
    }
    draw(g,id,x,y,opts={}) {
      const image=this.image(id);if(!image)return;
      const scale=opts.scale||1;
      g.save();g.globalAlpha=opts.alpha??1;g.translate(x,y);if(opts.angle)g.rotate(opts.angle);if(opts.flip)g.scale(-1,1);
      g.drawImage(image,-image.width*scale/2,-image.height*scale/2,image.width*scale,image.height*scale);g.restore();
    }
    group(g,id,frame,x,y,opts={}) {const frames=this.frames(id);if(frames.length)this.draw(g,frames[((Math.floor(frame)%frames.length)+frames.length)%frames.length],x,y,opts);}
    text(g,text,x,y,size=16,colour='#7bd6ff',align='left') {g.font=size+'px monospace';g.fillStyle=colour;g.textAlign=align;g.textBaseline='top';g.fillText(String(text),x,y);}
    wrap(g,text,x,y,width,size=15,maxLines=12,colour='#c8eaff') {
      g.font=size+'px monospace';let line='',row=0;
      for(const word of String(text).split(/\s+/)) {
        if(g.measureText(line+' '+word).width>width && line){this.text(g,line,x,y+row*size*1.5,size,colour);line=word;if(++row>=maxLines)return row*size*1.5;}
        else line+=(line?' ':'')+word;
      }
      if(row<maxLines)this.text(g,line,x,y+row*size*1.5,size,colour);
      return (row+1)*size*1.5;
    }
    starfield(g,moving=false) {
      g.fillStyle='#000';g.fillRect(0,0,this.w,this.h);
      for(const star of this.stars){g.fillStyle=star.size>1.5?'#a8c6ee':'#ddd';g.fillRect((star.x*this.w+(moving?this.t*star.size*7:0))%this.w,star.y*this.h,star.size,star.size);}
    }
    background(g,w,h) {
      const desktopModes=['brain-cells','horta','spock','tribbles','tholian-web','sounder'];
      const clear=this.flag(this.mode==='sounder'?'blank-screen':'clear-screen-first',false);
      if(desktopModes.includes(this.mode) && !clear)g.drawImage(this.desktop,0,0,w,h);
      else {g.fillStyle='#000';g.fillRect(0,0,w,h);}
    }
    resetQuestion() {
      if(!this.questions?.length)return;
      this.q=pick(this.questions);this.answers=shuffled(this.q.slice(1));this.answer=-1;this.outcome='';this.questionTime=0;
    }
    key(event) {
      if(!this.data)return;
      if(this.mode==='final-exam') {
        if(event.key==='NumLock' || event.key==='CapsLock') {
          this.interactive=event.getModifierState?.(event.key==='NumLock'?'NumLock':'CapsLock')??!this.interactive;
          this.score=0;this.resetQuestion();event.preventDefault();
        } else if(this.interactive && /^[1-4]$/.test(event.key) && !this.outcome) {
          this.answer=Number(event.key)-1;const correct=this.answers[this.answer]===this.q[1];
          this.outcome=correct?'CORRECT':'WRONG';if(correct)this.score++;
          this.resultTime=0;this.cue(correct?1300:1301);event.preventDefault();
        }
      } else if(event.key==='CapsLock') {
        if(this.mode==='planetary-atlas'){this.index++;this.stateTime=0;}
        if(this.mode==='ion-storm'){this.colourOffset=(this.colourOffset||0)+37;}
      }
    }
    step(dt,g,w,h) {
      this.t+=dt;this.stateTime+=dt;this.frame++;
      this.background(g,w,h);
      if(this.error){this.text(g,this.error,20,30,14,'#ff8888');return;}
      if(!this.data)return;
      g.save();g.scale(this.scale,this.scale);g.imageSmoothingEnabled=false;
      const painter=this[this.mode.replaceAll('-','_')];
      if(painter)painter.call(this,g,dt);
      g.restore();
    }
    brain_cells(g,dt) {
      const labels=['One','Very Few','Few','Some','More','Many','Much','Schools','Herds','Flocks','Swarms'];
      const max=Math.max(1,1+labels.indexOf(this.setting('max-cells','Many'))*2);
      if(this.stateTime>this.duration('clear-every',60)){this.people=[];this.stateTime=0;}
      while(this.people.length<max)this.people.push({x:rand(45,this.w-45),y:rand(45,this.h-45),a:rand(0,17),vx:rand(-24,24),vy:rand(-20,20),life:rand(6,24)});
      for(const cell of this.people){cell.a+=dt*6;cell.life-=dt;if(cell.life>0){cell.x+=cell.vx*dt;cell.y+=cell.vy*dt;}
        if(cell.x<40 || cell.x>this.w-40)cell.vx*=-1;if(cell.y<40 || cell.y>this.h-40)cell.vy*=-1;
        this.group(g,1400,cell.a,cell.x,cell.y,{flip:cell.vx<0});}
      if(this.t>this.next){this.cue(1400,{cooldown:3});this.next=this.t+rand(6,12);}
    }
    tribbles(g,dt) {
      const labels=['Never','Rarely','Seldom','Average','Often','Rapidly','Explosive'];
      const interval=[Infinity,18,10,5,2.5,1.2,0.4][Math.max(0,labels.indexOf(this.setting('reproduce','Average')))];
      if(!this.people.length || this.t>this.next){
        if(this.people.length>180)this.people.splice(0,40);
        const parent=pick(this.people);this.people.push({id:1200+Math.floor(rand(0,5)),x:parent?clamp(parent.x+rand(-45,45),35,this.w-35):rand(35,this.w-35),y:parent?parent.y-25:-30,vx:rand(-12,12),vy:parent?-rand(25,60):20,floor:this.h-22-Math.floor(this.people.length/12)*12,born:this.t});
        this.next=this.t+interval;this.cue(1200,{cooldown:2});
      }
      for(const tribble of this.people){
        tribble.vy+=120*dt;tribble.y+=tribble.vy*dt;tribble.x=clamp(tribble.x+tribble.vx*dt,30,this.w-30);
        if(tribble.y>=tribble.floor){tribble.y=tribble.floor;tribble.vy=-Math.abs(tribble.vy)*.25;if(Math.abs(tribble.vy)<10)tribble.vy=0;}
        this.draw(g,tribble.id,tribble.x,tribble.y,{scale:Math.min(1,(this.t-tribble.born)*2+0.2)});
      }
      const klingon=['Never','Rarely','Seldom','Often','Very Often'].indexOf(this.setting('klingon','Seldom'));
      if(klingon>0 && this.stateTime>65/klingon){this.stateTime=0;this.klingonUntil=this.t+4;this.cue(1205);for(const tribble of this.people){tribble.vy=-rand(50,120);tribble.vx=rand(-50,50);}}
      if(this.t<(this.klingonUntil||0)){g.fillStyle='#596675';g.fillRect(this.w/2-65,this.h*.24-70,130,140);this.draw(g,1210,this.w/2,this.h*.24,{scale:1.2});}
    }
    horta(g,dt) {
      const count=clamp(Number(this.setting('horta','2'))||2,1,3),layer=this.layer.getContext('2d');
      while(this.people.length<count)this.people.push({x:rand(30,this.w-30),y:rand(30,this.h-30),angle:rand(0,Math.PI*2),turn:rand(1,5),frame:0});
      for(const horta of this.people){const px=horta.x,py=horta.y;horta.turn-=dt;horta.frame+=dt*8;
        if(horta.turn<0){horta.angle+=rand(-1.1,1.1);horta.turn=rand(1,5);}
        horta.x+=Math.cos(horta.angle)*dt*26;horta.y+=Math.sin(horta.angle)*dt*26;
        if(horta.x<15 || horta.x>this.w-15 || horta.y<15 || horta.y>this.h-15)horta.angle+=Math.PI;
        horta.x=clamp(horta.x,15,this.w-15);horta.y=clamp(horta.y,15,this.h-15);
        layer.strokeStyle='#080503';layer.lineWidth=24;layer.lineCap='round';layer.beginPath();layer.moveTo(px,py);layer.lineTo(horta.x,horta.y);layer.stroke();
      }
      g.drawImage(this.layer,0,0);
      for(const horta of this.people)this.draw(g,1640+Math.floor(horta.frame)%3,horta.x,horta.y,{scale:1.2,flip:Math.cos(horta.angle)<0});
      const redshirts=clamp(Number(this.setting('red-shirts','5'))||0,0,10);
      for(let i=0;i<redshirts;i++)this.draw(g,1615+i%4,(i*113+this.t*7)%this.w,55+(i*67)%(this.h-100));
      const fertility=['Never','Rarely','Seldom','Average','Often','Frequent','Explosive'].indexOf(this.setting('fertility','Average'));
      if(fertility>0 && this.t>this.next){const horta=pick(this.people);this.marks.push({x:horta.x,y:horta.y});this.next=this.t+30/fertility;this.cue(1600,{cooldown:4});}
      if(this.marks.length>45)this.marks.shift();for(const egg of this.marks)this.group(g,1660,0,egg.x,egg.y);
    }
    ion_storm(g,dt) {
      const layer=this.layer.getContext('2d'),length=this.setting('trail-length','1000 Lt-Yr');
      layer.fillStyle='rgba(0,0,0,'+(length==='Infinite'?0.001:0.18/(1+Number.parseFloat(length)/20))+')';layer.fillRect(0,0,this.w,this.h);
      const speed=['Impulse','Warp 1','Warp 2','Warp 4','Warp 8','Li2 Melts'].indexOf(this.setting('color-speed','Warp 8'))+1;
      const palettes=Object.values(this.data.palettes),style=['Hologram','Fluorescence','Laser','Radiation','Random','System Colors'].indexOf(this.setting('colors','Hologram'));
      const palette=palettes[(style<0?0:style)%Math.max(1,palettes.length)]||[];
      for(let i=0;i<180;i++){
        const a=this.t*0.35+i*0.051,b=this.t*0.23+i*0.079;
        const x=this.w/2+Math.sin(a*2.1)*Math.cos(b)*this.w*0.46,y=this.h/2+Math.cos(a)*Math.sin(b*1.6)*this.h*0.44;
        const c=palette[Math.floor(i+this.t*speed*6+(this.colourOffset||0))%Math.max(1,palette.length)];
        layer.fillStyle=c?'rgb('+c.join(',')+')':'hsl('+((i*3+this.t*speed*8)%360)+',90%,65%)';
        const size=this.flag('big-dots')?3:1.3;layer.fillRect(x,y,size,size);
      }
      g.drawImage(this.layer,0,0);
    }
    space(g,dt) {
      if(this.stateTime>this.duration('redraw-every',900)){this.people=[];this.stateTime=0;}
      this.starfield(g,true);
      const nebulas=Number(this.setting('nebulae','3'))||0;
      for(let i=0;i<nebulas;i++){const x=(i*217+70)%this.w,y=(i*123+50)%this.h;this.draw(g,50+i%10,x,y,{scale:2.2,alpha:.6});}
      const count=clamp(Number(this.setting('ships','3'))||0,0,10);
      while(this.people.length<count)this.people.push({x:rand(-120,this.w),y:rand(60,this.h-60),speed:rand(8,30),id:pick([2000,2005,2010,2015,3000,3002,3004]),flip:Math.random()<0.5});
      for(const ship of this.people.slice(0,count)){ship.x+=ship.speed*dt;if(ship.x>this.w+180){ship.x=-180;ship.y=rand(60,this.h-60);}this.draw(g,ship.id,ship.x,ship.y,{flip:ship.flip,scale:ship.id<3000?0.8:1});}
    }
    final_frontier(g,dt) {
      this.starfield(g,true);const cycle=this.stateTime%70;
      if(this.flag('spin-planets')) {const x=this.w*.8,y=this.h*.65,r=70;const gradient=g.createRadialGradient(x-20,y-20,0,x,y,r);gradient.addColorStop(0,'#b18d61');gradient.addColorStop(1,'#2a1a12');g.fillStyle=gradient;g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fill();}
      const pass=(cycle%14)/14,x=-180+pass*(this.w+360),y=this.h*.52+Math.sin(pass*Math.PI)*70;
      this.draw(g,pass<0.45?1810:1811,x,y,{scale:0.45+Math.sin(pass*Math.PI)*1.4,flip:Math.floor(cycle/14)%2===1});
      if(this.flag('show-title',true) && cycle>7 && cycle<24)this.draw(g,1880,this.w/2,this.h*.24,{scale:Math.min(1.3,this.w/430),alpha:Math.min(1,(cycle-7)/2,(24-cycle)/2)});
      const credits=['Starring','WILLIAM SHATNER','LEONARD NIMOY','DeFOREST KELLEY'];
      if(cycle>=25 && cycle<57)this.text(g,credits[Math.floor((cycle-25)/8)],this.w/2,this.h*.8,25,'#75b9f9','center');
      if(this.t>this.next){this.cue(1800);this.next=this.t+70;}
    }
    spock(g,dt) {
      const cycle=this.stateTime%36;
      const x=this.w*(.3+.4*(Math.sin(this.t*.05)+1)/2),y=this.h*.65;
      let alpha=cycle<3?cycle/3:cycle>33?(36-cycle)/3:1;
      const pose=cycle>=21 && cycle<28?1:cycle>=28 && cycle<33?2:0;
      this.group(g,3215,pose,x,y,{alpha});
      this.group(g,3200,Math.floor(this.t/3)%3,x+(pose===1?20:pose===2?12:2),y-(pose===2?32:58),{alpha});
      if(cycle<3 || cycle>33){g.strokeStyle='#89d6ff';for(let i=0;i<9;i++){const bx=x-35+Math.random()*70;g.beginPath();g.moveTo(bx,y-85);g.lineTo(bx,y+50);g.stroke();}}
      if(cycle>=4 && cycle<12)this.draw(g,3300,x-26,y-25);
      if(cycle>=12 && cycle<21)this.draw(g,3301,x-24,y-12);
      if(cycle>=21 && cycle<28){g.strokeStyle='#70c6ff';g.lineWidth=2;g.beginPath();g.moveTo(x-38,y-40);g.lineTo(x-140,y-70);g.stroke();if(this.frame%15===0)this.marks.push({x:x-140,y:y-70});}
      if(cycle>=28 && cycle<33)this.draw(g,1640+Math.floor(this.t*5)%3,x+30,y+62);
      if(this.marks.length>5)this.marks.shift();for(const hole of this.marks){g.fillStyle='#000';g.beginPath();g.ellipse(hole.x,hole.y,26,15,0,0,Math.PI*2);g.fill();}
      if(this.t>this.next){this.cue(1500+Math.floor((this.t/36)%9));this.next=this.t+36;}
    }
    tholian_web(g,dt) {
      if(this.flag('clear-screen-first',true))this.starfield(g);
      const speed={Slow:10,Medium:18,Fast:30}[this.setting('ship-speed','Medium')]||18;
      const count=Math.min(30,Math.floor(this.stateTime*speed/20)),cx=this.w/2,cy=this.h/2;
      this.draw(g,1810,cx,cy,{scale:.7});g.strokeStyle='#b8d6fb';g.lineWidth=1;
      for(let i=0;i<count;i++){const a=i*Math.PI*2/30,b=a+Math.PI*0.75;g.beginPath();g.moveTo(cx+Math.cos(a)*230,cy+Math.sin(a)*150);g.lineTo(cx+Math.cos(b)*230,cy+Math.sin(b)*150);g.stroke();}
      const a=this.stateTime*speed/100;this.group(g,4000,0,cx+Math.cos(a)*230,cy+Math.sin(a)*150,{scale:2});
      if(count>=30 && this.stateTime>50)this.stateTime=0;
    }
    communications(g,dt) {
      const presets=this.data.strings['1701']||['Out to lunch.'];const selected=this.setting('message','Random');
      if(this.stateTime>20){this.stateTime=0;this.index++;}
      const labels=['Out to Lunch','Gone...','Neutral Zone','Nomad','Spock','Herbert!','Destruct','Lower Shields'];
      const index=selected==='Random'?this.index%presets.length:Math.max(0,labels.indexOf(selected));
      const message=selected==='Custom'?this.setting('custom-message','Live long and prosper.'):presets[index%presets.length];
      const style=this.setting('style','Random'),effective=style==='Random'?['Subspace 24','Beam 24','Hortavetica 22','Zap Klingon 30'][this.index%4]:style;
      const size=/10/.test(effective)?18:/30/.test(effective)?30:24;
      const show=message.slice(0,Math.floor(this.stateTime*(effective.startsWith('Beam')?20:10)));
      const pad=40,font=effective.startsWith('Zap')?103:effective.startsWith('Horta')?104:/10/.test(effective)?100:102;
      this.bitmapText(g,show,pad,this.h*.34,this.w-pad*2,font,effective.startsWith('Zap')?'#f4ab4b':'#83daff');
      if(effective.startsWith('Horta'))this.group(g,2610,this.t*8,Math.min(this.w-40,40+show.length*10),this.h*.55);
      if(effective.startsWith('Beam') && this.stateTime<3){g.fillStyle='#79b7e0';for(let i=0;i<60;i++)g.fillRect(rand(30,this.w-30),rand(this.h*.3,this.h*.65),1,rand(3,20));}
      if(this.t>this.next){this.cue(1700);this.next=this.t+20;}
    }
    bitmapText(g,text,x,y,width,id,colour) {
      const font=this.data.fonts?.[String(id)],image=font&&this.images[font.bitmap];
      if(!image){this.wrap(g,text,x,y,width,20,8,colour);return;}
      const key=font.bitmap+colour;
      if(!this.tints[key]){
        const c=document.createElement('canvas');c.width=image.width;c.height=image.height;
        const ctx=c.getContext('2d');ctx.drawImage(image,0,0);ctx.globalCompositeOperation='source-in';ctx.fillStyle=colour;ctx.fillRect(0,0,c.width,c.height);this.tints[key]=c;
      }
      let px=x,py=y;
      for(const char of String(text)){
        const n=char.charCodeAt(0)-font.first,offset=font.offsets[n];
        const w=offset===undefined?font.space:(font.offsets[n+1]??image.width)-offset;
        if(char==='\n' || px+w>x+width){px=x;py+=image.height+7;if(char==='\n')continue;}
        if(py>this.h-40)break;
        if(offset!==undefined)g.drawImage(this.tints[key],offset,0,w,image.height,px,py,w,image.height);
        px+=w;
      }
    }
    final_exam(g,dt) {
      this.starfield(g);if(!this.q)return;
      this.questionTime+=dt;const limit=Number.parseFloat(this.setting('timer','20 Seconds'))||20;
      if(this.outcome){this.resultTime+=dt;if(this.resultTime>3)this.resetQuestion();}
      else if(this.questionTime>=limit){
        this.outcome=this.interactive?'TIME UP':this.flag('show-answer',true)?'ANSWER':'';
        this.resultTime=0;
        if(!this.interactive && !this.outcome)this.resetQuestion();
      }
      this.text(g,'STARFLEET ACADEMY',this.w/2,25,24,'#e5b458','center');
      this.text(g,'FINAL EXAM',this.w/2,60,18,'#8ac9f5','center');
      this.wrap(g,this.q[0],45,115,this.w-90,18,4);
      for(let i=0;i<this.answers.length;i++){
        const correct=this.answers[i]===this.q[1],reveal=this.outcome && this.flag('show-answer',true);
        this.wrap(g,(i+1)+'. '+this.answers[i],65,225+i*43,this.w-120,16,2,reveal&&correct?'#7fe488':this.answer===i?'#ff8a76':'#b3d4ef');
      }
      if(!this.flag('text-only') && this.t<5400){this.group(g,3730,this.t*3,25,this.h-70);this.group(g,3740,this.t*4,this.w-30,this.h-65);}
      const hint=this.interactive?'1–4: answer · Score '+this.score:window.AfterDarkInteraction?.available===false?'Review mode':'Press '+(window.AfterDarkInteraction?.keyName||'NumLock')+' to take the exam';
      this.text(g,this.outcome||hint,this.w/2,this.h-37,14,'#e6bf70','center');
      g.fillStyle='#3c6486';g.fillRect(40,this.h-13,(this.w-80)*clamp(1-this.questionTime/limit,0,1),3);
    }
    ship_panels(g,dt) {
      const names=['Chronometer','Coolant Temp.','Eng. Panel','Food Disp.','Intercom','M-5 Computer','Shuttle Panel',"Spock's Screen"];
      if(this.stateTime>this.duration('redraw-every',15)){this.stateTime=0;this.index++;this.cue(1100+this.index%11);}
      const choice=this.setting('display','Random'),index=choice==='Random'?this.index%8:Math.max(0,names.indexOf(choice));
      this.panel(g,names[index],this.w*.1,this.h*.12,this.w*.8,this.h*.75);
      const x=this.w*.16,y=this.h*.26,W=this.w*.68,H=this.h*.5;
      if(index===0){this.text(g,new Date().toLocaleTimeString(),this.w/2,this.h*.39,48,'#f0b66d','center');this.text(g,'SHIP TIME · U.S.S. ENTERPRISE',this.w/2,this.h*.62,15,'#a3d1ff','center');}
      else if(index===1){
        for(let i=0;i<4;i++){
          const cx=x+W*(i+.5)/4,temp=75+Math.sin(this.t*.35+i)*35;
          g.strokeStyle='#aac8cf';g.strokeRect(cx-15,y+10,30,H-35);
          g.fillStyle=temp>90?'#df7459':'#78b2cf';g.fillRect(cx-10,y+H-30-(H-55)*temp/130,20,(H-55)*temp/130);
          this.text(g,Math.round(temp)+' K',cx,y+H-15,12,'#edb974','center');
        }
      }
      else if(index===2){
        for(let i=0;i<3;i++){
          const cx=x+W*(i+.5)/3,cy=y+H*.48,r=Math.min(W/7,H*.33),angle=-Math.PI+(.2+.6*(Math.sin(this.t*.4+i)+1)/2)*Math.PI;
          g.strokeStyle='#86b7ce';g.lineWidth=2;g.beginPath();g.arc(cx,cy,r,Math.PI,Math.PI*2);g.stroke();
          g.strokeStyle='#e4ac66';g.beginPath();g.moveTo(cx,cy);g.lineTo(cx+Math.cos(angle)*r*.85,cy+Math.sin(angle)*r*.85);g.stroke();
          this.text(g,['IMPULSE','WARP','POWER'][i],cx,cy+18,13,'#91bfde','center');
        }
      }
      else if(index===3){const items=['COFFEE','CHICKEN SANDWICH','VULCAN SOUP','PLUMEEK SOUP'];for(let i=0;i<4;i++){g.fillStyle=i===Math.floor(this.t/3)%4?'#e29e59':'#294363';g.fillRect(x,y+i*42,W,31);this.text(g,items[i],x+12,y+i*42+7,15,i===Math.floor(this.t/3)%4?'#111':'#d5e9ff');}}
      else if(index===4){this.group(g,3600,0,this.w*.5,this.h*.47);for(let i=0;i<8;i++){g.fillStyle=Math.sin(this.t*5+i)>0?'#c35047':'#3d2020';g.fillRect(x+W-50,y+i*18,25,8);}}
      else if(index===7){this.draw(g,3601,this.w*.5,this.h*.48,{scale:1.6});}
      else if(index===5){
        this.text(g,'M-5 MULTITRONIC UNIT',x,y,18,'#a9e4bc');
        for(let row=0;row<8;row++)this.text(g,((Math.floor(this.t*2)+row)*7919).toString(2).padStart(28,'0'),x,y+35+row*22,14,row%3?'#83c2d7':'#d9b36e');
      }
      else if(index===6){
        const cx=x+W*.5,cy=y+H*.47,r=H*.38;g.strokeStyle='#7dadb1';g.lineWidth=1;
        for(let i=1;i<=3;i++){g.beginPath();g.arc(cx,cy,r*i/3,0,Math.PI*2);g.stroke();}
        g.beginPath();g.moveTo(cx-r,cy);g.lineTo(cx+r,cy);g.moveTo(cx,cy-r);g.lineTo(cx,cy+r);g.stroke();
        g.fillStyle='#e7b16f';g.fillRect(cx+Math.sin(this.t*.3)*r*.6-3,cy+Math.cos(this.t*.2)*r*.5-3,6,6);
        this.text(g,'SHUTTLE APPROACH',cx,y+H-8,13,'#a8d6ec','center');
      }
      else {for(let row=0;row<6;row++){const width=W*(.2+.75*(Math.sin(this.t*.7+row*1.3)+1)/2);g.fillStyle=['#e1a255','#6ea2db','#c76c68'][row%3];g.fillRect(x,y+row*(H/6),width,H/9);for(let col=0;col<8;col++){g.fillStyle=Math.sin(row+col+this.t*2)>0?'#90c8ff':'#1c3449';g.fillRect(x+col*W/8,y+row*(H/6)+H/10,7,5);}}}
    }
    panel(g,label,x,y,w,h) {
      g.fillStyle='#173047';g.fillRect(x,y,w,h);g.fillStyle='#d79555';g.fillRect(x,y,w,25);g.fillStyle='#050b11';g.fillRect(x+10,y+35,w-20,h-45);
      this.text(g,label.toUpperCase(),x+13,y+5,15,'#080c13');
    }
    sickbay(g,dt) {
      const x=this.w*.12+Math.sin(this.t*.03)*15,y=this.h*.13+Math.cos(this.t*.025)*8,W=this.w*.76,H=this.h*.7;this.panel(g,'SICKBAY · BIOFUNCTION MONITOR',x,y,W,H);
      for(let row=0;row<4;row++){
        const ry=y+58+row*H*.18;this.group(g,1000,row,x+57,ry+12);
        g.strokeStyle=['#e4d352','#96df9b','#e58b6b','#81b4e6'][row];g.lineWidth=1.6;g.beginPath();
        for(let i=0;i<200;i++){const px=x+110+i*(W-140)/200,phase=(i*.12-this.t*3+row)%6;const spike=phase>2.8&&phase<3.5?Math.sin((phase-2.8)*9)*20:Math.sin(phase*5)*2;const py=ry+20+spike;if(i)g.lineTo(px,py);else g.moveTo(px,py);}g.stroke();
        this.text(g,String(Math.floor(60+row*12+Math.sin(this.t+row)*4)),x+W-64,ry,17,'#b6e1a5');
      }
      if(this.flag('diagnostic-text',true))this.text(g,'HUMAN · VITAL SIGNS NOMINAL',this.w/2,y+H+12,14,'#81c3b8','center');
      if(this.flag('mccoy-s-quotes',true) && this.t>this.speech){this.cue(1000+this.soundIndex++%8);this.speech=this.t+rand(12,24);}
    }
    scottys_files(g,dt) {
      const pages=[[2800,2810,2820],[2830,2840],[2850],[2860],[2875],[2885],[2900],[2910],[2930],[2940],[2955]];
      const titles=['U.S.S. ENTERPRISE','COMMUNICATOR','PHASER','UNIVERSAL TRANSLATOR','VULCAN LYRETTE','STARFLEET EQUIPMENT','TRICORDER','STARSHIP SYSTEMS','BRIDGE LAYOUT','SHUTTLECRAFT','ENGINEERING'];
      const period=12+this.duration('pause',30);
      if(this.stateTime>period){this.stateTime=0;this.index++;}
      const page=this.index%pages.length,groups=pages[page],W=this.w*.62,H=this.h*.7,x0=this.w*.04,y0=this.h*.2;
      this.text(g,"SCOTTY'S FILES · STARFLEET TECHNICAL",this.w/2,25,18,'#83d3f7','center');
      this.text(g,titles[page],this.w*.7,y0-25,12,'#b7e7ff');
      const reveal=clamp(this.stateTime/10,0,1);
      for(let i=0;i<groups.length;i++){
        const group=this.data.groups[String(groups[i])];if(!group)continue;
        const cellH=H/groups.length,scale=Math.min(W/group.w,(cellH-14)/group.h,1.5);
        const cx=x0+W/2,cy=y0+(i+.5)*cellH;
        g.save();g.beginPath();g.rect(x0,y0+i*cellH,W,cellH*reveal);g.clip();
        // The original monochrome resources are incremental drawing layers.
        // Composite them into one schematic instead of showing a sprite grid.
        for(const id of group.frames)this.draw(g,id,cx,cy,{scale});
        g.restore();
      }
      const text=this.data.strings['128']||[];const starts=text.map((line,index)=>line.length>15 && line===line.toUpperCase()?index:-1).filter(n=>n>=0);
      const start=starts[page%Math.max(1,starts.length)]||0;
      let y=y0;for(const line of text.slice(start,start+15)){y+=this.wrap(g,line,this.w*.71,y,this.w*.26,10,2,'#83badb')+7;if(y>this.h-45)break;}
    }
    planetary_atlas(g,dt) {
      if(this.flag('stars',true))this.starfield(g);
      const planets=this.data.planets;if(!planets.length)return;
      const period=12+this.duration('pause',30);if(this.stateTime>period){this.stateTime=0;this.index++;}
      const planet=planets[this.index%planets.length],radius=Math.min(this.h*.31,this.w*.24),cx=this.flag('planet-only')?this.w/2:this.w*.3,cy=this.h*.49;
      if(this.frame%3===0 || !this.planetImage || this.planetID!==planet.id){this.planetID=planet.id;this.planetImage=this.makePlanet(planet);}
      g.drawImage(this.planetImage,cx-radius,cy-radius,radius*2,radius*2);
      if(!this.flag('planet-only')){
        this.text(g,planet.name||'PLANETARY ATLAS',this.w*.57,this.h*.19,20,'#f4c075');
        const attributes=planet.attributes||[];
        this.wrap(g,['CLASS '+(attributes[1]||'?'),'STAR: '+(attributes[2]||'?'),'SPECIES: '+(attributes[3]||'?'),'UFP: '+(attributes[4]||'?')].join(' · '),this.w*.57,this.h*.28,this.w*.39,12,5);
        this.wrap(g,planet.description,this.w*.57,this.h*.45,this.w*.39,12,12);
      }
    }
    makePlanet(planet) {
      const c=document.createElement('canvas');c.width=c.height=128;const g=c.getContext('2d'),pixels=g.createImageData(128,128);
      const tex=planet.texture||[];
      const palette=this.data.palettes[String(tex[6])]||([[30,60,110],[50,105,160],[50,120,70],[115,150,80],[180,170,120],[230,230,220]]);
      const colours=palette;
      for(let y=0;y<128;y++)for(let x=0;x<128;x++){
        const nx=(x-63.5)/63,ny=(y-63.5)/63,r=nx*nx+ny*ny;if(r>1)continue;
        const nz=Math.sqrt(1-r),longitude=Math.atan2(nx,nz)+this.t*.035,latitude=Math.asin(ny);
        const noise=Math.sin(longitude*(3+(tex[2]||2)%9)+Math.sin(latitude*7))*Math.cos(latitude*(3+(tex[3]||1)%13))+.35*Math.sin(longitude*23+latitude*18);
        const index=clamp(Math.floor((noise+1.5)*colours.length/3),0,colours.length-1),colour=colours[index]||[100,140,170];
        const shade=.17+.83*Math.max(0,(-nx*.5-ny*.3+nz*.8)/1.04),i=(y*128+x)*4;
        pixels.data[i]=colour[0]*shade;pixels.data[i+1]=colour[1]*shade;pixels.data[i+2]=colour[2]*shade;pixels.data[i+3]=255;
      }
      g.putImageData(pixels,0,0);return c;
    }
    mission(g,dt) {
      this.starfield(g);const W=this.w,H=this.h;
      g.fillStyle='#332c2a';g.beginPath();g.moveTo(0,H);g.lineTo(W*.15,H*.6);g.lineTo(W*.85,H*.6);g.lineTo(W,H);g.fill();
      this.panel(g,'MAIN VIEWSCREEN',W*.2,H*.07,W*.6,H*.47);
      const turn=Math.floor(this.t/16)%5;this.draw(g,[1810,3000,3002,3004,2000][turn],W*.5,H*.32,{scale:.75});
      // Kirk's torso and head are separate resources; 4230 is the alien/gag set.
      this.group(g,3430,Math.floor(this.t/8)%2,W*.5,H*.8,{scale:.9});
      this.group(g,3450,Math.floor(this.t/3)%9,W*.5,H*.8-79,{scale:.9});
      this.group(g,3330,0,W*.12,H*.74,{scale:.65});
      this.group(g,3360,Math.floor(this.t/4)%5,W*.12+29,H*.74-28,{scale:.65});
      if(turn===4)this.group(g,4230,Math.floor(this.t/80)%3,W*.5,H*.32,{scale:.9});
      for(let i=0;i<14;i++){g.fillStyle=Math.sin(this.t*2+i)>0?'#ba6d4b':'#25426a';g.fillRect(W*.04+i*W*.065,H*.93,W*.045,8);}
      if(turn===3){g.strokeStyle='#65b7ec';g.lineWidth=3;g.beginPath();g.moveTo(W*.5,H*.46);g.lineTo(W*.5,H*.29);g.stroke();}
      if(this.t>this.next){const cues=window.AfterDarkAudio?.catalog()||[];if(cues.length)this.cue(cues[this.soundIndex++%cues.length].id);this.next=this.t+rand(9,17);}
    }
    sounder(g,dt) {
      const audio=window.AfterDarkAudio;
      if(this.currentSound){
        if(this.soundPending || audio?.isPlaying(this.currentSound))return;
        this.currentSound=null;this.next=this.t+this.duration('delay',0);
      }
      if(this.t<this.next)return;
      const catalog=window.AfterDarkAudio?.catalog()||[];
      const collection=this.setting('sounds','Jim clip'),custom=!!this.setting('sound-directory',''),available=custom?catalog.map(cue=>cue.id):collection==='Jim clip'?['jim']:catalog.map(cue=>cue.id).filter(key=>key!=='jim');
      if(custom && !available.length){this.text(g,'No WAV files found in the selected folder.',20,30,14,'#ffb47c');return;}
      const keys=available.length?available:['jim'],sequence=this.setting('sequence','In Order');
      if(sequence==='Shuffle' && (!this.soundOrder || this.soundIndex%keys.length===0))this.soundOrder=shuffled(keys);
      const key=sequence==='Random'?pick(keys):sequence==='Shuffle'?this.soundOrder[this.soundIndex%keys.length]:keys[this.soundIndex%keys.length];
      this.soundIndex++;this.currentSound=key;this.soundPending=true;
      Promise.resolve(this.cue(key)).then(started=>{
        this.soundPending=false;
        if(!started){this.currentSound=null;this.next=this.t+2+this.duration('delay',0);if(audio?.status().error)this.error=audio.status().error;}
      });
    }
  }
  AD.define('after-dark-star-trek',function(el){
    const sim=new Trek(el),base=(AD.setting(el,'art')||'').replace(/\/$/,'');
    fetch(AD.bust(base+'/index.json')).then(response=>{if(!response.ok)throw Error('Cannot load Star Trek resources');return response.json();}).then(async data=>{
      const images={};await Promise.all(Object.entries(data.bitmaps).map(([id,meta])=>new Promise((resolve,reject)=>{const image=new Image();image.onload=()=>{images[id]=image;resolve();};image.onerror=()=>reject(Error('Cannot decode Star Trek bitmap '+id));image.src=AD.bust(base+'/'+meta.file);})));sim.loaded(data,images);
    }).catch(error=>{sim.error=String(error);console.error(error);});
    return sim;
  });
  window.AfterDarkStarTrek=Trek;
})();
