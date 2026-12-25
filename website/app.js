'use strict';
const $ = selector => document.querySelector(selector);
const $$ = selector => Array.from(document.querySelectorAll(selector));
const header = $('.bar'), menu = $('#menu');
const links = $$('#nav a');
const sections = links.map(link => $(link.hash));

function showNav(open) {
  header.classList.toggle('open',open);
  menu.setAttribute('aria-expanded',open);
  menu.setAttribute('aria-label',open?'Close navigation':'Open navigation');
  if(open) $('#nav a').focus({preventScroll:true});
}
menu.onclick = () => showNav(!header.classList.contains('open'));
document.addEventListener('click',e=>{
  if (!menu.contains(e.target)) showNav(false);
});
document.addEventListener('keydown',e=>{
  if (e.key==='Escape' && header.classList.contains('open')) {
    showNav(false);
    menu.focus();
  }
});
function scrollSpy(){
  const length=document.documentElement.scrollHeight-innerHeight;
  header.classList.toggle('opaque', $('#home').getBoundingClientRect().bottom < 64);
  $('#progress').style.transform='scaleX('+Math.max(0,Math.min(1,scrollY/length))+')';
  let active=sections.findLastIndex(section=>section.getBoundingClientRect().top<innerHeight*.34);
  if (length-scrollY<4) active=sections.length-1;
  links.forEach((link,i)=>{
    if (i===active) link.setAttribute('aria-current','location');
    else link.removeAttribute('aria-current');
  });
}
addEventListener('scroll',scrollSpy,{passive:true});
addEventListener('resize',scrollSpy);
scrollSpy();

// All positions refer to the uncropped laboratory photograph.
const objects = [
  ['Building blocks',36,23,'Can the marker grid resolve individual studs? Compare the pattern near the studs with the straight edge of a block.'],
  ['Gel pen',29,31.8,'A cylindrical barrel makes a narrow contact patch. Compare marker shifts along the barrel with shifts across it.'],
  ['Replica cake',48,37.5,'Watch how deformation spreads from the center of the curved surface. How quickly do the markers recover after release?'],
  ['Wrapped food',50.4,54.8,'A fold in the wrapper can produce a local peak. Look for narrow creases alongside the broader outline of the food.'],
  ['Snack pouch',64.2,70.3,'Does the peak move between cycles? Air and loose pieces inside the pouch can redistribute as the bag changes shape.']
];
let selection=-1;
const items=objects.map(([name,x,y,note],i)=>{
  const pin=document.createElement('button');
  pin.className='pin';
  pin.setAttribute('aria-label',name);
  pin.style.left=x+'%'; pin.style.top=y+'%';
  pin.append(document.createElement('span'));
  $('.sheet').append(pin);
  const label=document.createElement('button'), desc=document.createElement('span');
  desc.textContent=note;
  label.append(name,desc);
  $('.list').append(label);
  pin.onclick=()=>{select(i);label.scrollIntoView({block:"nearest"});};
  label.onclick=()=>{select(i===selection?-1:i);label.scrollIntoView({block:"nearest"});};
  return {pin,label};
});
function select(index){
  selection=index;
  const sheet=$('.sheet');
  sheet.classList.toggle('selected',index>=0);
  if(index>=0) {
    sheet.style.setProperty('--spot-x',objects[index][1]+'%');
    sheet.style.setProperty('--spot-y',objects[index][2]+'%');
  }
  items.forEach(({pin,label},i)=>{
    pin.setAttribute('aria-pressed',i===index);
    label.setAttribute('aria-expanded',i===index);
  });
}
select(2);

// One clock, with the closest available sample from each stream.
const slider=$('#time'), toggle=$('#toggle');
const duration=Number(slider.max);
const cycles=$$('.cycles button');
const holds=SIM.events.filter(event=>event[2]==='Hold');
const stages={Start:'Ready',Descent:'Descending',Hold:'Hold',Release:'Releasing',Return:'Returning',Reset:'Reset',End:'Complete'};
let playing=false, time=Number(slider.value), request, lastTime;
function closest(stream,t){
  let lo=0,hi=stream.length-1;
  while (lo<hi){
    const n=Math.floor((lo+hi)/2);
    if(stream[n][0]<t) lo=n+1;
    else hi=n;
  }
  return lo && t-stream[lo-1][0]<stream[lo][0]-t ? stream[lo-1]:stream[lo];
}
function context(canvas){
  const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(devicePixelRatio||1,3);
  if (canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
    canvas.width=Math.round(w*dpr); canvas.height=Math.round(h*dpr);
  }
  const c=canvas.getContext('2d');
  c.setTransform(dpr,0,0,dpr,0,0); c.clearRect(0,0,w,h);
  return {c,w,h};
}
function circle(c,x,y,r,color){
  c.fillStyle=color; c.beginPath(); c.arc(x,y,r,0,Math.PI*2); c.fill();
}
// Bilinear interpolation between the 4 x 6 measured points. Edges are clamped.
const atlas=document.createElement('canvas');
atlas.width=144; atlas.height=216;
const ac=atlas.getContext('2d'), pixels=ac.createImageData(atlas.width,atlas.height);
const palette=[[17,35,60],[32,83,143],[25,146,193],[66,213,204],[153,232,194],[234,236,153],[255,192,107],[255,139,77],[252,98,78]];
let lastFrame, view='heat';
const clamp=(v,max)=>Math.max(0,Math.min(max,v));
function drawMap(frame){
  if(lastFrame===frame) return;
  lastFrame=frame;
  for(let y=0;y<atlas.height;y++){
    const v=clamp((y+.5)/36-.5,5), j=Math.min(4,Math.floor(v)), dy=v-j;
    for(let x=0;x<atlas.width;x++){
      const u=clamp((x+.5)/36-.5,3), i=Math.min(2,Math.floor(u)), dx=u-i;
      const n=1+j*4+i;
      const top=frame[n]*(1-dx)+frame[n+1]*dx;
      const bottom=frame[n+4]*(1-dx)+frame[n+5]*dx;
      const value=clamp(top*(1-dy)+bottom*dy,8);
      const base=Math.min(7,Math.floor(value)), f=value-base;
      const k=4*(y*atlas.width+x);
      for(let c=0;c<3;c++) pixels.data[k+c]=palette[base][c]*(1-f)+palette[base+1][c]*f;
      pixels.data[k+3]=255;
    }
  }
  ac.putImageData(pixels,0,0);
}
const fieldCanvas=$('#dots'), tip=$('#point');
function geometry(w,h){
  const gap=Math.min(w/4,h/6);
  return {gap,left:(w-4*gap)/2,top:(h-6*gap)/2};
}
function markers(frame){
  const {c,w,h}=context(fieldCanvas);
  const {gap,left,top}=geometry(w,h);
  if(view==='heat'){
    drawMap(frame);
    c.save();
    c.beginPath();
    c.roundRect(left,top,4*gap,6*gap,10);
    c.clip(); c.drawImage(atlas,left,top,4*gap,6*gap); c.restore();
  }
  for(let i=0;i<24;i++){
    const x=left+(i%4+.5)*gap,y=top+(Math.floor(i/4)+.5)*gap;
    const a=frame[i+1];
    if(view==='heat'){
      circle(c,x,y,3.9,'#0816236b');
      circle(c,x,y,2.45,'#f6fbff');
    }else{
      const r=gap*(.15+.029*a);
      if(a>0)circle(c,x,y,r+4,'rgba(102,193,255,.10)');
      circle(c,x,y,r,a?'rgb('+palette[Math.round(a)].join(',')+')':'#3c516d');
    }
  }
  if(!tip.hidden)tip.textContent=frame[Number(tip.dataset.point)+1].toFixed(2)+' px';
}
$$('[data-view]').forEach(btn=>btn.onclick=()=>{
  view=btn.dataset.view;
  $$('[data-view]').forEach(b=>b.setAttribute('aria-pressed',btn===b));
  markers(closest(SIM.camera,time));
});
let tipTimeout;
function pointAt(e){
  clearTimeout(tipTimeout);
  const rect=fieldCanvas.getBoundingClientRect();
  const {gap,left,top}=geometry(rect.width,rect.height);
  const x=Math.floor((e.clientX-rect.left-left)/gap),y=Math.floor((e.clientY-rect.top-top)/gap);
  tip.hidden=x<0||y<0||x>=4||y>=6;
  if(tip.hidden)return;
  tip.dataset.point=y*4+x;
  tip.style.left=left+(x+.5)*gap+'px';
  tip.style.top=top+(y+.5)*gap+'px';
  tip.textContent=closest(SIM.camera,time)[y*4+x+1].toFixed(2)+' px';
}
fieldCanvas.onpointermove=fieldCanvas.onpointerdown=pointAt;
fieldCanvas.onpointerleave=e=>{
  if(e.pointerType==='touch')tipTimeout=setTimeout(()=>tip.hidden=true,1800);
  else tip.hidden=true;
};
fieldCanvas.onpointercancel=()=>tip.hidden=true;
fieldCanvas.onkeydown=e=>{
  const steps={ArrowLeft:-1,ArrowRight:1,ArrowUp:-4,ArrowDown:4,Home:-24,End:24};
  if(e.key==='Escape')tip.hidden=true;
  if(!Object.hasOwn(steps,e.key))return;
  e.preventDefault();
  const index=clamp(Number(tip.dataset.point||0)+steps[e.key],23);
  const rect=fieldCanvas.getBoundingClientRect();
  const g=geometry(rect.width,rect.height);
  pointAt({clientX:rect.left+g.left+(index%4+.5)*g.gap,clientY:rect.top+g.top+(Math.floor(index/4)+.5)*g.gap});
};
fieldCanvas.onblur=()=>tip.hidden=true;

const lines=[
  {el:$('#force-chart'),col:1,low:0,high:5,color:'#a5d9ff'},
  {el:$('#z-chart'),col:2,low:-3,high:0,color:'#f0b77d'}
];
function plot(line,sample){
  const {el,col,low,high,color}=line;
  const {c,w,h}=context(el);
  const x=t=>25+(w-35)*t/duration;
  const y=v=>10+(h-20)*(high-v)/(high-low);
  const stroke=(x1,y1,x2,y2,tint)=>{
    c.beginPath(); c.strokeStyle=tint;
    c.moveTo(x1,y1); c.lineTo(x2,y2); c.stroke();
  };
  c.lineWidth=1;
  c.font='13px Inter, sans-serif'; c.textBaseline='middle'; c.fillStyle='#a4b2c4';
  for (const v of [low,high]){
    c.fillText(v,0,y(v)); stroke(x(0),y(v),x(duration),y(v),'#36404e');
  }
  c.setLineDash([3,4]);
  for (const second of [0,5,10,15]) stroke(x(second),10,x(second),h-10,'#ffffff24');
  c.setLineDash([]);
  for (const [start] of holds){
    c.fillStyle='#badbff0c';
    c.fillRect(x(start),10,x(start+1)-x(start),h-20);
  }
  c.beginPath();
  SIM.robot.forEach(row=>c.lineTo(x(row[0]),y(row[col])));
  c.lineWidth=2.2; c.strokeStyle=color; c.stroke();
  c.lineTo(x(duration),y(0)); c.lineTo(x(0),y(0));
  const shade=c.createLinearGradient(0,y(col===1?high:low),0,y(0));
  shade.addColorStop(0,color+'44');shade.addColorStop(1,color+'03');
  c.fillStyle=shade; c.fill();
  c.lineWidth=1; stroke(x(time),1,x(time),h-1,'#ffffff99');
  circle(c,x(time),y(sample[col]),10,color+'2b');
  circle(c,x(time),y(sample[col]),6,'#0d141c');
  circle(c,x(time),y(sample[col]),4,color);
}
function render(t){
  time=Math.max(0,Math.min(duration,t));
  const row=closest(SIM.robot,time), frame=closest(SIM.camera,time);
  const event=SIM.events.findLast(e=>e[0]<=time);
  $('#peak').textContent=Math.max(...frame.slice(1)).toFixed(2)+' px';
  $('#force').textContent=row[1].toFixed(2)+' N';
  $('#position').textContent=row[2].toFixed(2)+' mm';
  $('#now').textContent=time.toFixed(2).padStart(5,'0');
  const cycle=event?event[1]:1;
  $('#phase').textContent='Cycle '+cycle+' · '+(event?stages[event[2]]:'At rest');
  cycles.forEach((btn,i)=>btn.setAttribute('aria-pressed',i+1===cycle));
  slider.value=time; slider.style.setProperty('--pct',time*100/duration+'%');
  slider.setAttribute('aria-valuetext',time.toFixed(2)+' seconds');
  markers(frame); lines.forEach(line=>plot(line,row));
}
function tick(now){
  if(!playing)return;
  render(time+Math.max(0,now-lastTime)/1000);
  lastTime=now;
  if(time>=duration) setPlaying(false);
  else request=requestAnimationFrame(tick);
}
function setPlaying(value){
  playing=value; cancelAnimationFrame(request);
  $('#toggle use').setAttribute('href',playing?'#pause':'#play');
  toggle.setAttribute('aria-label',playing?'Pause':time>=duration?'Replay':'Play');
  if(playing){
    embedded.pause();
    if(time>=duration) render(0);
    lastTime=performance.now(); request=requestAnimationFrame(tick);
  }
}
function seek(t){render(t);setPlaying(false)}
slider.oninput=()=>seek(slider.valueAsNumber);
toggle.onclick=()=>setPlaying(!playing);
cycles.forEach((btn,i)=>btn.onclick=()=>seek(holds[i][0]+.5));
for(const {el} of lines){
  const scrub=e=>seek((e.clientX-el.getBoundingClientRect().left-25)/(el.clientWidth-35)*duration);
  el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);scrub(e)};
  el.onpointermove=e=>{if(el.hasPointerCapture(e.pointerId))scrub(e)};
}
new ResizeObserver(()=>render(time)).observe($('.graphs'));
document.addEventListener('visibilitychange',()=>{if(document.hidden)setPlaying(false)});
render(time);

const embedded=$('#inline-demo');
embedded.addEventListener('play',()=>setPlaying(false));
new IntersectionObserver(([entry])=>{if(!entry.isIntersecting)embedded.pause()}).observe(embedded);
const box=$('dialog'),video=$('dialog video'),photo=$('dialog img');
function openMedia(isVideo){
  embedded.pause();
  setPlaying(false);
  $('#media-title').textContent=isVideo?'Three cycles · Simulation':'Experimental setup';
  video.hidden=!isVideo; $('dialog a').hidden=!isVideo; photo.hidden=isVideo;
  if(!isVideo) photo.src='assets/rig.webp';
  box.showModal();
  if(isVideo){
    video.currentTime=0;
    video.play().catch(()=>{ /* Native controls remain available. */ });
  }
}
$$('[data-video]').forEach(b=>b.onclick=()=>openMedia(true));
$('[data-rig]').onclick=()=>openMedia(false);
$('.dismiss').onclick=()=>box.close();
box.onclose=()=>video.pause();
box.onclick=e=>{
  if(e.target!==box)return;
  const rect=box.getBoundingClientRect();
  if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)box.close();
};

// Keep the native controls as a fallback, then show a clean poster before the first play.
const startFilm=$('.start-film');
embedded.controls=false;
startFilm.hidden=false;
startFilm.onclick=()=>{
  embedded.controls=true;
  startFilm.hidden=true;
  embedded.play().catch(()=>{embedded.controls=true});
  embedded.focus({preventScroll:true});
};
