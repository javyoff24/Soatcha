(()=> {
const tg=window.Telegram?.WebApp;
const initData=tg?.initData||'';
const $=id=>document.getElementById(id);
const grid=$('wordle-grid'),keyboard=$('wordle-keyboard');
if(!grid||!keyboard)return;
let state={guesses:[],status:'playing',attempts:0,remaining:6};
let current='',busy=false,loaded=false;
const marks={correct:3,present:2,absent:1};
const validMarks=new Set(['correct','present','absent']);
const reduce=window.matchMedia('(prefers-reduced-motion: reduce)');
function api(path,method='GET',body){
 return fetch(path,{method,headers:{'Content-Type':'application/json','X-Telegram-Init-Data':initData},body:body?JSON.stringify(body):undefined})
  .then(async response=>{const data=await response.json().catch(()=>({}));if(!response.ok&&response.status!==409)throw Error(data.error||'So‘rov bajarilmadi');return data});
}
function makeGrid(){
 grid.innerHTML='';
 for(let row=0;row<6;row++){
  const line=document.createElement('div');line.className='wordle-row';line.setAttribute('role','row');
  for(let col=0;col<5;col++){
   const tile=document.createElement('div');tile.className='wordle-tile';tile.setAttribute('role','gridcell');tile.dataset.row=row;tile.dataset.col=col;line.appendChild(tile);
  }
  grid.appendChild(line);
 }
}
function paintKeyboard(){
 const keyStatus={};
 state.guesses.forEach(item=>item.word.split('').forEach((letter,index)=>{
  const status=validMarks.has(item.marks?.[index])?item.marks[index]:null;
  if(status&&(!keyStatus[letter]||marks[status]>marks[keyStatus[letter]]))keyStatus[letter]=status;
 }));
 keyboard.querySelectorAll('button[data-key]').forEach(button=>{
  const status=keyStatus[button.dataset.key];
  button.classList.remove('correct','present','absent');
  if(status)button.classList.add(status);
  button.disabled=state.status!=='playing'||busy;
 });
}
function render(){
 makeGrid();
 state.guesses.forEach((item,row)=>{
  item.word.split('').forEach((letter,col)=>{
   const tile=grid.querySelector('[data-row="'+row+'"][data-col="'+col+'"]');
   const status=validMarks.has(item.marks?.[col])?item.marks[col]:'';
   tile.textContent=letter.toUpperCase();
   if(status)tile.classList.add(status);
   tile.setAttribute('aria-label',letter.toUpperCase()+': '+(status==='correct'?'to‘g‘ri joy':status==='present'?'boshqa joyda bor':status==='absent'?'so‘zda yo‘q':'tekshirilmagan'));
   if(!reduce.matches){tile.classList.add('reveal');tile.style.animationDelay=(col*90)+'ms';}
  });
 });
 if(state.status==='playing'){
  const row=state.guesses.length;
  current.split('').forEach((letter,col)=>{
   const tile=grid.querySelector('[data-row="'+row+'"][data-col="'+col+'"]');
   if(tile){tile.textContent=letter.toUpperCase();tile.classList.add('filled');}
  });
 }
 $('wordle-attempts').textContent=state.remaining+' imkoniyat';
 $('wordle-date').textContent='BUGUN · '+(state.date||'');
 paintKeyboard();
 const result=$('wordle-result');
 result.classList.toggle('hidden',state.status==='playing');
 if(state.status!=='playing'){
  $('wordle-result-title').textContent=state.status==='won'?'Ajoyib! 🎉':'Buguncha shu. ❄️';
  $('wordle-result-text').textContent=state.status==='won'
   ?state.attempts+' ta urinishda topdingiz. Ertaga yangi so‘z!'
   :'Bugungi so‘z: '+(state.answer||'')+'. Ertaga yana urinib ko‘ring.';
 }
}
function message(text,error=false){
 const el=$('wordle-message');el.textContent=text;el.classList.toggle('error',error);
}
function updateCurrent(){
 const row=state.guesses.length;
 for(let col=0;col<5;col++){
  const tile=grid.querySelector('[data-row="'+row+'"][data-col="'+col+'"]');
  if(!tile)continue;
  tile.textContent=(current[col]||'').toUpperCase();
  tile.classList.toggle('filled',!!current[col]);
 }
}
function addLetter(letter){
 if(!loaded||busy||state.status!=='playing'||current.length>=5)return;
 current+=letter;updateCurrent();message('So‘zni kiriting va ENTER bosing.');
}
function removeLetter(){
 if(!loaded||busy||state.status!=='playing'||!current.length)return;
 current=current.slice(0,-1);updateCurrent();
}
function shake(){
 grid.classList.remove('shake');void grid.offsetWidth;grid.classList.add('shake');
}
async function submit(){
 if(!loaded||busy||state.status!=='playing')return;
 if(current.length!==5){message('So‘z 5 ta harfdan iborat bo‘lishi kerak.',true);shake();return;}
 busy=true;paintKeyboard();
 const guess=current;current='';
 try{
  const data=await api('/api/miniapp/wordle/guess','POST',{guess});
  state={...data};render();
  if(data.status==='won')message('🟩 Ajoyib! Bugungi so‘zni topdingiz.');
  else if(data.status==='lost')message('Bugungi jumboq yakunlandi. Qizil — bu harf so‘zda yo‘q.');
  else message('🟩 To‘g‘ri joy · 🟨 Boshqa joyda bor · 🟥 So‘zda yo‘q');
 }catch(error){
  current=guess;updateCurrent();message(error.message,true);shake();
 }finally{busy=false;paintKeyboard();}
}
function press(key){
 if(key==='enter'){submit();return;}
 if(key==='backspace'){removeLetter();return;}
 if(/^[a-z]$/.test(key))addLetter(key);
}
keyboard.addEventListener('click',event=>{
 const button=event.target.closest('button[data-key]');
 if(button)press(button.dataset.key);
});
document.addEventListener('keydown',event=>{
 if($('page-game')?.classList.contains('hidden'))return;
 if(event.ctrlKey||event.metaKey||event.altKey)return;
 if(event.key==='Enter'){event.preventDefault();press('enter');}
 else if(event.key==='Backspace'){event.preventDefault();press('backspace');}
 else if(/^[a-zA-Z]$/.test(event.key))press(event.key.toLowerCase());
});
$('wordle-share')?.addEventListener('click',()=>{
 const symbols={correct:'🟩',present:'🟨',absent:'⬜'};
 const rows=state.guesses.map(item=>item.marks.map(mark=>symbols[mark]||'⬜').join('')).join('\n');
 const text='Soatcha · Kun so‘zi\n'+state.attempts+'/6\n'+rows;
 const url='https://t.me/share/url?url='+encodeURIComponent(location.origin)+'&text='+encodeURIComponent(text);
 if(tg?.openTelegramLink)tg.openTelegramLink(url);
 else if(navigator.clipboard?.writeText)navigator.clipboard.writeText(text).then(()=>message('Natija nusxalandi!')).catch(()=>message(text));
 else message(text);
});
async function load(){
 try{
  const data=await api('/api/miniapp/wordle');
  state={...data};loaded=true;render();
  if(state.status==='playing')message(state.guesses.length?'🟩 To‘g‘ri joy · 🟨 Boshqa joyda bor · 🟥 So‘zda yo‘q':'So‘zni kiriting va ENTER bosing.');
  else message(state.status==='won'?'Bugungi so‘zni topgansiz!':'Bugungi jumboq yakunlangan.');
 }catch(error){
  loaded=false;message(error.message||'O‘yinni yuklab bo‘lmadi.',true);
 }
}
makeGrid();
keyboard.querySelectorAll('button').forEach(button=>button.disabled=true);
load();
window.addEventListener('soatcha:page',event=>{if(event.detail?.page==='game'&&!loaded)load();});
})();
