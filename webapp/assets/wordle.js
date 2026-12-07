(()=> {
'use strict';
const tg=window.Telegram?.WebApp;
const initData=tg?.initData||'';
const $=id=>document.getElementById(id);
const grid=$('wordle-grid'),keyboard=$('wordle-keyboard');
if(!grid||!keyboard)return;
tg?.ready?.();
tg?.expand?.();
let state={date:'',guesses:[],status:'playing',attempts:0,remaining:6,max_attempts:6,word_length:5};
let current='',busy=false,loaded=false;
const marks={correct:3,present:2,absent:1};
const validMarks=new Set(['correct','present','absent']);
const reduce=window.matchMedia('(prefers-reduced-motion: reduce)');
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function api(path,method='GET',body){
 return fetch(path,{method,cache:'no-store',credentials:'same-origin',headers:{'Content-Type':'application/json','Cache-Control':'no-cache','X-Telegram-Init-Data':initData},body:body?JSON.stringify(body):undefined})
  .then(async response=>{
   const data=await response.json().catch(()=>({}));
   if(!response.ok&&response.status!==409)throw Error(data.error||('So‘rov bajarilmadi ('+response.status+')'));
   return data;
  });
}
function validPayload(data){
 return !!data&&Array.isArray(data.guesses)&&['playing','won','lost'].includes(data.status)
  &&Number.isInteger(data.word_length)&&data.word_length>=3&&data.word_length<=9
  &&data.guesses.length<=6&&data.guesses.every(item=>typeof item?.word==='string'
   &&/^[a-z]{3,9}$/.test(item.word)&&item.word.length===data.word_length
   &&Array.isArray(item.marks)&&item.marks.length===data.word_length
   &&item.marks.every(mark=>validMarks.has(mark)))
  &&(data.remaining===undefined||Number.isInteger(data.remaining))
  &&(data.attempts===undefined||data.attempts===data.guesses.length);
}
function makeGrid(){
 const size=Math.max(3,Math.min(9,Number(state.word_length)||5));
 grid.style.setProperty('--wordle-length',String(size));
 grid.setAttribute('aria-label','6 qatorli, '+size+' ustunli so‘z maydoni');
 grid.replaceChildren();
 for(let row=0;row<6;row++){
  const line=document.createElement('div');line.className='wordle-row';line.setAttribute('role','row');
  for(let col=0;col<size;col++){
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
 keyboard.setAttribute('aria-disabled',String(!loaded||state.status!=='playing'||busy));
 keyboard.querySelectorAll('button[data-key]').forEach(button=>{
  const status=keyStatus[button.dataset.key];
  button.classList.remove('correct','present','absent');
  if(status)button.classList.add(status);
  button.disabled=!loaded||state.status!=='playing'||busy;
 });
}
function render(animateRow=-1){
 makeGrid();
 state.guesses.forEach((item,row)=>{
  item.word.split('').forEach((letter,col)=>{
   const tile=grid.querySelector('[data-row="'+row+'"][data-col="'+col+'"]');
   if(!tile)return;
   const status=validMarks.has(item.marks?.[col])?item.marks[col]:'';
   tile.textContent=letter.toUpperCase();
   if(status)tile.classList.add(status);
   tile.setAttribute('aria-label',letter.toUpperCase()+': '+(status==='correct'?'to‘g‘ri joy':status==='present'?'boshqa joyda bor':status==='absent'?'so‘zda yo‘q':'tekshirilmagan'));
   if(row===animateRow&&!reduce.matches){tile.classList.add('reveal');tile.style.animationDelay=(col*85)+'ms';}
  });
 });
 if(state.status==='playing'){
  const row=state.guesses.length;
  current.split('').forEach((letter,col)=>{
   const tile=grid.querySelector('[data-row="'+row+'"][data-col="'+col+'"]');
   if(tile){tile.textContent=letter.toUpperCase();tile.classList.add('filled');}
  });
 }
 $('wordle-attempts').textContent=(state.remaining??Math.max(0,6-state.guesses.length))+' imkoniyat';
 $('wordle-date').textContent='BUGUN · '+(state.date||'');
 const heading=$('page-game')?.querySelector('.wordle-heading p');
 if(heading)heading.textContent='Bugungi '+state.word_length+' harfli so‘zni 6 urinishda toping.';
 paintKeyboard();
 const result=$('wordle-result');
 result.classList.toggle('hidden',state.status==='playing');
 if(state.status!=='playing'){
  $('wordle-result-title').textContent=state.status==='won'?'Ajoyib! 🎉':'Buguncha shu. ❄️';
  $('wordle-result-text').textContent=state.status==='won'
   ?(state.attempts??state.guesses.length)+' ta urinishda topdingiz. Ertaga yangi so‘z!'
   :'Bugungi so‘z: '+(state.answer||'')+'. Ertaga yana urinib ko‘ring.';
 }
}
function message(text,error=false){
 const el=$('wordle-message');el.replaceChildren(document.createTextNode(text));el.classList.toggle('error',error);
 if(error&&!loaded&&initData){
  const retry=document.createElement('button');retry.type='button';retry.className='wordle-retry';retry.textContent='Qayta yuklash';
  retry.addEventListener('click',()=>load());el.append(document.createTextNode(' '),retry);
 }
}
function updateCurrent(){
 const row=state.guesses.length;
 for(let col=0;col<state.word_length;col++){
  const tile=grid.querySelector('[data-row="'+row+'"][data-col="'+col+'"]');
  if(!tile)continue;
  tile.textContent=(current[col]||'').toUpperCase();
  tile.classList.toggle('filled',!!current[col]);
 }
}
function addLetter(letter){
 if(!loaded||busy||state.status!=='playing'||current.length>=state.word_length)return;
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
 if(current.length!==state.word_length){message('Bugungi so‘z '+state.word_length+' ta harfdan iborat bo‘lishi kerak.',true);shake();return;}
 busy=true;paintKeyboard();
 const guess=current;current='';
 try{
  const data=await api('/api/miniapp/wordle/guess','POST',{guess});
  if(!validPayload(data))throw Error('O‘yin javobi noto‘g‘ri formatda. Sahifani yangilang.');
  state=data;render(state.guesses.length-1);
  if(data.status==='won')message('Ajoyib! Bugungi so‘zni topdingiz.');
  else if(data.status==='lost')message('Bugungi jumboq yakunlandi.');
  else message('🟩 To‘g‘ri joy · 🟨 Boshqa joyda bor · ⬜ So‘zda yo‘q');
 }catch(error){
  current=guess;updateCurrent();message(error.message||'Javob yuborilmadi. Qayta urinib ko‘ring.',true);shake();
 }finally{busy=false;paintKeyboard();}
}
function press(key){
 if(!loaded||busy||state.status!=='playing')return;
 if(key==='enter'){submit();return;}
 if(key==='backspace'){removeLetter();return;}
 if(/^[a-z]$/.test(key))addLetter(key);
}
keyboard.addEventListener('click',event=>{
 const button=event.target.closest('button[data-key]');
 if(!button||button.disabled)return;
 event.preventDefault();
 press(button.dataset.key);
});
document.addEventListener('keydown',event=>{
 if($('page-game')?.classList.contains('hidden'))return;
 if(event.ctrlKey||event.metaKey||event.altKey||event.isComposing)return;
 if(event.target?.closest?.('input,textarea,select,[contenteditable="true"]'))return;
 if(event.key==='Enter'){event.preventDefault();press('enter');}
 else if(event.key==='Backspace'){event.preventDefault();press('backspace');}
 else if(/^[a-zA-Z]$/.test(event.key)){event.preventDefault();press(event.key.toLowerCase());}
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
 if(busy)return;
 if(!initData){loaded=false;keyboard.querySelectorAll('button').forEach(button=>button.disabled=true);message('O‘yinni Telegram ilovasi ichida oching.',true);return;}
 busy=true;paintKeyboard();
 try{
  let data;
  for(let attempt=0;attempt<2;attempt++){
   try{data=await api('/api/miniapp/wordle');break;}
   catch(error){if(attempt===1)throw error;await wait(450);}
  }
  if(!validPayload(data))throw Error('O‘yin ma’lumotlari noto‘g‘ri. Keyinroq qayta urinib ko‘ring.');
  state=data;loaded=true;current='';render();
  if(state.status==='playing')message(state.guesses.length?'🟩 To‘g‘ri joy · 🟨 Boshqa joyda bor · ⬜ So‘zda yo‘q':'So‘zni kiriting va ENTER bosing.');
  else message(state.status==='won'?'Bugungi so‘zni topgansiz!':'Bugungi jumboq yakunlangan.');
 }catch(error){
  loaded=false;message(error.message||'O‘yinni yuklab bo‘lmadi. Qayta urinib ko‘ring.',true);
 }finally{busy=false;paintKeyboard();}
}
makeGrid();
keyboard.querySelectorAll('button').forEach(button=>button.disabled=true);
load();
window.addEventListener('soatcha:page',event=>{if(event.detail?.page==='game'&&!loaded)load();});
})();