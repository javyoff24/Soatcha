(()=> {
const $=id=>document.getElementById(id),canvas=$('game-clock'),ctx=canvas?.getContext('2d');
if(!canvas||!ctx)return;
const root=$('page-game'),intro=$('game-intro'),play=$('game-play'),over=$('game-over'),scoreEl=$('game-score'),livesEl=$('game-lives'),bestEl=$('game-best'),floatEl=$('game-float');
const TAU=Math.PI*2,START_SPEED=2.2,MAX_SPEED=5.4,MIN_ZONE=.3;
let running=false,angle=-Math.PI/2,target=0,zoneWidth=1.05,speed=START_SPEED,direction=1,score=0,lives=3,lastTap=0,lastFrame=0,raf=0,dpr=1,size=320,best=0;
try{best=Number(localStorage.getItem('soatcha_clock_game_best')||0)||0}catch(e){}
bestEl.textContent=best;
const norm=a=>((a%TAU)+TAU)%TAU,diff=(a,b)=>Math.atan2(Math.sin(a-b),Math.cos(a-b));
function point(cx,cy,r,a){return [cx+Math.cos(a)*r,cy+Math.sin(a)*r]}
function resize(){const rect=canvas.getBoundingClientRect();size=Math.max(220,Math.min(rect.width||320,500));dpr=Math.min(window.devicePixelRatio||1,2);canvas.width=Math.round(size*dpr);canvas.height=Math.round(size*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);draw()}
function draw(){
 const w=size,cx=w/2,cy=w/2,r=w*.405;ctx.clearRect(0,0,w,w);
 const halo=ctx.createRadialGradient(cx,cy,r*.25,cx,cy,r*1.12);halo.addColorStop(0,'rgba(142,183,216,.09)');halo.addColorStop(.7,'rgba(185,217,244,.07)');halo.addColorStop(1,'rgba(34,200,245,0)');ctx.fillStyle=halo;ctx.fillRect(0,0,w,w);
 const face=ctx.createRadialGradient(cx-r*.38,cy-r*.5,r*.05,cx,cy,r*1.08);face.addColorStop(0,'#26394b');face.addColorStop(.56,'#1a2b3d');face.addColorStop(1,'#101c2a');ctx.beginPath();ctx.arc(cx,cy,r*.91,0,TAU);ctx.fillStyle=face;ctx.fill();
 const ring=ctx.createLinearGradient(cx-r,cy-r,cx+r,cy+r);ring.addColorStop(0,'#d8eafa');ring.addColorStop(.48,'#8eb7d8');ring.addColorStop(1,'#6f9fc5');ctx.beginPath();ctx.arc(cx,cy,r,0,TAU);ctx.strokeStyle=ring;ctx.lineWidth=Math.max(4,w*.016);ctx.shadowColor='rgba(157,196,226,.25)';ctx.shadowBlur=18;ctx.stroke();ctx.shadowBlur=0;
 for(let i=0;i<60;i++){const a=-Math.PI/2+i*TAU/60,major=i%5===0,p1=point(cx,cy,r*.82,a),p2=point(cx,cy,r*(major?.91:.875),a);ctx.beginPath();ctx.moveTo(...p1);ctx.lineTo(...p2);ctx.strokeStyle=major?'rgba(245,250,255,.94)':'rgba(184,207,226,.32)';ctx.lineWidth=major?Math.max(2.2,w*.007):Math.max(1,w*.003);ctx.lineCap='round';ctx.stroke()}
 ctx.beginPath();ctx.arc(cx,cy,r*.77,target-zoneWidth/2,target+zoneWidth/2);ctx.strokeStyle='#62c99b';ctx.lineWidth=Math.max(11,w*.042);ctx.lineCap='round';ctx.shadowColor='rgba(98,201,155,.32)';ctx.shadowBlur=18;ctx.stroke();ctx.shadowBlur=0;
 ctx.beginPath();ctx.arc(cx,cy,r*.77,target-zoneWidth*.16,target+zoneWidth*.16);ctx.strokeStyle='#edf7ff';ctx.lineWidth=Math.max(4,w*.014);ctx.shadowColor='rgba(222,240,255,.5)';ctx.shadowBlur=11;ctx.stroke();ctx.shadowBlur=0;
 const tip=point(cx,cy,r*.73,angle),tail=point(cx,cy,-r*.12,angle);ctx.beginPath();ctx.moveTo(...tail);ctx.lineTo(...tip);ctx.strokeStyle='#f1a9bd';ctx.lineWidth=Math.max(4,w*.014);ctx.lineCap='round';ctx.shadowColor='rgba(241,169,189,.48)';ctx.shadowBlur=20;ctx.stroke();ctx.shadowBlur=0;
 ctx.beginPath();ctx.arc(...point(cx,cy,r*.73,angle),Math.max(3,w*.012),0,TAU);ctx.fillStyle='#fff0f5';ctx.shadowColor='rgba(241,169,189,.4)';ctx.shadowBlur=16;ctx.fill();ctx.shadowBlur=0;
 ctx.beginPath();ctx.arc(cx,cy,r*.085,0,TAU);ctx.fillStyle='#e8eaff';ctx.fill();ctx.beginPath();ctx.arc(cx,cy,r*.045,0,TAU);ctx.fillStyle='#9dbbd5';ctx.fill();
}
function updateHud(){scoreEl.textContent=score;livesEl.textContent=Array.from({length:3},(_,i)=>i<lives?'❄️':'·').join(' ');bestEl.textContent=best}
function frame(now){if(!running)return;const dt=Math.min((now-lastFrame)/1000,.04)||0;lastFrame=now;angle=norm(angle+direction*speed*dt);draw();raf=requestAnimationFrame(frame)}
function start(){cancelAnimationFrame(raf);score=0;lives=3;angle=-Math.PI/2;target=norm(angle+1.25);zoneWidth=1.05;speed=START_SPEED;direction=1;lastTap=0;running=true;updateHud();intro.classList.add('hidden');over.classList.add('hidden');play.classList.remove('hidden');lastFrame=performance.now();resize();raf=requestAnimationFrame(frame)}
function finish(){running=false;cancelAnimationFrame(raf);play.classList.add('hidden');over.classList.remove('hidden');const record=score>best;if(record){best=score;try{localStorage.setItem('soatcha_clock_game_best',String(best))}catch(e){}}$('game-final-score').textContent=score;$('game-over-title').textContent=record?'Yangi rekord! 🎉':'Vaqt tugadi';$('game-over-subtitle').textContent=record?'Ajoyib natija! Rekordingiz yangilandi.':'Yana bir bor urinib ko‘ring!';$('game-over-icon').textContent=record?'🏆':'⌛';bestEl.textContent=best}
function floatScore(text,perfect){floatEl.textContent=text;floatEl.classList.remove('show');void floatEl.offsetWidth;floatEl.classList.add('show');floatEl.style.color=perfect?'#fff':'#8cf5bd';floatEl.style.textShadow=perfect?'0 0 20px rgba(255,255,255,.85)':'0 0 18px rgba(34,208,122,.75)'}
function miss(){lives--;updateHud();root.classList.remove('game-hit');void root.offsetWidth;root.classList.add('game-hit');if(lives<=0)finish()}
function hit(){const delta=Math.abs(diff(angle,target)),green=delta<=zoneWidth/2,perfect=delta<=zoneWidth*.16;if(!green){miss();return}score+=perfect?2:1;updateHud();floatScore(perfect?'Mukammal! +2':'+1',perfect);zoneWidth=Math.max(MIN_ZONE,zoneWidth*.95);const jump=(.7+Math.random()*2.5)*(Math.random()<.5?-1:1);target=norm(angle+jump);speed=Math.min(MAX_SPEED,speed+.12);if(Math.random()<.5)direction*=-1}
play.addEventListener('pointerdown',e=>{if(!running)return;const now=performance.now();if(now-lastTap<120)return;lastTap=now;e.preventDefault();hit()},{passive:false});
$('game-start').addEventListener('click',e=>{e.stopPropagation();start()});$('game-restart').addEventListener('click',e=>{e.stopPropagation();start()});
if('ResizeObserver'in window)new ResizeObserver(()=>{if(!play.classList.contains('hidden'))resize()}).observe(canvas);else window.addEventListener('resize',resize);
document.addEventListener('visibilitychange',()=>{if(document.hidden&&running){running=false;cancelAnimationFrame(raf)}else if(!document.hidden&&!play.classList.contains('hidden')&&!running){running=true;lastFrame=performance.now();raf=requestAnimationFrame(frame)}});
})();