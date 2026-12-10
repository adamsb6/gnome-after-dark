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
      // Reference recordings and the original instrument dimensions use a
      // 640x360 stage. Keep sprite proportions on wide displays instead of
      // expanding the logical world to 853x480 and shrinking every instrument.
      this.nativeW=w;this.nativeH=h;this.scale=Math.min(w/640,h/360);this.w=w/this.scale;this.h=h/this.scale;
      this.desktop=AD.desktop(w,h);
      this.layer=document.createElement('canvas');this.layer.width=Math.ceil(this.w);this.layer.height=Math.ceil(this.h);
      this.people=[];this.marks=[];this.stateTime=0;
    }
    loaded(data,images) {
      this.data=data;this.images=images;
      if(this.mode==='final-exam')this.questions=Object.entries(data.strings).filter(([id,items])=>Number(id)>=2001 && items.length>=5 && items[0]).map(([,items])=>items.slice(0,5));
      this.resetQuestion();
    }
    image(id,tint='#50d7ff') {
      id=String(id);const image=this.images[id],meta=this.data?.bitmaps[id];
      if(!image || !meta?.monochrome)return image;
      const key=id+':'+tint;
      if(!this.tints[key]) {
        const colour=/^#[0-9a-f]{6}$/i.test(tint)?Number.parseInt(tint.slice(1),16):0x50d7ff;
        const c=document.createElement('canvas');c.width=image.width;c.height=image.height;
        const g=c.getContext('2d');g.drawImage(image,0,0);const pixels=g.getImageData(0,0,c.width,c.height);
        for(let i=0;i<pixels.data.length;i+=4){const on=pixels.data[i]>128;pixels.data[i]=(colour>>16)&255;pixels.data[i+1]=(colour>>8)&255;pixels.data[i+2]=colour&255;pixels.data[i+3]=on?255:0;}
        g.putImageData(pixels,0,0);this.tints[key]=c;
      }
      return this.tints[key];
    }
    draw(g,id,x,y,opts={}) {
      const image=this.image(id,opts.tint);if(!image)return;
      const scale=opts.scale||1;
      g.save();g.globalAlpha=opts.alpha??1;g.translate(x,y);if(opts.angle)g.rotate(opts.angle);if(opts.flip)g.scale(-1,1);
      g.drawImage(image,-image.width*scale/2,-image.height*scale/2,image.width*scale,image.height*scale);g.restore();
    }
    group(g,id,frame,x,y,opts={}) {const frames=this.frames(id);if(frames.length)this.draw(g,frames[((Math.floor(frame)%frames.length)+frames.length)%frames.length],x,y,opts);}
    text(g,text,x,y,size=16,colour='#7bd6ff',align='left') {g.font=size+'px monospace';g.fillStyle=colour;g.textAlign=align;g.textBaseline='top';g.fillText(String(text),x,y);}
    technicalFont(size,bold) {
      const id=bold?'102':size<=12?'100':'101';
      return this.data?.fonts?.[id];
    }
    technicalMeasure(text,size=14,bold=false) {
      const font=this.technicalFont(size,bold),image=font&&this.images[font.bitmap];
      if(!image)return String(text).length*size*.6;
      let width=0;
      for(const char of String(text)) {
        const n=char.charCodeAt(0)-font.first,offset=font.offsets[n];
        width+=offset===undefined?font.space:(font.offsets[n+1]??image.width)-offset;
      }
      return width*size/image.height;
    }
    technicalText(g,text,x,y,size=14,colour='#e9b56d',align='left',bold=false) {
      const font=this.technicalFont(size,bold),image=font&&this.images[font.bitmap];
      if(!image){this.text(g,text,x,y,size,colour,align);return this.technicalMeasure(text,size,bold);}
      const key='technical:'+font.bitmap+colour;
      if(!this.tints[key]) {
        const c=document.createElement('canvas');c.width=image.width;c.height=image.height;
        const ctx=c.getContext('2d');ctx.drawImage(image,0,0);ctx.globalCompositeOperation='source-in';
        ctx.fillStyle=colour;ctx.fillRect(0,0,c.width,c.height);this.tints[key]=c;
      }
      const scale=size/image.height,lines=String(text).split('\n');let maximum=0;
      for(let line=0;line<lines.length;line++) {
        const width=this.technicalMeasure(lines[line],size,bold);maximum=Math.max(maximum,width);
        g.save();g.translate(x-(align==='center'?width/2:align==='right'?width:0),y+line*(size+3));g.scale(scale,scale);
        let px=0;
        for(const char of lines[line]) {
          const n=char.charCodeAt(0)-font.first,offset=font.offsets[n];
          const advance=offset===undefined?font.space:(font.offsets[n+1]??image.width)-offset;
          if(offset!==undefined)g.drawImage(this.tints[key],offset,0,advance,image.height,px,0,advance,image.height);
          px+=advance;
        }
        g.restore();
      }
      return maximum;
    }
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
          this.resultTime=0;this.cue(correct?1000:1501);event.preventDefault();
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
      if(this.brainPurge?.layer!==this.layer)this.brainPurge=null;
      if(!this.brainPurge && this.stateTime>this.duration('clear-every',60)){
        this.brainPurge={start:this.t,layer:this.layer};
        this.people.forEach((cell,i)=>{cell.detach={x:cell.x,y:cell.y,dx:rand(-10,10),delay:i*.35};});
      }
      // Cells enter one at a time, tumble continuously, and travel across the
      // desktop. They do not stop in place after an arbitrary lifetime.
      if(this.brainArrival===undefined)this.brainArrival=this.t+6;
      if(!this.brainPurge && this.people.length<max && this.t>=this.brainArrival){
        const right=Math.random()<.5;
        this.people.push({x:right?this.w+35:-35,y:rand(35,this.h-35),a:rand(0,17),vx:(right?-1:1)*rand(12,24),vy:rand(-7,7)});
        this.brainArrival=this.t+rand(4,8);this.cue(1800,{cooldown:3});
      }
      for(const cell of this.people){cell.a+=dt*4;
        if(this.brainPurge){
          const elapsed=this.t-this.brainPurge.start-cell.detach.delay,p=clamp(elapsed/.65,0,1);
          // BRAINCEL 4:45da sends detached cells toward the bottom with small
          // horizontal jitter. Use a straight path, without invented gravity.
          cell.x=cell.detach.x+cell.detach.dx*p;cell.y=cell.detach.y+(this.h+65-cell.detach.y)*p;
          cell.dropped=p>=1;
        } else {
          cell.x+=cell.vx*dt;cell.y+=cell.vy*dt;
          if(cell.x < -60)cell.x=this.w+60;if(cell.x>this.w+60)cell.x=-60;
          if(cell.y<25 || cell.y>this.h-25)cell.vy*=-1;
        }
        if(!cell.dropped)this.group(g,1400,cell.a,cell.x,cell.y,{flip:cell.vx<0});}
      if(this.brainPurge){
        // Original 3:17b1..18ab ramps every palette entry toward white and
        // back over twenty 50ms steps, repeating until the cells detach.
        const step=Math.floor((this.t-this.brainPurge.start)*20)%20,alpha=Math.min(step,20-step)/11;
        g.save();g.globalAlpha=alpha;g.fillStyle='#ffffff';g.fillRect(0,0,this.w,this.h);g.restore();
        this.people=this.people.filter(cell=>!cell.dropped);
        if(!this.people.length){this.brainPurge=null;this.stateTime=0;this.brainArrival=this.t+4;}
      }
    }
    tribbles(g,dt) {
      const labels=['Never','Rarely','Seldom','Average','Often','Rapidly','Explosive'];
      const interval=[Infinity,18,10,5,2.5,1.2,0.4][Math.max(0,labels.indexOf(this.setting('reproduce','Average')))];
      if(!this.people.length || this.t>this.next){
        // The original drops full-size tribbles into irregular piles. A global
        // floor based on population makes an artificial staircase across space.
        if(this.people.length>220)this.people=[];
        const id=1200+Math.floor(rand(0,5)),meta=this.data.bitmaps[id];
        const x=rand(meta.w/2,this.w-meta.w/2),y=-meta.h/2;
        this.people.push({id,x,y,vx:rand(-7,7),vy:35,resting:false,halfW:meta.w/2,halfH:meta.h/2});
        this.next=this.t+interval;this.cue(1600,{cooldown:2});
      }
      for(const tribble of this.people){
        if(!tribble.resting){
          const previous=tribble.y;tribble.vy+=180*dt;tribble.y+=tribble.vy*dt;
          tribble.x=clamp(tribble.x+tribble.vx*dt,tribble.halfW,this.w-tribble.halfW);
          let floor=this.h-tribble.halfH;
          for(const other of this.people){
            if(other===tribble || !other.resting)continue;
            const overlap=Math.abs(tribble.x-other.x)/(tribble.halfW+other.halfW);
            const top=other.y-other.halfH*.72-tribble.halfH*.72;
            if(overlap<.7 && previous<=top+4)floor=Math.min(floor,top);
          }
          if(tribble.y>=floor && tribble.vy>=0){tribble.y=floor;tribble.vy=0;tribble.resting=true;}
        }
        this.draw(g,tribble.id,tribble.x,tribble.y);
      }
      const klingon=['Never','Rarely','Seldom','Often','Very Often'].indexOf(this.setting('klingon','Seldom'));
      if(klingon>0 && this.stateTime>65/klingon){
        this.stateTime=0;this.klingonUntil=this.t+4;this.cue(1602);
        for(const tribble of this.people){tribble.resting=false;tribble.vy=-rand(90,180);tribble.vx=rand(-45,45);}
      }
      // The Klingon is already a complete viewscreen resource, including its
      // blue surround; do not invent a tall grey frame around it.
      if(this.t<(this.klingonUntil||0))this.draw(g,1210,this.w/2,this.h*.22);
    }
    horta(g,dt) {
      const count=clamp(Number(this.setting('horta','2'))||2,1,3),layer=this.layer.getContext('2d');
      if(!this.hortaPaths || this.hortaPaths.layer!==this.layer){
        layer.clearRect(0,0,this.w,this.h);
        this.hortaPaths=Array.from({length:6},(_,i)=>({left:i===0?0:rand(0,this.w*.4),right:i===5?this.w:rand(this.w*.6,this.w),y:24+i*(this.h-48)/5,phase:rand(0,6),points:[],columns:new Set()}));
        this.hortaPaths.layer=this.layer;
      }
      while(this.people.length<count){const i=this.people.length,path=(i*3+2)%6,p=this.hortaPaths[path];this.people.push({path,x:i%2?p.right:p.left,direction:i%2?-1:1,frame:0});}
      const pathY=(path,x)=>path.y+Math.sin(x/95+path.phase)*7;
      for(const horta of this.people){let path=this.hortaPaths[horta.path];horta.frame+=dt*6;
        horta.x+=horta.direction*dt*19;
        if(horta.x<path.left || horta.x>path.right){horta.direction*=-1;horta.path=(horta.path+1)%6;path=this.hortaPaths[horta.path];horta.x=horta.direction>0?path.left:path.right;}
        const column=Math.round(horta.x/3);if(!path.columns.has(column)){path.columns.add(column);path.points.push({x:horta.x,y:pathY(path,horta.x)});path.sorted=null;}
      }
      layer.clearRect(0,0,this.w,this.h);
      // Original rock platforms and the thinner, round-ended green tubes
      // occupy distinct horizontal levels. Keep the rest of the screen clear.
      for(const i of [0,4]){const p=this.hortaPaths[i];for(let x=p.left;x<p.right;x+=64)this.draw(layer,1671,x+32,p.y,{alpha:.65});}
      for(const path of this.hortaPaths){if(!path.points.length)continue;
        // One path stroke per border avoids accumulating opaque round caps on
        // top of the tube's dark center as each new segment is added.
        const points=path.sorted||(path.sorted=path.points.slice().sort((a,b)=>a.x-b.x));
        for(const [width,colour] of [[34,'#376c5a'],[26,'#43846c'],[18,'#2e6652']]){layer.strokeStyle=colour;layer.lineWidth=width;layer.lineCap='round';layer.beginPath();points.forEach((p,i)=>i?layer.lineTo(p.x,p.y):layer.moveTo(p.x,p.y));layer.stroke();}
        for(const point of [points[0],points.at(-1)])this.draw(layer,1611,point.x,point.y);
      }
      g.drawImage(this.layer,0,0);
      for(const horta of this.people){const path=this.hortaPaths[horta.path];this.draw(g,1640+Math.floor(horta.frame)%3,horta.x,pathY(path,horta.x)-8,{flip:horta.direction<0});}
      const redshirts=clamp(Number(this.setting('red-shirts','5'))||0,0,10);
      for(let i=0;i<redshirts;i++){const path=this.hortaPaths[(i*2)%6],x=path.left+(i*79+this.t*18)%Math.max(1,path.right-path.left);this.draw(g,1615+Math.floor(this.t*6+i)%4,x,pathY(path,x)-17);}
      const fertility=['Never','Rarely','Seldom','Average','Often','Frequent','Explosive'].indexOf(this.setting('fertility','Average'));
      if(fertility>0 && this.t>this.next){const horta=pick(this.people),path=this.hortaPaths[horta.path];this.marks.push({x:horta.x,y:pathY(path,horta.x)});this.next=this.t+30/fertility;this.cue(1700,{cooldown:4});}
      if(this.marks.length>45)this.marks.shift();for(const egg of this.marks)this.group(g,1660,0,egg.x,egg.y);
    }
    ionOrbit(real,imaginary,limit) {
      // IONSTORM.AD, NE segment 3:106a–13ea. Signed Q16 arithmetic,
      // truncated before each multiply, z starts at c (not zero).
      const points=[];let x=real|0,y=imaginary|0;
      for(let i=0;i<limit;i++) {
        const sx=x>>4,sy=y>>4,xx=Math.imul(sx,sx)>>8,yy=Math.imul(sy,sy)>>8;
        if(xx+yy>=4*65536)break;
        const xy=Math.imul(sx,sy)>>8;
        x=(xx-yy+real)|0;y=(2*xy+imaginary)|0;points.push(x,y);
      }
      return points;
    }
    ionPalette(style) {
      const hsv=(h,s,v)=>{
        const c=v*s,a=((h%1+1)%1)*6,x=c*(1-Math.abs(a%2-1));
        const rgb=a<1?[c,x,0]:a<2?[x,c,0]:a<3?[0,c,x]:a<4?[0,x,c]:a<5?[x,0,c]:[c,0,x];
        return rgb.map(value=>Math.round((value+v-c)*255));
      };
      // The original builds five interpolated colour anchors (3:1a86–1ebe).
      // Its Q16 HSV curves are approximated here; orbit arithmetic is ported.
      const anchors=Array.from({length:6},()=>{
        let h=Math.random(),s=1,v=1;
        if(style==='Fluorescence')s=rand(.3,1);
        if(style==='Laser'){h*=.5;v=Math.random()<.25?rand(.07,.25):1;}
        if(style==='Radiation'){h=.5+h*.5;v=Math.random()<.25?rand(.07,.25):1;}
        return style==='Random'?[rand(0,255),rand(0,255),rand(0,255)]:hsv(h,s,v);
      });
      const system=this.data.palettes['1']||[];
      return Array.from({length:235},(_,i)=>{
        if(i===0)return [0,0,0];
        if(style==='System Colors' && system.length)return system[i%system.length];
        const p=(i-1)/234*5,j=Math.min(4,Math.floor(p)),f=p-j;
        return anchors[j].map((value,k)=>Math.round(value*(1-f)+anchors[j+1][k]*f));
      });
    }
    ion_storm(g,dt) {
      const W=Math.ceil(this.w),H=Math.ceil(this.h),zoom=this.flag('big-dots')?2:1;
      const trail=this.setting('trail-length','1000 Lt-Yr'),key=[W,H,zoom,trail].join(':');
      let state=this.ionState;
      if(!state || state.key!==key || state.layer!==this.layer) {
        const raw={'1 Lt-Yr':12,'10 Lt-Yr':38,'100 Lt-Yr':63,'1000 Lt-Yr':85,Infinite:100}[trail]??85;
        // Original point FIFO: round(exp((6 + 7*slider/100)*ln(2))).
        const capacity=Math.round(2**(6+7*(raw===100?0:raw)/100));
        const layer=this.layer.getContext('2d');
        this.ionState=state={key,layer:this.layer,image:layer.createImageData(W,H),indices:new Uint16Array(W*H),
          fifo:new Int32Array(capacity).fill(-1),cursor:0,erase:raw!==100,
          row:0,column:0,direction:1,vertical:Math.random()<.5,budget:0,colour:1,colourDirection:1};
        for(let i=3;i<state.image.data.length;i+=4)state.image.data[i]=255;
      }
      const paletteKey=this.setting('colors','Hologram')+':'+(this.colourOffset||0);
      if(state.paletteKey!==paletteKey) {
        state.palette=this.ionPalette(this.setting('colors','Hologram'));state.paletteKey=paletteKey;
        for(let i=0;i<state.indices.length;i++){
          const colour=state.palette[state.indices[i]],at=i*4;
          state.image.data[at]=colour[0];state.image.data[at+1]=colour[1];state.image.data[at+2]=colour[2];
        }
      }
      const speeds={Impulse:1/16,'Warp 1':1/8,'Warp 2':1/4,'Warp 4':1/2,'Warp 8':1,'Li2 Melts':2};
      const colourStep=speeds[this.setting('color-speed','Warp 8')]??1;
      const left=Math.trunc((-.25-W/H/zoom)*65536),top=Math.trunc(65536/zoom);
      const delta=Math.trunc(2*65536/((H+1)*zoom)),projection=(H+1)*zoom/2;
      const pixel=(index,colour)=>{
        if(index<0 || index>=W*H)return;
        state.indices[index]=colour;const rgb=state.palette[colour],at=index*4;
        state.image.data[at]=rgb[0];state.image.data[at+1]=rgb[1];state.image.data[at+2]=rgb[2];
      };
      // The original scans four c values per frame, across a random row/column,
      // reversing direction according to its parity (3:192e/19da). Use 30 fps
      // pacing so playback speed does not depend on a modern monitor's refresh.
      state.budget+=Math.min(dt,.25)*120;
      while(state.budget>=1) {
        state.budget--;
        const extent=state.vertical?H:W;
        if(state.column<=0 || state.column>=extent) {
          state.row=Math.floor(rand(0,state.vertical?W:H));
          state.direction=state.row%2?-1:1;state.column=state.direction<0?extent:0;
        }
        state.column+=state.direction;
        const px=state.vertical?state.row:state.column,py=state.vertical?state.column:state.row;
        const cx=(left+px*delta)|0,cy=(top-py*delta)|0;
        const limit=6+(Math.abs(py-Math.floor(H/2))>>1),points=this.ionOrbit(cx,cy,limit);
        for(let i=0;i<points.length;i+=2) {
          const x=Math.round((points[i]-left)/65536*projection),y=Math.round((top-points[i+1])/65536*projection);
          const previous=state.fifo[state.cursor];
          if(state.erase && previous>=0)pixel(previous,0);
          const index=x>=0 && x<W && y>=0 && y<H?y*W+x:-1;
          if(index>=0)pixel(index,Math.floor(state.colour));
          state.fifo[state.cursor]=index;state.cursor=(state.cursor+1)%state.fifo.length;
        }
        state.colour+=state.colourDirection*colourStep;
        if(state.colour>234){state.colour=234;state.colourDirection=-1;}
        if(state.colour<1){state.colour=1;state.colourDirection=1;}
      }
      this.layer.getContext('2d').putImageData(state.image,0,0);g.drawImage(this.layer,0,0);
    }
    space(g,dt) {
      if(this.stateTime>this.duration('redraw-every',600)){this.people=[];this.lastSpaceSky=null;this.stateTime=0;}
      const nebulas=clamp(Number(this.setting('nebulae','3'))||0,0,10),key=[this.w,this.h,nebulas].join(':');
      if(this.lastSpaceSky?.key!==key){
        this.lastSpaceSky={key,stars:Array.from({length:540},()=>{const brightness=Math.random();return {x:rand(0,this.w),y:rand(0,this.h),id:brightness<.025?43:brightness<.07?40:brightness<.18?41:brightness<.35?44:pick([42,45])};}),
          nebulae:Array.from({length:nebulas},()=>({x:rand(0,this.w),y:rand(0,this.h),colour:pick([[115,12,59],[20,33,122],[76,19,113]])}))};
        const canvas=document.createElement('canvas');canvas.width=Math.ceil(this.w);canvas.height=Math.ceil(this.h);
        const sky=canvas.getContext('2d');sky.imageSmoothingEnabled=false;sky.fillStyle='#000';sky.fillRect(0,0,this.w,this.h);
        // Assemble and colour the greyscale nebula fragments once. This is a
        // stationary background; rebuilding its filters per frame is costly.
        for(const nebula of this.lastSpaceSky.nebulae){
          for(const [id,x,y] of [[50,0,0],[51,68,0],[52,140,0],[54,0,68],[55,68,68],[57,0,94],[59,68,118]]){
            const sprite=this.lastSpaceCloud(id,nebula.colour);
            sky.drawImage(sprite,nebula.x+x-70-sprite.width/2,nebula.y+y-65-sprite.height/2);
          }
        }
        for(const star of this.lastSpaceSky.stars)this.draw(sky,star.id,star.x,star.y);
        this.lastSpaceSky.canvas=canvas;
      }
      g.drawImage(this.lastSpaceSky.canvas,0,0);
      const count=clamp(Number(this.setting('ships','3'))||0,0,10);
      while(this.people.length<count){const direction=Math.random()<.5?-1:1;this.people.push({x:rand(-100,this.w+100),y:rand(35,this.h-35),vx:direction*rand(15,40),vy:rand(-4,4),id:pick([2000,2005,2010,2015,2405,3000,3001,3002,3003,3004,3005,3006,3007,3008]),flip:direction<0});}
      for(const ship of this.people.slice(0,count)){
        ship.x+=ship.vx*dt;ship.y+=ship.vy*dt;
        if(ship.x>this.w+250 || ship.x< -250){ship.x=ship.vx>0?-240:this.w+240;ship.y=rand(35,this.h-35);}
        if(ship.y< -120)ship.y=this.h+100;if(ship.y>this.h+120)ship.y=-100;
        // The coloured cube rotates through its three original views.
        const id=ship.id===3008?3008+Math.floor(this.t*3)%3:ship.id;
        this.draw(g,id,ship.x,ship.y,{flip:ship.flip});
      }
    }
    lastSpaceCloud(id,colour) {
      const key='cloud:'+id+':'+colour.join(',');
      if(!this.tints[key]){
        const image=this.images[String(id)],canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;
        const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);const pixels=ctx.getImageData(0,0,canvas.width,canvas.height);
        for(let i=0;i<pixels.data.length;i+=4){const light=Math.max(pixels.data[i],pixels.data[i+1],pixels.data[i+2])/255,px=(i/4)%canvas.width,py=Math.floor(i/4/canvas.width),fade=Math.min(8,canvas.width/4,canvas.height/4),edge=clamp(Math.min(px,py,canvas.width-1-px,canvas.height-1-py)/fade,0,1);pixels.data[i]=colour[0];pixels.data[i+1]=colour[1];pixels.data[i+2]=colour[2];pixels.data[i+3]*=light*edge;}
        ctx.putImageData(pixels,0,0);this.tints[key]=canvas;
      }
      return this.tints[key];
    }
    final_frontier(g,dt) {
      this.starfield(g);const cycle=this.stateTime%270;
      // The original is a slow, straight Enterprise flypast. Its title drifts
      // along the bottom; it does not contain actor credits or an invented sun.
      if(cycle>=16 && cycle<70){const p=(cycle-16)/54;this.draw(g,1810,-130+p*(this.w+260),this.h*.59,{scale:1});}
      else if(cycle>=145 && cycle<210){const p=(cycle-145)/65;this.draw(g,1810,this.w+130-p*(this.w+260),this.h*.64,{flip:true});}
      if(this.flag('show-title',true) && cycle>=75 && cycle<135){const p=(cycle-75)/60;this.draw(g,1880,this.w*(.65-.35*p),this.h-75,{scale:1});}
      if(cycle>=210){
        const crescent=cycle>=255,phase=crescent?'crescent':'partial',local=cycle-(crescent?255:210);
        if(this.firstFrontierState?.layer!==this.layer || this.firstFrontierState.phase!==phase){
          this.firstFrontierState={layer:this.layer,phase,angle:Math.floor(rand(0,360)),x:crescent?rand(0,Math.max(1,this.w-256)):rand(0,Math.max(1,(this.w-128)/2))};
        }
        const state=this.firstFrontierState;
        // FRONTIER 11:088b and 5:06ee gate SpinGlobe only. Both setup routines
        // draw their planet even when control 1 (Spin Planets) is off.
        if(this.flag('spin-planets'))state.angle=(state.angle+dt*20*(crescent?-1:1)+360)%360;
        const id=crescent?2011:2010,angle=Math.floor(state.angle),key=id+':'+angle;
        if(state.key!==key){state.key=key;state.canvas=this.firstFrontierGlobe(id,angle,crescent);}
        const y=crescent?200:this.h-50;
        if(state.canvas)g.drawImage(state.canvas,state.x,y);
        // Original partial-globe mode uses a side view; the crescent mode uses
        // the front view. Their relative positions follow the original setup.
        if(crescent)this.draw(g,1803,state.x+176,y+22,{scale:1});
        else this.draw(g,1810,-242+local*20,y-42,{scale:1});
      } else this.firstFrontierState=null;
      if(this.t>this.next){this.cue(1005);this.next=this.t+270;}
    }
    firstFrontierGlobe(id,angle,crescent) {
      const image=this.images[String(id)];if(!image)return null;
      this.firstFrontierTextures ||= {};
      if(!this.firstFrontierTextures[id]){
        const canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;
        const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);this.firstFrontierTextures[id]=ctx.getImageData(0,0,image.width,image.height);
      }
      const source=this.firstFrontierTextures[id],canvas=document.createElement('canvas');
      canvas.width=256;canvas.height=crescent?256:50;
      const ctx=canvas.getContext('2d'),pixels=ctx.createImageData(canvas.width,canvas.height);
      // Sizes and source frames come from FRONTIER 6:1149, 11:00c6 and the
      // crescent setup. This analytic projection approximates the original
      // CIRC lookup tables; retain the original texture's colors/shading.
      for(let y=0;y<canvas.height;y++)for(let x=0;x<256;x++){
        const nx=(x-127.5)/128,ny=(y-127.5)/128,r=nx*nx+ny*ny;if(r>=1)continue;
        const z=Math.sqrt(1-r),to=(y*256+x)*4;pixels.data[to+3]=255;
        if(crescent && -.8*nx-.6*z<=0)continue;
        const longitude=Math.atan2(nx,z)/(Math.PI*2)+.5+angle/360;
        const tx=((Math.floor(longitude*source.width)%source.width)+source.width)%source.width;
        const ty=crescent?clamp(Math.floor((Math.asin(ny)/Math.PI+.5)*source.height),0,source.height-1):Math.min(y,source.height-1);
        const from=(ty*source.width+tx)*4;
        pixels.data[to]=source.data[from];pixels.data[to+1]=source.data[from+1];pixels.data[to+2]=source.data[from+2];pixels.data[to+3]=255;
      }
      ctx.putImageData(pixels,0,0);return canvas;
    }
    spock(g,dt) {
      const cycle=this.stateTime%170,feet=this.h*.853;
      let x=this.w*.272,pose='standing',walk=0,flip=false,lyre=false;
      // Separate encounters and walking match the recording. Resource 3215 is
      // a bending pose, not the idle standing sprite.
      if(cycle<24){
        if(cycle>=4 && cycle<7)this.draw(g,3301,x+(7-cycle)*55,feet-25-(7-cycle)*30);
        lyre=cycle>=7 && cycle<19;
        if(cycle>=19 && cycle<22)this.draw(g,3301,x+(cycle-19)*75,feet-35+(cycle-19)*15);
      } else if(cycle<36){x=this.w*.272-(cycle-24)*45;pose='walking';walk=cycle*8;flip=true;}
      else if(cycle<70){
        const phase=cycle-36;x=Math.min(this.w*.34,-40+phase*42);pose=phase<7?'walking':'scanning';walk=cycle*8;
        const hx=Math.max(x+5,this.w+70-phase*24);this.draw(g,1640+Math.floor(this.t*5)%3,hx,feet+12,{scale:1.8});
        if(phase>20)pose='mindmeld';
      } else if(cycle<100){
        x=this.w*.34;this.draw(g,3310,Math.max(x+125,this.w+50-(cycle-70)*30),feet-45);pose=cycle>76?'scanning':'standing';
      } else if(cycle<120){x=this.w*.65;this.draw(g,3302,x-55,feet-30);pose=cycle>105?'scanning':'standing';}
      else if(cycle<150){
        x=this.w*.72;pose='phaser';const shot=Math.floor((cycle-120)/6);
        if(this.lastSpockShot!==shot){this.lastSpockShot=shot;this.marks.push({x:rand(this.w*.1,this.w*.5),y:rand(this.h*.25,this.h*.7),rx:rand(40,70),ry:rand(55,90),colour:pick(['#292820','#30201b','#310d23','#15182d']),seed:rand(0,20)});if(this.marks.length>24)this.marks.shift();}
      } else {x=this.w*.72+(cycle-150)*40;pose='walking';walk=cycle*8;}
      for(const mark of this.marks){
        g.fillStyle=mark.colour;g.beginPath();
        for(let i=0;i<32;i++){const angle=i*Math.PI/16,r=1+.045*Math.sin(i*2.7+mark.seed),px=mark.x+Math.cos(angle)*mark.rx*r,py=mark.y+Math.sin(angle)*mark.ry*r;if(i)g.lineTo(px,py);else g.moveTo(px,py);}
        g.closePath();g.fill();
      }
      const alpha=cycle<3?clamp((cycle-.5)/2.5,0,1):1;
      this.lastSpockFigure(g,x,feet,{pose,walk,flip,lyre,alpha});
      if(cycle<3){g.fillStyle='#000';for(let i=0;i<180;i++){const px=x-25+((i*37)%51),py=feet-120+((i*59)%121);if((i+this.frame)%10>alpha*10)g.fillRect(px,py,2,2);}}
      if(pose==='phaser' && (cycle-120)%6<.18 && this.marks.length){const target=this.marks.at(-1);g.strokeStyle='#efb3b5';g.lineWidth=1;g.beginPath();g.moveTo(x-31,feet-80);g.lineTo(target.x,target.y);g.stroke();}
      if(this.flag('sound',true) && this.t>this.next){this.cue(1500+this.soundIndex++%9);this.next=this.t+28;}
    }
    lastSpockFigure(g,x,feet,{pose='standing',walk=0,flip=false,lyre=false,alpha=1}={}) {
      g.save();g.translate(x,feet);if(flip)g.scale(-1,1);
      const paint=(id,px,py)=>this.draw(g,id,px,py,{alpha});
      if(pose==='mindmeld'){paint(3218,5,-47);paint(3203,1,-83);}
      else {
        const walking=pose==='walking',shirt=walking?3222:3220;
        paint(walking?3270+Math.floor(walk)%9:3280,0,-29);
        paint(shirt,walking?-2:0,-75);paint(walking?3201:lyre?3203:3200,walking?0:1,lyre?-100:-102.5);
        if(lyre){paint(3301,-3,-78);paint(3262,-20,-88);paint(3255,0,-78);}
        else if(pose==='scanning'){paint(3251,20,-77);paint(3300,31,-82);paint(3247,-12,-67);}
        else if(pose==='phaser'){paint(3252,-26,-83);paint(3234,-39,-82);paint(3248,12,-67);}
        else if(walking){paint(3249,-12,-67);paint(3250,12,-67);}
        else {paint(3247,-12,-67);paint(3248,12,-67);}
      }
      g.restore();
    }
    tholian_web(g,dt) {
      if(this.flag('clear-screen-first',true)){
        g.fillStyle='#000';g.fillRect(0,0,this.w,this.h);
        for(const star of this.stars){if(star.size>1.4)this.draw(g,4000,star.x*this.w,star.y*this.h);else{g.fillStyle='#aaa';g.fillRect(star.x*this.w,star.y*this.h,1,1);}}
      }
      const speed={Slow:35,Medium:65,Fast:110}[this.setting('ship-speed','Medium')]||65,time=this.stateTime;
      const passDuration=(this.w+100)/speed,rows=Math.ceil(this.h/30),departureDuration=this.w/2/speed,firstDuration=departureDuration+Math.ceil(rows/2)*passDuration;
      this.draw(g,1811,this.w*(.4+.04*Math.sin(time*.023)),this.h*(.23+.17*Math.sin(time*.017)));
      const line=(x1,y1,x2,y2)=>{g.beginPath();g.moveTo(x1,y1);g.lineTo(x2,y2);g.stroke();};
      g.strokeStyle='#d88b8c';g.lineWidth=1;const ships=[];
      if(time<4){const p=clamp(time/3,0,1);this.draw(g,2405,this.w*(.33+.17*p),this.h*.5,{flip:true});this.draw(g,2405,this.w*(.67-.17*p),this.h*.5);return;}
      const age=time-4;
      if(age<departureDuration){
        const distance=age*speed,cx=this.w/2,cy=this.h*.5;line(cx-distance,cy,cx+distance,cy);
        this.draw(g,2405,cx-distance,cy);this.draw(g,2405,cx+distance,cy,{flip:true});return;
      }
      line(0,this.h*.5,this.w,this.h*.5);
      const weaveAge=age-departureDuration,completed=Math.floor(Math.min(weaveAge,firstDuration-departureDuration)/passDuration);
      // Parallel threads span the screen first; later passes build diagonals.
      // The original takes minutes to form the dense web, not a 50-second loop.
      for(let pass=0;pass<=completed && pass<Math.ceil(rows/2);pass++){
        const p=clamp((weaveAge-pass*passDuration)/passDuration,0,1);
        for(let side=0;side<2;side++){const yy=this.h*.5+(side?-1:1)*(pass+1)*30,from=side?this.w:0,to=from+(side?-1:1)*this.w*p;if(yy<0 || yy>this.h)continue;line(from,yy,to,yy);if(p<1)ships.push({x:to,y:yy,angle:0,flip:!side});}
      }
      if(age>firstDuration){
        const diagonalAge=age-firstDuration,completed=Math.floor(diagonalAge/passDuration);
        for(let pass=0;pass<=completed;pass++){
          const p=clamp((diagonalAge-pass*passDuration)/passDuration,0,1),slope=pass%2?-.8:.8,start=((Math.floor(pass/2)*30)%Math.max(30,this.h+this.w*.8))-this.w*.4;
          for(let side=0;side<2;side++){const from=side?this.w:0,to=from+(side?-1:1)*this.w*p,y1=start+slope*from+side*30,y2=start+slope*to+side*30;line(from,y1,to,y2);if(p<1)ships.push({x:to,y:y2,angle:Math.atan(slope),flip:!side});}
        }
      }
      for(const ship of ships)this.draw(g,2405,ship.x,ship.y,{angle:ship.angle,flip:ship.flip});
      if(time>570)this.stateTime=0;
    }
    communications(g,dt) {
      const presets=this.data.strings['1701']||['Out to lunch.'];const selected=this.setting('message','Random');
      if(this.stateTime>30){this.stateTime=0;this.index++;}
      const labels=['Out to Lunch','Gone...','Neutral Zone','Nomad','Spock','Herbert!','Destruct','Lower Shields'];
      const index=selected==='Random'?this.index%presets.length:Math.max(0,labels.indexOf(selected));
      const message=selected==='Custom'?this.setting('custom-message','Live long and prosper.'):presets[index%presets.length];
      const style=this.setting('style','Random'),effective=style==='Random'?['Subspace 24','Beam 24','Hortavetica 22','Zap Klingon 30'][this.index%4]:style;
      const horta=effective.startsWith('Horta'),beam=effective.startsWith('Beam'),zap=effective.startsWith('Zap');
      const font=zap?103:horta?104:/10/.test(effective)?100:102;
      const x=this.w*(.12+(this.index%3)*.06),y=this.h*(.29+(this.index%2)*.12),width=this.w-x-35;
      const show=message.slice(0,Math.floor(this.stateTime*(horta?5:beam?35:11)));
      // Subspace transmissions have a Starfleet masthead and a small official
      // footer. Beam and Horta messages are independent effects on black.
      if(!horta && !beam){
        this.draw(g,2605,72,45);
        this.bitmapText(g,this.index%2?'URGENT':'CODE: RED',this.w*.49,111,this.w*.49,102,'#ac103a');
        this.bitmapText(g,'OFFICIAL STARFLEET COMMUNIQUE',this.w*.29,this.h-29,this.w*.7,100,'#999999');
      }
      this.bitmapText(g,show,x,y,width,font,horta?'#b9bab2':beam?'#bdb5bc':'#eea151');
      const cursor=this.firstCommsCursor(show,x,y,width,font);
      if(horta){
        this.draw(g,1640+Math.floor(this.t*7)%3,cursor.x+12,cursor.y+20);
        this.draw(g,1615+Math.floor(this.t*7)%4,Math.min(this.w-15,cursor.x+62),cursor.y+16);
      } else if(!beam && show.length<message.length){g.fillStyle='#bcbaba';g.fillRect(cursor.x,cursor.y,13,this.data.fonts?.[String(font)]?.height||24);}
      if(beam && this.stateTime<3){g.fillStyle='#bbb6c9';for(let i=0;i<60;i++)g.fillRect(x+rand(0,width),y+rand(0,60),1,rand(1,10));}
      if(this.t>this.next){this.cue(1700);this.next=this.t+30;}
    }
    firstCommsCursor(text,x,y,width,id) {
      const font=this.data.fonts?.[String(id)],image=font&&this.images[font.bitmap];
      if(!image)return {x,y};let px=x,py=y;
      for(const char of String(text)){const i=char.charCodeAt(0)-font.first,off=font.offsets[i],w=off===undefined?font.space:(font.offsets[i+1]??image.width)-off;
        if(char==='\n' || px+w>x+width){px=x;py+=image.height+7;if(char==='\n')continue;}px+=w;}
      return {x:px,y:py};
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
        if(py+image.height>this.h)break;
        if(offset!==undefined)g.drawImage(this.tints[key],offset,0,w,image.height,px,py,w,image.height);
        px+=w;
      }
    }
    final_exam(g,dt) {
      if(!this.q)return;
      this.questionTime+=dt;const limit=Number.parseFloat(this.setting('timer','20 Seconds'))||20;
      if(this.outcome){this.resultTime+=dt;if(this.resultTime>3)this.resetQuestion();}
      else if(this.questionTime>=limit){
        this.outcome=this.interactive?'TIME UP':this.flag('show-answer',true)?'ANSWER':'';
        this.resultTime=0;
        if(!this.interactive && !this.outcome)this.resetQuestion();
      }
      const textOnly=this.flag('text-only');
      // Console coordinates follow the 640x360 reference. Scale its layout,
      // fonts and circular lamps together; a 480-high design clips the question
      // or squashes the original glyphs and controls on wide displays.
      g.save();g.scale(this.w/640,this.h/360);
      if(!textOnly){
        g.fillStyle='#817a73';g.fillRect(8,0,624,360);g.fillStyle='#373330';g.fillRect(22,0,596,343);
        g.fillStyle='#605a54';g.beginPath();g.roundRect(37,-11,566,339,25);g.fill();
        g.fillStyle='#504a45';g.beginPath();g.roundRect(47,-15,546,329,18);g.fill();
        g.fillStyle='#20778c';g.beginPath();g.roundRect(149,8,342,296,17);g.fill();
        g.fillStyle='#90a2a2';g.beginPath();g.roundRect(153,11,334,290,14);g.fill();
        g.fillStyle='#000';g.beginPath();g.roundRect(156,13,328,286,12);g.fill();
        this.firstConsoleLamp(g,94,45,35,'#26241f');
        ['#9f1436','#aa5420','#067c60','#001755'].forEach((c,i)=>this.firstConsoleLamp(g,94,116+i*46.5,19,c));
        g.fillStyle='#383530';g.beginPath();g.roundRect(513,14,61,287,23);g.fill();
        for(let row=0;row<10;row++)for(let col=0;col<2;col++)this.firstConsoleLamp(g,532+col*24,39+row*26.25,8,['#cc315d','#183978','#1e8871','#177267','#d37c26'][(row*2+col)%5]);
      }
      const tx=textOnly?45:184,ty=textOnly?41:29,tw=textOnly?550:282,size=textOnly?17:14;
      this.firstTechnicalWrap(g,this.q[0],tx,ty,tw,size,4,'#c5d4d4');
      for(let i=0;i<this.answers.length;i++){
        const correct=this.answers[i]===this.q[1],reveal=this.outcome && this.flag('show-answer',true);
        this.firstTechnicalWrap(g,(i+1)+'. '+this.answers[i],tx,(textOnly?120:109)+i*(textOnly?43.5:46.5),tw,size,3,reveal&&correct?'#7fe488':this.answer===i?'#ff8a76':'#c5d4d4');
      }
      const hint=this.interactive?'1–4: answer · Score '+this.score:window.AfterDarkInteraction?.available===false?'Review mode':'Press '+(window.AfterDarkInteraction?.keyName||'NumLock')+' to take the exam';
      this.technicalText(g,this.outcome||hint,320,textOnly?323:285,textOnly?12:8,'#c89b6a','center');
      g.restore();
    }
    firstConsoleLamp(g,x,y,r,colour) {
      for(const [scale,c] of [[1.18,'#716a61'],[1.07,'#252321'],[.97,'#92877a'],[.87,colour]]){g.fillStyle=c;g.beginPath();g.arc(x,y,r*scale,0,Math.PI*2);g.fill();}
      g.fillStyle='#b4ada2';g.fillRect(x-r*.45,y-r*.55,Math.max(2,r*.3),Math.max(1,r*.1));
    }
    firstTechnicalWrap(g,text,x,y,width,size,maxLines,colour) {
      let line='',row=0;
      for(const word of String(text).split(/\s+/)){const candidate=line+(line?' ':'')+word;
        if(line && this.technicalMeasure(candidate,size,true)>width){this.technicalText(g,line,x,y+row*size*1.2,size,colour,'left',true);line=word;if(++row>=maxLines)return;}
        else line=candidate;
      }
      if(row<maxLines)this.technicalText(g,line,x,y+row*size*1.2,size,colour,'left',true);
    }
    ship_panels(g,dt) {
      const names=['Chronometer','Coolant Temp.','Eng. Panel','Food Disp.','Intercom','M-5 Computer','Shuttle Panel',"Spock's Screen"];
      if(this.stateTime>this.duration('redraw-every',15)){this.stateTime=0;this.index++;this.cue(1100+this.index%11);}
      const choice=this.setting('display','Random'),index=choice==='Random'?this.index%8:Math.max(0,names.indexOf(choice));
      // These are independent, modestly sized physical instruments moving to a
      // new screen position at each redraw, with black space surrounding them.
      // PANELS 10:0c4d..0eed passes these literal dimensions to placement.
      const widths=[470,300,470,485,350,490,300,455],heights=[180,300,310,200,260,185,300,290];
      const designW=[460,290,450,480,345,460,420,450],designH=[180,380,290,215,315,220,350,360];
      const W=designW[index],H=designH[index],seed=this.index+1;
      const x=(this.w-widths[index])*(.12+((seed*37)%79)/100),y=(this.h-heights[index])*(.1+((seed*53)%83)/100);
      g.save();g.translate(x,y);g.scale(widths[index]/W,heights[index]/H);
      const rect=(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(x,y,w,h);};
      const label=(text,x,y,size=12,c='#e7ae55',align='left')=>this.technicalText(g,text,x,y,size,c,align);
      const frame=(x,y,w,h)=>{rect(x,y,w,h,'#9d9690');rect(x+3,y+3,w-6,h-6,'#45413e');rect(x+7,y+7,w-14,h-14,'#716a62');rect(x+10,y+10,w-20,h-20,'#2b2927');};
      if(index===0){
        rect(0,0,W,H,'#514b48');
        for(const [bx,bw,title] of [[52,162,'HRS   MIN'],[295,112,'SEC']]){label(title,bx+5,29,21,'#529995');rect(bx,69,bw,44,'#568da9');g.strokeStyle='#91b4c0';g.strokeRect(bx+5,74,bw-10,34);rect(bx+32,83,bw-62,16,'#9d9270');}
        const now=new Date(),hh=String(now.getHours()).padStart(2,'0'),mm=String(now.getMinutes()).padStart(2,'0'),ss=String(now.getSeconds()).padStart(2,'0');
        label(hh+':'+mm,90,84,14,'#171b19');label(ss,337,84,14,'#171b19');
        this.firstConsoleLamp(g,139,34,9,'#a21c39');this.firstConsoleLamp(g,324,34,9,'#a21c39');
        for(let i=0;i<9;i++)this.firstConsoleLamp(g,15+i*52,i%2?163:146,3,'#55504a');
      } else if(index===1){
        frame(0,0,W,H);label('COOLANT TEMP',W/2,26,15,'#e7b55e','center');label('PRIMARY MANIFOLDS',W/2,45,13,'#e7b55e','center');
        for(let row=0;row<4;row++){
          const yy=99+row*55+(row>1?12:0);label(row<2?'LEFT':'RIGHT',28,yy-20,12);
          rect(27,yy,235,20,'#c4c0b4');rect(27,yy,80+Math.sin(this.t*.12+row)*25,20,'#cd7731');
          for(let tick=0;tick<=10;tick++){rect(27+tick*23,yy,1,20,'#3a3934');label(String(tick),24+tick*23,yy+23,7);}
          if(row===1)label('NORMAL',W/2,yy+43,12,'#d6d4c7','center');
        }
        ['#dca52e','#8a1735','#4f091e','#6b8207'].forEach((c,i)=>rect(28+i*61,H-46,45,19,c));
      } else if(index===4){
        rect(0,0,W,H,'#96382d');rect(61,0,103,102,'#a55927');rect(164,0,17,102,'#824922');
        this.firstConsoleLamp(g,262,46,20,'#ae6032');this.firstConsoleLamp(g,263,197,9,'#36443f');
        rect(26,136,180,150,'#5c5344');rect(35,145,112,119,'#343430');
        for(let i=0;i<28;i++)rect(39+i*4,153,1,101,'#a8a299');for(let j=0;j<10;j++)rect(39,154+j*10,108,2,'#716f64');
        g.fillStyle='#d5bc7e';g.beginPath();g.ellipse(178,211,9,24,0,0,Math.PI*2);g.fill();
      } else if(index===3){
        rect(0,0,W,H,'#8d8581');rect(9,9,W-18,130,'#605b57');
        for(let i=0;i<3;i++){rect(37+i*143,36,117,91,'#aa9370');if(Math.floor(this.t/5)%3===i){rect(37+i*143,36,117,91,'#b66b39');this.draw(g,3601,94+i*143,87,{scale:.65});}rect(48+i*143,143,94,3,'#5a5550');}
        rect(264,146,24,23,'#af1740');
      } else if(index===7){
        rect(0,0,W,H,'#514a46');frame(18,14,282,H-27);
        const cx=159,cy=H/2,r=123;
        g.fillStyle='#000';g.beginPath();g.arc(cx,cy,r,0,Math.PI*2);g.fill();
        g.save();g.beginPath();g.arc(cx,cy,r,0,Math.PI*2);g.clip();g.strokeStyle='#bdbdb7';g.lineWidth=1;
        for(let i=0;i<100;i++){const a=i*Math.PI*2/100;g.beginPath();g.moveTo(cx+Math.cos(a)*r,cy+Math.sin(a)*r);for(let j=1;j<=25;j++){const rr=r*(1-j/25),aa=a+j*.1+this.t*.15;g.lineTo(cx+Math.cos(aa)*rr,cy+Math.sin(aa)*rr);}g.stroke();}g.restore();
        for(let row=0;row<9;row++)for(let col=0;col<2;col++)rect(328+col*44,34+row*20,37,10,row<3?'#a21432':row<6?'#c99226':'#808d08');
      } else if(index===5){
        rect(125,25,270,180,'#8f8580');frame(137,31,245,135);rect(156,48,206,102,'#000');
        for(let i=0;i<25;i++){const xx=163+(i*31)%184,yy=54+(i*17)%83;rect(xx,yy,i%3?22:2,i%3?2:15,['#b16425','#a22b2a','#688119'][i%3]);}
        rect(91,61,56,112,'#938d83');
        // PANELS 13:2024 loads original image 3600/frame0 for this display.
        g.save();g.beginPath();g.arc(76,112,56,0,Math.PI*2);g.clip();this.draw(g,3600,76,112,{scale:1});g.restore();
        rect(390,22,64,188,'#a8a09a');rect(390,22,64,73,'#b8b0aa');rect(412,159,12,26,'#6a635b');
      } else {
        // Copper circuit panel: the original has illuminated traces, not rows
        // of arbitrary binary text or generic analog dials.
        frame(0,0,W,H);rect(14,14,W-28,H-28,'#a46b55');g.strokeStyle='#c49a75';g.lineWidth=1;
        for(let i=0;i<18;i++){const yy=25+i*(H-50)/18;g.beginPath();g.moveTo(25,yy);g.lineTo(W*.25,yy);g.lineTo(W*.35,yy+15);g.lineTo(W-29,yy+15);g.stroke();}
        for(let row=0;row<5;row++)for(let col=0;col<12;col++)rect(110+col*17,90+row*24,4,3,Math.sin(this.t+row+col)>0?'#c5a33d':'#75594c');
      }
      g.restore();
    }
    panel(g,label,x,y,w,h) {
      g.fillStyle='#173047';g.fillRect(x,y,w,h);g.fillStyle='#d79555';g.fillRect(x,y,w,25);g.fillStyle='#050b11';g.fillRect(x+10,y+35,w-20,h-45);
      this.text(g,label.toUpperCase(),x+13,y+5,15,'#080c13');
    }
    sickbay(g,dt) {
      // Six calibrated vertical scales are the original biofunction monitor.
      // Its coloured zones, legends and lamps are recovered artwork, not ECGs.
      const scale=this.h*.61/234,cy=this.h*.645;
      const positions=[.13,.26,.38,.64,.76,.87],labels=[1009,1003,1002,1001,1000,1018];
      for(let i=0;i<6;i++){
        const x=this.w*positions[i];this.draw(g,1011+i,x,cy,{scale});
        this.draw(g,labels[i],x,this.h*.965,{scale});
        const marker=cy+Math.sin(this.t*(.55+i*.08)+i*1.4)*this.h*.085;
        this.draw(g,1005,x+28*scale,marker,{scale});
      }
      const cx=this.w*.525;
      this.draw(g,Math.sin(this.t*1.4)>0?1007:1006,cx,this.h*.36,{scale});
      this.draw(g,1008,cx,this.h*.44,{scale});
      this.draw(g,Math.sin(this.t*5.8)>0?1007:1006,cx,this.h*.57,{scale});
      this.draw(g,1017,cx,this.h*.64,{scale});
      this.draw(g,1004,cx,this.h*.77,{scale});this.draw(g,1019,cx,this.h*.91,{scale});
      if(this.flag('diagnostic-text',true)){
        const cases=Object.values(this.data.diagnosticCases||{});
        if(cases.length){
          const first=Math.max(0,cases.findIndex(item=>/Elasian/i.test(item.name))),period=30;
          const item=cases[(first+Math.floor(this.stateTime/period))%cases.length],phase=this.stateTime%period;
          const rows=[['DIAGNOSIS:',item.name],['SYMPTOMS:',item.symptoms],['CURE:',item.treatment],['NOTE:',item.notes]].filter(([,value])=>value);
          let chars=Math.floor(phase*36),y=this.h*.025;
          for(const [label,value] of rows){
            const content=String(value),shown=content.slice(0,Math.max(0,chars));
            if(chars>=0)this.technicalText(g,label,this.w*.12,y,11,'#bf996a');
            const height=this.lastTechnicalWrap(g,shown,this.w*.275,y,this.w*.62,11,'#bf996a',content);
            y+=height+4;chars-=content.length+label.length;
          }
        }
      }
      if(this.flag('mccoy-s-quotes',true) && this.t>this.speech){this.cue(1201+this.soundIndex++%6);this.speech=this.t+rand(12,24);}
    }
    scottys_files(g,dt) {
      const pages=this.lastScottyPages(),order=[0,1,2,3,4,5,12,7,8,6,9,10,11,13],period=5+this.duration('pause',15);
      if(this.stateTime>period){this.stateTime=0;this.index++;}
      const page=pages[order[this.index%order.length]],sx=this.w/640,sy=this.h/480,scale=Math.min(sx,this.h/360);
      const x=value=>value*sx,y=value=>value*sy;
      const title=page.title.slice(0,Math.floor(this.stateTime*30));
      const headings=[[187,35],[31,4],[104,4],[111,4],[75,4],[44,4],[58,4],[212,23],[75,4],[210,36],[120,5],[116,3],[104,4],[104,5]],heading=headings[order[this.index%order.length]],hx=x(heading[0]*640/636),hy=y(heading[1]*480/360);
      this.technicalText(g,title,hx,hy,22,'#eac06b','left',true);
      if(page.subtitle && this.stateTime>.5)this.technicalText(g,page.subtitle,hx,hy+22,10,'#c0a66f');
      const reveal=clamp((this.stateTime-.5)/2,0,1);
      g.save();g.beginPath();g.rect(0,y(86),this.w,(this.h-y(86))*reveal);g.clip();
      for(const [id,px,py,multiplier=1] of page.parts)this.draw(g,id,x(px),y(py),{scale:scale*multiplier,tint:'#ffffff'});
      if(page.phaser)this.lastScottyPhaser(g,x,y,scale);
      g.restore();
      if(this.stateTime<1)return;
      const strings=this.data.strings['128']||[];
      for(const [label,px,py,tx,ty] of page.labels||[]){
        if(this.stateTime<1.5)break;
        const text=typeof label==='number'?strings[label]:label;
        this.technicalText(g,text||'',x(px),y(py),8,'#8f2546');
        if(tx!==undefined){g.strokeStyle='#74213a';g.lineWidth=.6;g.beginPath();g.moveTo(x(px+Math.min(90,(text||'').length*3)),y(py+6));g.lineTo(x(tx),y(ty));g.stroke();}
      }
      for(const [start,end,px,py,width=230] of page.paragraphs||[]){
        const text=strings.slice(start,end).join('\n'),shown=text.slice(0,Math.floor(Math.max(0,this.stateTime-2)*65));
        this.lastTechnicalWrap(g,shown,x(px),y(py),x(width),8,'#8f2546',text);
      }
    }
    lastScottyPages() {
      // Views within a resource group are not all animation frames. In
      // particular the three bridge sections and the scanner's dial/front
      // elevation must not be superimposed into one unintelligible diagram.
      return this.lastScottyPageDefs ||= [
        {title:'MAIN BRIDGE',subtitle:'CROSS SECTION-LOOKING TO PORT',parts:[[2933,323.02,325.33,0.97],[2934,322.52,326.67,0.97],[2935,272.7,343.33,0.97]],labels:[['DOME TRANSPARENT TO ALL FORMS OF\nELECTROMAGNETIC RADIATION',80,185,235,267],['COMMAND INTELLIGENCE PRM.\nVISUAL DISPLAY',390,185,421,291],['TURBO ELEV.',80,236,134,307],['DECK1:',80,309,144,336],['PHYSICS\nLAB AREA',80,421,160,371],['T/E SHAFT',164,421,178,345],['TURBO\nELEVATOR',215,421,223,338],['DECK\nSTRUCTURE',285,421,307,352],['COMMAND\nMODULE',354,421,359,350],['GANGWAY',414,421,420,367],['HIGH ENERGY\nLAB AREA',475,421,499,366]]},
        {title:'CONSTITUTION CLASS STARSHIP',parts:[[2800,172.58,178.0,0.97],[2801,172.58,178.0,0.97],[2802,173.58,178.0,0.97],[2810,222.89,431.33,0.97],[2811,222.89,432.67,0.97],[2812,222.89,431.33,0.97],[2820,497.11,424.0,0.97],[2821,497.11,424.0,0.97],[2822,497.11,424.0,0.97]],paragraphs:[[2,19,375,107,245]],labels:[['PHASER BANK P/S',93,90,116,155],['IMPULSE POWER',180,109,224,163],['SPACE/WARP\nPROPULSION\n2 UNITS',267,183,274,145],['PRIMARY HULL',160,284,174,241],['BRIDGE',80,364,118,386],['SENSOR ARRAY T/B',55,451,117,419],['SHUTTLECRAFT\nHANGAR',265,433,258,424],['PHOTON TORPEDOES P/S',484,339,502,370],['PHASER P/S',514,452,536,407]]},
        {title:'SCIENCES TRICORDER',parts:[[2900,290.31,314.0,0.97],[2901,291.82,317.33,0.97],[2902,290.31,228.67,0.97]],labels:[['DISC SELECTOR',142,133,283,204],['MATCHED COMPARISON\nLIGHT (BLUE)',266,115,350,211],['VIDEO DISPLAY',115,160,276,238],['SENSOR ARRAY',363,164,367,211],['SUB-NORMAL LIGHT (AMBER)',414,183,365,231],['DANGER/ALARM LIGHT (RED)',414,207,364,247],['RECORD/PLAY W/VOL. & LIGHT',414,234,367,262],['FRAME MEMBER',104,265,250,278],['REMOVABLE PLAY/\nRECORD DISCS (8)',104,311,275,322],['COMPRESSION PLATE',104,362,288,348],['DISC HOLDER FRAME',104,398,291,369],['SPEAKER/MIC.',413,362,335,350],['FACEPLATE',413,392,337,387],['THIS SECTION TO BE OPENED\nONLY BY CLASS A SPECIALIST',404,445,379,417]]},
        {title:'KLINGON BATTLE CRUISER',parts:[[2940,297.86,188.0,0.97],[2941,298.36,152.0,0.97],[2942,298.36,178.67,0.97],[2943,309.43,394.67,0.97],[2944,308.43,413.33,0.97],[2945,312.45,397.33,0.97]],labels:[['UPPER BRIDGE',196,113,280,164],['LOWER BRIDGE',386,113,355,181],['SHLD GENERATOR',102,163,248,185],['PHOTON TORPEDO TUBE',420,151,328,193],['HEAT TRANSFER VENT',425,199,405,198],['FWD VIEW',288,245],['INTERCOOLER\nSYSTEM',155,302,250,371],['IMPULSE\nENGINE',282,297,313,364],['MAIN HULL',427,369,407,394],['AFT VIEW',288,446]]},
        {title:'EAR RECEIVER',subtitle:'FOR NON-PUBLIC RECEPTION',titleX:65,parts:[[2830,266.16,380.0,0.97],[2831,266.16,381.33,0.97],[2840,493.58,380.0,0.97],[2841,492.58,380.0,0.97],[2850,92.08,405.33,0.97]],paragraphs:[[35,47,65,114,245],[47,54,390,114,225]],labels:[['HEAD',91,288,109,332],['LOBE',148,339,126,360],['EARPIECE',139,382,125,389],['RETENTION\nPLATE',327,251,323,289],['ANTENNA\nGRID',360,431,321,418],['EARPHONE HOUSING',463,252,507,283],['EARPIECE',441,296,505,299],['RECEIVER\nHOUSING',543,371,511,391]]},
        {title:'MEDICAL SCANNER',subtitle:'STARFLEET COLLEGE OF MEDICINE STANDARD',titleX:45,parts:[[2888,513.71,326.0,0.97],[2889,514.21,323.33,0.97],[2890,504.15,378.0,0.97],[2891,322.52,387.33,0.97],[2892,322.01,386.67,0.97],[2893,322.01,397.33,0.97]],paragraphs:[[92,101,45,132,245],[164,173,45,322,235]],labels:[['A',430,237,463,241],['B',418,317,463,327],['C',579,320,547,318],['D',591,447,522,406],['E',256,280,285,341],['F',396,342,361,381]]},
        {title:'VULCAN LYRETTE',parts:[[2875,441.26,292.67,0.97],[2876,440.75,293.33,0.97],[2877,441.26,342.67,0.97]],paragraphs:[[75,90,45,124,260]],labels:[['FRET BAR',520,135,454,193],['NECK',530,181,445,221],['STRINGS',526,230,431,285],['BRIDGE',526,330,447,333],['VOICE BOX',526,382,437,365],['FOOT',511,450,439,438]]},
        {title:'MAIN BRIDGE',subtitle:'DECK 1 PLAN PRIMARY HULL',parts:[[2936,311.95,290.67,0.97],[2937,311.45,308.67,0.97],[2938,311.45,298.0,0.97]],labels:[['COMMAND INTELLIGENCE\nPRIMARY VISUAL DISPLAY',68,165,275,223],['OUTER SHELL\nSTRUCTURE',67,228,215,267],['ENVIRONMENTAL\nSTATION',67,286,218,303],['BRIDGE\nSTATIONS',67,348,226,351],['ENGINEERING\nSTATION',68,405,248,380],['TOILET',392,130,355,205],['DEFENSE SUB-SYSTEMS\nMONITOR',449,177,383,241],['NAVIGATION STATION',446,292,374,310],['CHAIR',447,328,327,313],['COMMAND MODULE',450,361,331,330],['COMMUNICATIONS STATION',442,442,357,385]]},
        {title:'UNIVERSAL TRANSLATOR',subtitle:'CROSS SECTIONS - U.F.P. STANDARD',titleX:65,parts:[[2963,269.69,345.33,0.97],[2964,383.4,346.0,0.97],[2965,409.56,346.67,0.97],[2966,339.62,338.67,0.97],[2967,327.55,328.67,0.97],[2968,449.31,332.67,0.97],[2969,268.68,145.33,0.97],[2970,384.4,147.33,0.97],[2971,410.06,144.67,0.97]],paragraphs:[[410,419,45,451,270]],labels:[['A',587,105,560,177],['B',443,116,427,182],['C',237,117,230,181],['D',137,117,129,180]]},
        {title:'MAIN BRIDGE',subtitle:'CROSS SECTION LOOKING FWD',parts:[[2930,324.03,337.33,0.97],[2931,324.03,337.33,0.97],[2932,306.92,357.33,0.97]],labels:[['DECK 0: UPPER SPACE\nSENSOR PLATFORM',78,181,227,270],['LIGHTING DOME',252,183,299,250],['BRIDGE DOME',353,183,342,264],['OUTER HULL\nSTRUCTURE',456,182,473,299],['ISOLATION DOOR',72,251,153,309],['SERVICE\nCORRIDOR',522,238,510,324],['BIOLOGY\nLAB AREA',72,416,146,365],['SHIP',229,416,242,360],['GANGWAY\nTO BRIDGE',282,416,281,354],['BRIDGE\nSTATIONS',354,417,355,353],['GEOLOGY\nLAB AREA',441,417,457,365]]},
        {title:'KLINGON BATTLE CRUISER',parts:[[2946,373.84,304.67,0.97],[2947,340.63,306.0,0.97],[2948,340.63,304.67,0.97]],labels:[['WARP DRIVE ENGINE',101,130,197,189],['FLUX CAP',378,143,369,177],['RADIATION SHIELD',430,163,412,221],['UPPER FORE\nDECK',473,211,416,276],['MAIN HULL',430,268,375,308],['BOOM',494,307,436,314],['SHLD GENERATOR',495,391,452,333],['IMPULSE ENGINE',90,292,244,299],['HEAT EXCHANGER',92,235,219,273],['INTERCOOLER\nSYSTEM',92,352,229,334],['ACCESS COVER',92,410,216,382],['SENSOR ANTENNAE',398,441,377,399]]},
        {title:'TRANSPORTER',subtitle:'STANDARD 6 PERSON - PRIMARY HULL',parts:[[2955,313.96,281.33,0.97],[2956,321.51,292.67,0.97],[2957,312.96,282.67,0.97]],labels:[['MEDICAL SECTION',75,119,230,224],['LOBBY',80,205,227,285],['MAIN CORRIDOR',445,119,414,225],['TRANSPORTER NO. 1',451,240,416,275],['CONTROLS CONSOLE',445,351,382,346],['TRANSPORT MACHINERY ROOM',72,437,235,388]]},
        {title:'COMMUNICATOR',subtitle:'STANDARD FIELD EQUIPMENT ITEM',parts:[[2860,290.82,416.0,0.97],[2861,306.42,378.67,0.97],[2862,290.82,396.0,0.97],[2869,436.73,162.67,0.97],[2870,435.22,132.67,0.97],[2871,436.73,140.67,0.97]],paragraphs:[[68,74,60,369,270]],labels:[['ANTENNA OPEN',70,163,222,223],['SPEAKER/MICROPHONE',416,159,402,235],['REMOVABLE BOTTOM',403,337,410,296]]},
        {title:'HAND PHASER-TYPE 1',phaser:true,parts:[],paragraphs:[[103,109,105,95,190]],labels:[['FACE PLATE',374,95,443,150],['FRONT',444,239],['DEFLECTOR SHLD',126,321,223,391],['TRIGGER',320,321,341,357],['BODY SHELL',110,382,195,393],['ACCESS PLATE',149,468,259,439],['1.02 MEV PHOTON\nEMITTER',431,468,457,409],['SIDE',305,468]]}
      ];
    }
    lastScottyPhaser(g,x,y,scale) {
      // Group 2910 has no bitmap payload in the original disks. These two
      // outlines trace the visible front/side diagrams in the original
      // recording at 280s (Padawanmage71, pyul9mBysFY), not unrelated sprites.
      const path=(points,close=false)=>{g.beginPath();points.forEach(([px,py],i)=>i?g.lineTo(px,py):g.moveTo(px,py));if(close)g.closePath();g.stroke();};
      g.save();g.translate(x(468),y(179));g.scale(scale,scale);g.strokeStyle='#dddddd';g.fillStyle='#777777';g.lineWidth=.8;
      g.beginPath();g.moveTo(-61,-28);g.quadraticCurveTo(-65,-20,-65,-12);g.lineTo(-65,23);g.quadraticCurveTo(-63,35,-49,35);g.lineTo(49,35);g.quadraticCurveTo(65,33,65,22);g.lineTo(65,-12);g.quadraticCurveTo(64,-29,52,-33);g.lineTo(-49,-33);g.closePath();g.stroke();
      path([[-35,-35],[35,-35],[35,-24],[-35,-24]],true);g.fillRect(-33,-33,66,7);g.strokeRect(21,-43,16,5);
      path([[-65,-12],[-30,-8],[-30,18],[-59,31]]);path([[65,-12],[30,-8],[30,18],[59,31]]);path([[-65,-6],[-28,-6]]);path([[65,-6],[28,-6]]);
      g.strokeRect(-27,-17,54,38);g.strokeRect(-24,-14,48,32);
      for(const radius of [14,11,8]){g.beginPath();g.arc(0,3,radius,0,Math.PI*2);g.stroke();}
      g.restore();
      g.save();g.translate(x(326),y(406));g.scale(scale,scale);g.strokeStyle='#dddddd';g.lineWidth=.8;
      path([[-134,-24],[-120,-27],[-80,-28],[-73,-30],[-35,-33],[50,-32],[95,-26],[117,-18],[130,-6],[130,21],[112,31],[65,37],[-25,38],[-85,32],[-135,22],[-135,-12]],true);
      g.fillStyle='#777777';g.beginPath();g.ellipse(-52,-31,24,11,0,Math.PI,Math.PI*2);g.fill();g.stroke();g.fillRect(-120,-8,247,8);g.strokeRect(-120,-8,247,8);
      path([[-133,17],[45,17],[49,22],[49,37]]);g.strokeRect(130,-7,5,25);g.strokeRect(135,-16,4,12);path([[-5,-33],[5,-35],[22,-35]]);
      g.restore();
    }
    planetary_atlas(g,dt) {
      if(this.flag('stars',true))this.starfield(g);
      const planets=this.data.planets;if(!planets.length)return;
      const period=5+this.duration('pause',30);if(this.stateTime>period){this.stateTime=0;this.index++;}
      const planet=planets[this.index%planets.length],only=this.flag('planet-only'),right=this.index%2===0;
      const radius=Math.min((planet.renderSize||144)/2,this.h*.3,this.w*.22),cx=only?this.w/2:this.w*(right?.75:.25),cy=this.h*.56;
      if(this.frame%3===0 || !this.planetImage || this.planetID!==planet.id){this.planetID=planet.id;this.planetImage=this.makePlanet(planet);}
      // At the start the sphere is swept in over a latitude/longitude grid.
      if(this.stateTime<2){
        g.fillStyle='#455f5b';g.beginPath();g.arc(cx,cy,radius,0,Math.PI*2);g.fill();
        g.save();g.beginPath();g.arc(cx,cy,radius,0,Math.PI*2);g.clip();g.strokeStyle='#819a8e';g.lineWidth=1;
        for(let i=-2;i<=2;i++){g.beginPath();g.ellipse(cx,cy,radius*Math.cos(i*Math.PI/7),Math.max(1,radius*Math.abs(i)/3),0,0,Math.PI*2);g.stroke();g.beginPath();g.ellipse(cx,cy,Math.max(1,radius*Math.abs(i)/3),radius,0,0,Math.PI*2);g.stroke();}
        g.restore();
      }
      g.save();g.beginPath();g.rect(cx-radius,cy-radius,radius*2,radius*2*clamp(this.stateTime/2,0,1));g.clip();g.drawImage(this.planetImage,cx-radius,cy-radius,radius*2,radius*2);g.restore();
      if(!only){
        const colours=['#dc6543','#0b989b','#8e6cbb','#70a539'],colour=colours[this.index%colours.length],titleX=this.w*(right?.105:.895),align=right?'left':'right';
        g.fillStyle=colour;g.fillRect(7,this.h*.015,this.w-14,this.h*.095);
        this.technicalText(g,planet.name||'PLANETARY ATLAS',titleX,this.h*.035,25,'#000000',align,true);
        const attributes=planet.attributes||[];
        const text=['Class '+(attributes[1]||'?'),'Star: '+(attributes[2]||'?'),'Species: '+(attributes[3]||'?'),'UFP Status: '+(attributes[4]||'?'),'',''+(planet.description||'')].join('\n');
        const shown=text.slice(0,Math.max(0,Math.floor((this.stateTime-1)*75)));
        this.lastTechnicalWrap(g,shown,titleX,this.h*.225,this.w*.30,11,['#ca8f6b','#8aa6a7','#ac9db7','#afb15c'][this.index%4],text,align);
      }
    }
    lastTechnicalWrap(g,text,x,y,width,size,colour,fullText=text,align='left') {
      // Wrap the complete paragraph before revealing it so typing never moves
      // words that have already appeared. Use the recovered technical fonts.
      const lines=[];
      for(const paragraph of String(fullText).split('\n')){
        let line='';for(const word of paragraph.split(/\s+/)){const next=line+(line?' ':'')+word;if(line && this.technicalMeasure(next,size)>width){lines.push(line);line=word;}else line=next;}lines.push(line);
      }
      let remaining=String(text).length;
      lines.forEach((line,row)=>{const shown=line.slice(0,Math.max(0,remaining));if(shown)this.technicalText(g,shown,x,y+row*(size+2),size,colour,align);remaining-=line.length+1;});
      return lines.length*(size+2);
    }
    makePlanet(planet) {
      const size=clamp(planet.renderSize||144,64,256),half=size/2;
      const c=document.createElement('canvas');c.width=c.height=size;const g=c.getContext('2d'),pixels=g.createImageData(size,size);
      const tex=planet.texture||[],map=planet.textureMap,combined=map?.combined;
      const projection=this.data.projectionTables?.[String(size)],mapWidth=projection?.mapWidth||size*2;
      const spin=Math.floor((.5+this.t*.035/(Math.PI*2))*mapWidth)%mapWidth;
      const colours=this.data.palettes[String(tex[6])]||[[120,120,120]];
      let staticImage;
      if(planet.staticBitmap && this.images[planet.staticBitmap]) {
        this.planetSourceImages ||= {};
        if(!this.planetSourceImages[planet.staticBitmap]) {
          const original=this.images[planet.staticBitmap],source=document.createElement('canvas');
          source.width=original.width;source.height=original.height;
          const ctx=source.getContext('2d');ctx.drawImage(original,0,0);
          this.planetSourceImages[planet.staticBitmap]=ctx.getImageData(0,0,source.width,source.height);
        }
        staticImage=this.planetSourceImages[planet.staticBitmap];
      }
      const sample=(field,width,height,column,row)=>{
        // Keep native integer coordinates intact: floor(row/height*height)
        // can round down a whole pixel for sizes such as 108, 168 and 180.
        const x=width===mapWidth?column:Math.floor(column*width/mapWidth);
        const y=height===size?row:Math.floor(row*height/size);
        return field[y*width+x];
      };
      for(let y=0;y<size;y++){
        const row=Math.min(y,size-1-y);
        const width=projection?.rowHalfWidths[row]??Math.floor(Math.sqrt(Math.max(0,half*half-(half-y)**2)));
        for(let dx=0;dx<width;dx++)for(let side=-1;side<=1;side+=2) {
        // XGlobe::BuildRowTable/BuildEquTable provide the original discrete
        // quarter-circle lookup. ProjectMap8 duplicates the center pixel and
        // advances source rows linearly; applying asin to V changes the art.
        const lookup=Math.min(255,Math.floor((dx*256+width/2)/width));
        const offset=projection?projection.equatorOffsets[lookup]:Math.round(Math.asin(dx/width)*mapWidth/(Math.PI*2));
        const x=side===1?half+dx:half-dx-1;
        const column=(spin+side*offset+mapWidth)%mapWidth;
        // Fully composed palette indices come from the original integer FFT,
        // perturbations, downsampling and two-stage scanline colour combiner.
        // Its end slots duplicate the first and last of fourteen colours.
        const value=combined?sample(combined.indices,combined.w,combined.h,column,y):map?sample(map.surface,map.w,map.h,column,y):0;
        const index=clamp(value,1,colours.length)-1;
        let colour=colours[index];
        if(staticImage) {
          const tx=staticImage.width===mapWidth?column:Math.floor(column*staticImage.width/mapWidth);
          const ty=staticImage.height===size?y:Math.floor(y*staticImage.height/size),at=(ty*staticImage.width+tx)*4;
          colour=staticImage.data.subarray(at,at+3);
        }
        // Original XGlobe::ProjectMap8 copies palette indices without a
        // Lambert-lighting pass. The second field is colour, not bump normals.
        const i=(y*size+x)*4;
        pixels.data[i]=colour[0];pixels.data[i+1]=colour[1];pixels.data[i+2]=colour[2];pixels.data[i+3]=255;
        }
      }
      g.putImageData(pixels,0,0);return c;
    }
    mission(g,dt) {
      const W=this.w,H=this.h,cycle=this.stateTime%180;
      const camera=cycle<28 || cycle>=40&&cycle<58 || cycle>=98&&cycle<112 || cycle>=150?'kirk':cycle>=112&&cycle<130?'tube':'viewscreen';
      const rect=(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(x,y,w,h);};
      // The original cuts between three cameras. Kirk, Scotty, and the main
      // viewscreen never occupy a fabricated composite bridge simultaneously.
      if(camera==='kirk'){
        rect(0,0,W*.82,39,'#514a44');rect(0,H*.23,W*.82,56,'#514a44');rect(0,H*.44,W*.82,8,'#001458');rect(0,H*.81,W,39,'#2d2926');
        for(let i=0;i<2;i++){rect(W*(.22+i*.27),0,88,25,'#030303');rect(W*(.22+i*.27),24,88,3,'#00144f');}
        for(let i=0;i<4;i++){const x=W*(.28+i*.13);rect(x,H*.25,42,37,'#0b0a08');for(let r=0;r<4;r++)for(let c=0;c<5;c++)rect(x+4+c*7,H*.26+r*6,3,2,(r+c+i+Math.floor(this.t))%7?'#5a4b34':'#a24f2d');}
        this.draw(g,3490,W*.92,18,{scale:.6});
        const cx=W*.52,cy=H*.59;
        rect(cx-112,cy-4,43,71,'#57504c');rect(cx+71,cy-4,43,71,'#57504c');
        this.group(g,3430,Math.floor(this.t/8)%2,cx,cy,{scale:1.4});
        this.group(g,3450,Math.floor(this.t/4)%9,cx-24,cy-111,{scale:1.4});
        this.group(g,3400,cycle<8?Math.floor(this.t*2)%4:4,cx-69,cy-17,{scale:1.4});
      } else if(camera==='tube'){
        g.fillStyle='#2c2927';g.beginPath();g.moveTo(W*.42,H*.52);g.lineTo(W*.29,H*.88);g.lineTo(W*.69,H*.88);g.lineTo(W*.57,H*.52);g.fill();
        rect(W*.37,H*.17,W*.24,40,'#514b46');for(let i=0;i<5;i++)rect(W*.39+i*27,H*.19,12,7,'#8a8173');
        g.strokeStyle='#45413c';g.lineWidth=3;for(let i=0;i<6;i++){const a=i*Math.PI/3;g.beginPath();g.moveTo(W*.5+Math.cos(a)*50,H*.49+Math.sin(a)*50);g.lineTo(W*.5+Math.cos(a)*180,H*.49+Math.sin(a)*180);g.stroke();}
        this.group(g,3330,0,W*.5,H*.49,{scale:1.2});this.group(g,3360,Math.floor(this.t*2)%5,W*.5+43,H*.49+28,{scale:1.2});this.group(g,3350,Math.floor(this.t*3)%2,W*.5-49,H*.49-7,{scale:1.2});
      } else {
        this.starfield(g);
        const left=W*.16,top=H*.05,right=W*.84,bottom=H*.79;
        // Beveled gray frame, blue inner edge and the two red console rails.
        rect(0,0,left-31,H,'#302c28');rect(right+31,0,W-right,H,'#302c28');rect(0,0,W,top,'#302c28');
        rect(left-30,top,28,bottom-top+28,'#514a44');rect(right+3,top,28,bottom-top+28,'#514a44');
        rect(0,bottom+30,W,H-bottom-30,'#413b36');rect(left-30,bottom,W*.68+60,30,'#514a44');
        g.strokeStyle='#001577';g.lineWidth=2;g.strokeRect(left,top,right-left,bottom-top);
        rect(0,H-40,W*.3,17,'#891c3b');rect(W*.7,H-40,W*.3,17,'#891c3b');rect(0,H-40,W*.3,4,'#b0334d');rect(W*.7,H-40,W*.3,4,'#b0334d');
        const episode=Math.floor(this.t/180)%8;
        if(cycle<40)this.draw(g,3006,W*.42,H*.72,{scale:.8});
        else if(cycle<98)this.draw(g,1810,left+((cycle-58)/40)*(right-left),H*.61,{flip:true,scale:.75});
        else this.draw(g,[4232,4230,4239,4243,4249,3002,3004,3000][episode],W*.5,H*.47,{scale:1.1});
      }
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
