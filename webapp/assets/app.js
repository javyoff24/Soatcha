(()=> {
const tg=window.Telegram?.WebApp; tg?.ready(); tg?.expand();
const $=id=>document.getElementById(id);
let data=null, mode='both';
const initData=tg?.initData||'';
function toast(s){$('toast').textContent=s;$('toast').classList.remove('hidden');setTimeout(()=>$('toast').classList.add('hidden'),2400)}
function fail(s){$('error').textContent=s;$('error').classList.remove('hidden')}
function setSwitch(id,on){$(id).classList.toggle('on',!!on);$(id).setAttribute('aria-pressed',!!on)}
function switchVal(id){return $(id).classList.contains('on')}
async function api(path,method='GET',body){const res=await fetch(path,{method,headers:{'Content-Type':'application/json','X-Telegram-Init-Data':initData},body:body?JSON.stringify(body):undefined});const j=await res.json().catch(()=>({}));if(!res.ok)throw Error(j.error||'So‘rov bajarilmadi');return j}
function parseRules(raw){return raw.split('\n').map(x=>x.trim()).filter(Boolean).map(line=>{const i=line.indexOf('=>');if(i<1)throw Error('Kalit so‘zli javob formati: kalit => javob');const keywords=line.slice(0,i).split(',').map(x=>x.trim()).filter(Boolean);const reply=line.slice(i+2).trim();if(!keywords.length||!reply)throw Error('Kalit so‘z va javob bo‘sh bo‘lmasin');return {keywords,reply}})}
function fill(d){data=d;const user=d.user||{};$('greeting').textContent='Salom, '+(user.first_name||'xush kelibsiz')+'!';$('avatar').textContent=(user.first_name||'S').slice(0,1).toUpperCase();$('connection').textContent=d.connected?'Telegram akkaunt ulangan':'Akkaunt ulanmagan';$('connect-card').classList.toggle('hidden',d.connected);$('settings').classList.toggle('hidden',!d.connected);
setSwitch('clock-switch',d.clock_enabled);$('timezone').value=d.timezone||'Asia/Tashkent';setSwitch('ar-switch',d.auto_reply_enabled);setSwitch('away-switch',d.auto_reply_away);setSwitch('contacts-switch',d.auto_reply_ignore_contacts);$('reply').value=d.auto_reply_message||'';$('start').value=d.auto_reply_start||'22:00';$('end').value=d.auto_reply_end||'08:00';$('cooldown').value=String(d.auto_reply_cooldown_hours??6);$('exceptions').value=(d.auto_reply_exceptions||[]).join(', ');$('rules').value=(d.auto_reply_rules||[]).map(r=>(Array.isArray(r.keywords)?r.keywords.join(','):r.keywords)+' => '+r.reply).join('\n');mode=d.auto_reply_mode||'both';document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.dataset.mode===mode))}
async function load(){try{if(!initData)throw Error('Mini App faqat Telegram ichidan ochilganda ishlaydi. Botdagi tugmadan kiring.');const d=await api('/api/miniapp');fill(d);$('loading').classList.add('hidden');$('app').classList.remove('hidden')}catch(e){$('loading').textContent=e.message}}
async function save(){try{$('save').disabled=true;$('save').textContent='Saqlanmoqda…';const payload={clock_enabled:switchVal('clock-switch'),timezone:$('timezone').value,auto_reply_enabled:switchVal('ar-switch'),auto_reply_mode:mode,auto_reply_away:switchVal('away-switch'),auto_reply_message:$('reply').value,auto_reply_start:$('start').value,auto_reply_end:$('end').value,auto_reply_cooldown_hours:Number($('cooldown').value),auto_reply_ignore_contacts:switchVal('contacts-switch'),auto_reply_exceptions:$('exceptions').value.split(',').map(x=>x.trim().replace(/^@/,'')).filter(Boolean),auto_reply_rules:parseRules($('rules').value)};const r=await api('/api/miniapp/settings','POST',payload);fill(r);toast('Sozlamalar muvaffaqiyatli saqlandi')}catch(e){fail(e.message);toast('Saqlashda xatolik')}finally{$('save').disabled=false;$('save').textContent='O‘zgarishlarni saqlash'}}
['clock-switch','ar-switch','away-switch','contacts-switch'].forEach(id=>$(id).addEventListener('click',()=>setSwitch(id,!switchVal(id))));
document.querySelectorAll('.tab').forEach(t=>t.addEventListener('click',()=>{mode=t.dataset.mode;document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('active',x===t))}));
$('save').addEventListener('click',save);
$('connect-btn').addEventListener('click',()=>{if(tg){tg.close()}});
load();
})();
