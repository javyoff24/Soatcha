(()=> {
const tg=window.Telegram?.WebApp;
const initData=tg?.initData||'';
const $=id=>document.getElementById(id);
const api=async(body)=>{const r=await fetch('/api/miniapp/settings',{method:'POST',headers:{'Content-Type':'application/json','X-Telegram-Init-Data':initData},body:JSON.stringify(body)});const j=await r.json().catch(()=>({}));if(!r.ok)throw Error(j.error||'Sozlamalarni saqlab bo‘lmadi');return j};
const get=async()=>{const r=await fetch('/api/miniapp',{headers:{'X-Telegram-Init-Data':initData}});const j=await r.json();if(!r.ok)throw Error(j.error||'Sozlamalar yuklanmadi');return j};
const toast=s=>{const t=$('toast');t.textContent=s;t.classList.remove('hidden');setTimeout(()=>t.classList.add('hidden'),2500)};
const fail=s=>{const e=$('error');e.textContent=s;e.classList.remove('hidden')};
const setSwitch=(id,on)=>{$(id).classList.toggle('on',!!on);$(id).setAttribute('aria-pressed',!!on)};
const isOn=id=>$(id).classList.contains('on');
const fonts={plain:'12:34',double:'𝟏𝟐:𝟑𝟒',circled:'①②:③④',sans:'𝟭𝟮:𝟯𝟰',super:'¹²:³⁴',sans_regular:'𝟣𝟤:𝟥𝟦',mono:'𝟷𝟸:𝟹𝟺',sub:'₁₂:₃₄',full:'１２:３４',negative:'❶❷:❸❹',parentheses:'⑴⑵:⑶⑷',double_circle:'⓵⓶:⓷⓸',outline:'𝟙𝟚:𝟛𝟜',arabic_indic:'١٢:٣٤',persian:'۱۲:۳۴',bengali:'১২:৩৪',devanagari:'१२:३४',thai:'๑๒:๓๔',myanmar:'၁၂:၃၄',khmer:'១២:៣៤',lao:'໑໒:໓໔',tibetan:'༡༢:༣༤',alt_circle:'⓵⓶:⓷⓸',bold_circle:'❶❷:❸❹',roman:'ⅠⅡ:ⅢⅣ'};
const bioFonts=['plain','bold','italic','bold_italic','sans_bold','mono','double','script','fraktur','fullwidth','circled'];
let templates=[];
function preview(){ $('clock-preview').textContent='Ism '+$('clock-separator').value+' '+(fonts[$('clock-font').value]||'12:34') }
function renderTemplates(){
 const list=$('template-list');list.replaceChildren();
 if(!templates.length){const p=document.createElement('p');p.className='hint';p.textContent='Hozircha shablon qo‘shilmagan.';list.append(p);return}
 templates.forEach((item,index)=>{const row=document.createElement('div');row.className='template-item';const text=document.createElement('span');text.textContent=item.template;const del=document.createElement('button');del.type='button';del.className='template-delete';del.textContent='O‘chirish';del.addEventListener('click',()=>{templates.splice(index,1);saveTemplates(isOn('bio-switch'))});row.append(text,del);list.append(row)});
}
function suggested(type,emoji){const map={ramadan:'Ramazongacha {days} kun qoldi',birthday:'Tug‘ilgan kunimgacha {days} kun qoldi',newyear:'Yangi yilgacha {days} kun qoldi',navruz:'Navro‘zgacha {days} kun qoldi',fixed:'Bayramgacha {days} kun qoldi'};return (emoji||'')+' '+map[type]}
function dateVisibility(){const kind=$('template-type').value;$('template-date-wrap').classList.toggle('hidden',!['birthday','fixed'].includes(kind));$('template-text').value=suggested(kind,$('template-emoji').value)}
async function saveTemplates(enabled){try{const r=await api({bio_templates:templates,bio_enabled:!!enabled&&templates.length>0});templates=r.bio_templates||templates;setSwitch('bio-switch',r.bio_enabled);renderTemplates();toast('Bio shablonlari saqlandi')}catch(e){fail(e.message);toast('Bio saqlanmadi')}}
async function saveBioFont(){try{await api({bio_font:$('bio-font').value});toast('Bio shrift saqlandi')}catch(e){fail(e.message);toast('Bio shriftini saqlab bo‘lmadi')}}
async function saveClock(){try{const r=await api({clock_enabled:isOn('clock-switch'),timezone:$('timezone').value,separator:$('clock-separator').value,font_name:$('clock-font').value});setSwitch('clock-switch',r.clock_enabled);preview();toast('Soat sozlamalari saqlandi')}catch(e){fail(e.message);toast('Soat sozlamalari saqlanmadi')}}
async function init(){try{const d=await get();setSwitch('clock-switch',d.clock_enabled);$('clock-separator').value=d.separator||'|';$('clock-font').value=d.font_name||'plain';$('timezone').value=d.timezone||'Asia/Tashkent';$('bio-font').value=d.bio_font||'plain';setSwitch('bio-switch',d.bio_enabled);templates=Array.isArray(d.bio_templates)?d.bio_templates:[];preview();renderTemplates()}catch(e){fail(e.message)}}
$('clock-switch').addEventListener('click',()=>{setSwitch('clock-switch',!isOn('clock-switch'));saveClock()});
['clock-separator','clock-font','timezone'].forEach(id=>$(id).addEventListener('change',saveClock));
$('clock-font').addEventListener('change',preview);$('clock-separator').addEventListener('change',preview);
$('restore-name').addEventListener('click',async()=>{try{const r=await api({restore_name:true,clock_enabled:false});setSwitch('clock-switch',false);toast('Asl ismingiz tiklandi')}catch(e){fail(e.message)}});
$('bio-switch').addEventListener('click',()=>{const enabled=!isOn('bio-switch');if(enabled&&!templates.length){fail('Avval kamida bitta bio shablonini qo‘shing.');setSwitch('bio-switch',false);return}setSwitch('bio-switch',enabled);saveTemplates(enabled)});
$('bio-font').addEventListener('change',saveBioFont);$('template-type').addEventListener('change',dateVisibility);$('template-emoji').addEventListener('change',dateVisibility);
$('add-template').addEventListener('click',async()=>{
 const kind=$('template-type').value;const template=$('template-text').value.trim();if(!template.includes('{days}'))return fail('Bio matnida {days} belgisi bo‘lishi kerak.');if(template.length>70)return fail('Bio matni 70 belgidan oshmasligi kerak.');
 const item={type:kind,template};
 if(kind==='fixed'||kind==='birthday'){const value=$('template-date').value;if(!value)return fail('Sanani tanlang.');const [year,month,day]=value.split('-').map(Number);if(kind==='fixed')item.date=value;else{item.month=month;item.day=day}}
 if(kind==='navruz'){item.type='annual';item.month=3;item.day=21}
 if(kind==='newyear')item.type='newyear';
 if(kind==='ramadan')item.type='ramadan';
 if(templates.length>=5)return fail('Ko‘pi bilan 5 ta shablon qo‘shish mumkin.');
 templates.push(item);await saveTemplates(true);
});
$('clear-templates').addEventListener('click',async()=>{templates=[];await saveTemplates(false)});
$('save-bio').addEventListener('click',async()=>{const b=$('save-bio');try{b.disabled=true;b.textContent='Saqlanmoqda…';await api({bio_text:$('bio-text').value.trim(),bio_font:$('bio-font').value});setSwitch('bio-switch',false);toast('Bio saqlandi')}catch(e){fail(e.message)}finally{b.disabled=false;b.textContent='Bio’ni saqlash'}});
dateVisibility();
init();
})();