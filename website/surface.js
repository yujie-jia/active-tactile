// An illustrative sheet of dots. Only the replay section displays measurements.
(() => {
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const surfaces=[...document.querySelectorAll('canvas.surface')];
  for (const canvas of surfaces) {
    const ctx=canvas.getContext('2d');
    const hero=canvas.parentElement.id==='home';
    const pointer={x:0,y:0,depth:0,goal:0};
    let frame=0, visible=false, elapsed=0, prev=0;

    function draw(){
      const w=canvas.clientWidth, h=canvas.clientHeight;
      if(!w||!h) return;
      const ratio=Math.min(devicePixelRatio,2);
      if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)){
        canvas.width=Math.round(w*ratio); canvas.height=Math.round(h*ratio);
      }
      ctx.setTransform(ratio,0,0,ratio,0,0);
      ctx.clearRect(0,0,w,h);
      const phase=reduced.matches ? 0 : 1.9*(1-Math.min(1,elapsed/4400))**3;
      const cols=Math.min(132,Math.ceil(w/7.8)), rows=31;
      const r=Math.min(1.65,Math.max(.97,w/725));
      for(let j=0;j<rows;j++){
        const z=j/(rows-1);
        const size=r*(.54+.66*z);
        for(let i=-25;i<cols+5;i++){
          const u=i/cols;
          const x=u*(1+z*.37)-z*.05;
          if(x<-.01||x>1.01) continue;
          const a=Math.sin(x*8.8+z*3.3+.43+phase);
          const b=Math.cos(x*14.8-4.1*z+phase*.45);
          const ridge=Math.exp(-((x-.35+.18*z)**2)*24);
          let y=.435+.53*z-.12*a+.049*b-.24*ridge*(1-z);
          const distance=(x-pointer.x)**2+((y-pointer.y)*h/w)**2;
          y+=pointer.depth*.22*Math.exp(-distance*130);
          const alpha=(.44+.52*z+.14*a)*Math.pow(1-z,.35);
          ctx.fillStyle=z<.45?'#91cbfe':'#65b9ff';
          ctx.globalAlpha=alpha;
          ctx.beginPath();ctx.arc(x*w,y*h,size,0,Math.PI*2);ctx.fill();
        }
      }
    }
    function animate(now){
      frame=0;
      if(!visible||document.hidden) return;
      if(now-prev<32){schedule();return}
      elapsed+=Math.min(70,now-prev);prev=now;
      pointer.depth+=(pointer.goal-pointer.depth)*.16;
      draw();
      if(!reduced.matches && (elapsed<4400 || Math.abs(pointer.depth-pointer.goal)>.005))schedule();
    }
    function schedule(){
      if(!frame && visible && !document.hidden) frame=requestAnimationFrame(animate);
    }
    if(hero){
      canvas.parentElement.addEventListener('pointermove',e=>{
        if(reduced.matches||e.pointerType!=='mouse')return;
        const rect=canvas.getBoundingClientRect();
        pointer.x=(e.clientX-rect.left)/rect.width;
        pointer.y=(e.clientY-rect.top)/rect.height;
        pointer.goal=pointer.y>=0 && pointer.x<=1?1:0;
        schedule();
      });
      canvas.parentElement.addEventListener('pointerleave',()=>{pointer.goal=0;schedule()});
    }
    new ResizeObserver(schedule).observe(canvas);
    new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;schedule()}).observe(canvas);
    document.addEventListener('visibilitychange',schedule);
    reduced.addEventListener('change',()=>{pointer.depth=pointer.goal=0;schedule()});
  }
})();
