(()=> {
const tg=window.Telegram?.WebApp; tg?.ready(); tg?.expand();
const $=id=>document.getElementById(id);
let data=null, mode='both', authStep='code';
const initData=tg?.initData||'';
function toast(s){$('toast').textContent=s;$('toast').classList.remove('hidden');setTimeout(()=>$('toast').classList.add('hidden'),2400)}
function fail(s){$('error').textContent=s;$('error').classList.remove('hidden')}
function setSwitch(id,on){$(id).classList.toggle('on',!!on);$(id).setAttribute('aria-pressed',!!on)}
function switchVal(id){return $(id).classList.contains('on')}
async function api(path,method='GET',body){const res=await fetch(path,{method,headers:{'Content-Type':'application/json','X-Telegram-Init-Data':initData},body:body?JSON.stringify(body):undefined});const j=await res.json().catch(()=>({}));if(!res.ok)throw Error(j.error||'So‘rov bajarilmadi');return j}
function addRuleRow(keywords='',reply='',focus=true){const root=$('autoreply-rules-editor');if(!root)return;const row=document.createElement('div');row.className='autoreply-rule';const top=document.createElement('div');top.className='rule-top';const title=document.createElement('strong');title.textContent='Qoida '+(root.children.length+1);const remove=document.createElement('button');remove.type='button';remove.className='rule-remove';remove.setAttribute('aria-label','Qoidani o‘chirish');remove.textContent='×';remove.addEventListener('click',()=>{row.remove();renumberRules()});top.append(title,remove);const keys=document.createElement('input');keys.className='rule-keywords';keys.type='text';keys.maxLength=300;keys.placeholder='Kalit so‘zlar: salom, assalomu alaykum';keys.value=keywords;keys.setAttribute('aria-label','Kalit so‘zlar');const answer=document.createElement('textarea');answer.className='rule-reply';answer.maxLength=4000;answer.rows=2;answer.placeholder='Shu kalit so‘zlarga javob...';answer.value=reply;answer.setAttribute('aria-label','Avtomatik javob');row.append(top,keys,answer);root.append(row);renumberRules();if(focus)keys.focus()}function renumberRules(){const root=$('autoreply-rules-editor');if(!root)return;[...root.children].forEach((row,i)=>{const title=row.querySelector('.rule-top strong');if(title)title.textContent='Qoida '+(i+1)});const count=$('rules-count');if(count)count.textContent=root.children.length+' ta qoida'}function parseRules(){return [...$('autoreply-rules-editor').querySelectorAll('.autoreply-rule')].map(row=>{const raw=row.querySelector('.rule-keywords').value.trim();const keywords=raw.split(/[,;\n]+/).map(x=>x.trim()).filter(Boolean);const reply=row.querySelector('.rule-reply').value.trim();if(!keywords.length||!reply)throw Error('Har bir qoida uchun kamida bitta kalit so‘z va javob yozing.');return {keywords:[...new Set(keywords)],reply}})}function renderRules(rules){const root=$('autoreply-rules-editor');if(!root)return;root.replaceChildren();(Array.isArray(rules)?rules:[]).forEach(rule=>addRuleRow(Array.isArray(rule.keywords)?rule.keywords.join(', '):(rule.keywords||''),rule.reply||'',false));renumberRules()}
function fill(d){data=d;const user=d.user||{};const first=(user.first_name||'do‘st').trim();$('greeting').textContent='Assalomu alaykum, '+first+'!';$('avatar').textContent=(user.first_name||'S').slice(0,1).toUpperCase();const heroText=document.querySelector('.hero p');if(heroText)heroText.textContent='Soatcha’ga xush kelibsiz! Akkauntingizni qulay boshqaring — soat, bio va avtomatik javoblar doimo qo‘lingizda.';$('connection').textContent=d.connected?'Telegram akkaunt ulangan':'Akkaunt ulanmagan';$('connect-card').classList.toggle('hidden',d.connected);$('settings').classList.toggle('hidden',!d.connected);$('bio-text').value=d.bio_text||'';$('bio-count').textContent=$('bio-text').value.length+'/70';
setSwitch('clock-switch',d.clock_enabled);$('timezone').value=d.timezone||'Asia/Tashkent';setSwitch('ar-switch',d.auto_reply_enabled);setSwitch('away-switch',d.auto_reply_away);setSwitch('contacts-switch',d.auto_reply_ignore_contacts);$('reply').value=d.auto_reply_message||'';$('start').value=d.auto_reply_start||'22:00';$('end').value=d.auto_reply_end||'08:00';$('cooldown').value=String(d.auto_reply_cooldown_hours??6);$('exceptions').value=(d.auto_reply_exceptions||[]).join(', ');renderRules(d.auto_reply_rules||[]);mode=d.auto_reply_mode||'both';document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.dataset.mode===mode));document.querySelectorAll('.field select').forEach(select=>select._syncCustomSelect?.());window.dispatchEvent(new Event('soatcha:settings-loaded'))}
async function loadStats(){try{const s=await api('/api/miniapp/autoreply/stats');$('ar-total').textContent=String(s.total??0);$('ar-people').textContent=String(s.people??0)}catch(e){console.warn('Auto Reply stats unavailable',e)}}
async function load(){try{if(!initData)throw Error('Mini App faqat Telegram ichidan ochilganda ishlaydi. Botdagi tugmadan kiring.');const d=await api('/api/miniapp');fill(d);$('loading').classList.add('hidden');$('app').classList.remove('hidden');loadStats()}catch(e){$('loading').textContent=e.message}}
async function save(){try{$('save').disabled=true;$('save').textContent='Saqlanmoqda…';const payload={clock_enabled:switchVal('clock-switch'),timezone:$('timezone').value,auto_reply_enabled:switchVal('ar-switch'),auto_reply_mode:mode,auto_reply_away:switchVal('away-switch'),auto_reply_message:$('reply').value,auto_reply_start:$('start').value,auto_reply_end:$('end').value,auto_reply_cooldown_hours:Number($('cooldown').value),auto_reply_ignore_contacts:switchVal('contacts-switch'),auto_reply_exceptions:$('exceptions').value.split(',').map(x=>x.trim().replace(/^@/,'')).filter(Boolean),auto_reply_rules:parseRules()};const r=await api('/api/miniapp/settings','POST',payload);fill(r);loadStats();toast('Sozlamalar muvaffaqiyatli saqlandi')}catch(e){fail(e.message);toast('Saqlashda xatolik')}finally{$('save').disabled=false;$('save').textContent='O‘zgarishlarni saqlash'}}
['ar-switch','away-switch','contacts-switch'].forEach(id=>$(id).addEventListener('click',()=>setSwitch(id,!switchVal(id))));
document.querySelectorAll('.tab').forEach(t=>t.addEventListener('click',()=>{mode=t.dataset.mode;document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('active',x===t))}));
$('save').addEventListener('click',save);
$('add-rule').addEventListener('click',()=>addRuleRow());
document.querySelectorAll('[data-rule-example]').forEach(button=>button.addEventListener('click',()=>{const examples={salom:['salom, assalomu alaykum','Va alaykum assalom! Hozir xabaringizni ko‘rdim.'],narx:['narx, qancha, necha pul','Narxlar haqida ma’lumotni hozir yuboraman.'],rahmat:['rahmat, tashakkur','Arzimaydi! 😊']};const item=examples[button.dataset.ruleExample];if(item)addRuleRow(item[0],item[1])}));

$('bio-text').addEventListener('input',()=>{$('bio-count').textContent=$('bio-text').value.length+'/70'});
async function authApi(path,body){return api(path,'POST',body)}
$('login-start').addEventListener('click',async()=>{try{$('login-start').disabled=true;$('login-start').textContent='Kutilmoqda…';const r=await authApi('/api/miniapp/auth/start',{phone:$('login-phone').value});if(r.connected){toast(r.message);return load()}authStep='code';$('login-label').textContent='Telegram kodi';$('login-value').type='text';$('login-value').inputMode='numeric';$('login-value').autocomplete='one-time-code';$('login-value').placeholder='Tasdiqlash kodi';$('login-step').classList.remove('hidden');$('login-cancel').classList.remove('hidden');$('login-phone').disabled=true;$('login-start').classList.add('hidden');toast(r.message)}catch(e){fail(e.message)}finally{$('login-start').disabled=false;$('login-start').textContent='Kodni yuborish'}});
$('login-submit').addEventListener('click',async()=>{try{$('login-submit').disabled=true;$('login-submit').textContent='Tekshirilmoqda…';const path=authStep==='code'?'/api/miniapp/auth/code':'/api/miniapp/auth/password';const r=await authApi(path,authStep==='code'?{code:$('login-value').value}:{password:$('login-value').value});if(r.step==='password'){authStep='password';$('login-label').textContent='Ikki bosqichli himoya paroli';$('login-value').value='';$('login-value').type='password';$('login-value').inputMode='text';$('login-value').autocomplete='current-password';$('login-value').placeholder='2FA parol';toast(r.message);return}toast(r.message||'Akkaunt ulandi');await load()}catch(e){fail(e.message)}finally{$('login-submit').disabled=false;$('login-submit').textContent='Tasdiqlash'}});
$('login-cancel').addEventListener('click',async()=>{try{await authApi('/api/miniapp/auth/cancel',{});}catch(e){}$('login-step').classList.add('hidden');$('login-cancel').classList.add('hidden');$('login-start').classList.remove('hidden');$('login-phone').disabled=false;$('login-value').value='';authStep='code';});


function addSnowfall(){
  if(document.getElementById('soatcha-snow')) return;
  const style=document.createElement('style');
  style.id='soatcha-snow-style';
  style.textContent=`
    #soatcha-snow{position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:50;contain:strict}
    #soatcha-snow .snowflake{position:absolute;top:-12px;left:var(--x);width:var(--size);height:var(--size);border-radius:50%;background:rgba(160,196,226,var(--opacity));box-shadow:0 0 7px rgba(190,220,245,.32);animation:soatcha-fall var(--duration) linear var(--delay) infinite;will-change:transform}
    @keyframes soatcha-fall{0%{transform:translate3d(0,-12px,0)}50%{transform:translate3d(var(--drift),50vh,0)}100%{transform:translate3d(calc(var(--drift) * -.45),105vh,0)}}
    @media(prefers-reduced-motion:reduce){#soatcha-snow{display:none}}
  `;
  document.head.appendChild(style);
  if(window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const layer=document.createElement('div');layer.id='soatcha-snow';layer.setAttribute('aria-hidden','true');
  const count=window.innerWidth<600?14:26;
  for(let i=0;i<count;i++){
    const flake=document.createElement('i');flake.className='snowflake';
    flake.style.setProperty('--x',Math.random()*100+'vw');
    flake.style.setProperty('--size',(2+Math.random()*4)+'px');
    flake.style.setProperty('--opacity',(0.28+Math.random()*0.48).toFixed(2));
    flake.style.setProperty('--duration',(9+Math.random()*13)+'s');
    flake.style.setProperty('--delay',(-Math.random()*22)+'s');
    flake.style.setProperty('--drift',(Math.random()*70-35)+'px');
    layer.appendChild(flake);
  }
  document.body.appendChild(layer);
}
addSnowfall();

load();
})();
