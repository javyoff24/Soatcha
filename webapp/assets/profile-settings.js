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
const bioFontNames={plain:'Oddiy',bold:'Qalin',italic:'Qiya',bold_italic:'Qalin qiya',sans_bold:'Sans qalin',mono:'Monospace',double:'Ikki chiziqli',script:'Yozuv',fraktur:'Gotik',fullwidth:'Keng belgili',circled:'Doirali'};
const bioFonts=Object.keys(bioFontNames);
const bioFontMaps={
bold:['𝐀𝐁𝐂𝐃𝐄𝐅𝐆𝐇𝐈𝐉𝐊𝐋𝐌𝐍𝐎𝐏𝐐𝐑𝐒𝐓𝐔𝐕𝐖𝐗𝐘𝐙','𝐚𝐛𝐜𝐝𝐞𝐟𝐠𝐡𝐢𝐣𝐤𝐥𝐦𝐧𝐨𝐩𝐪𝐫𝐬𝐭𝐮𝐯𝐰𝐱𝐲𝐳','𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗'],
italic:['𝐴𝐵𝐶𝐷𝐸𝐹𝐺𝐻𝐼𝐽𝐾𝐿𝑀𝑁𝑂𝑃𝑄𝑅𝑆𝑇𝑈𝑉𝑊𝑋𝑌𝑍','𝑎𝑏𝑐𝑑𝑒𝑓𝑔ℎ𝑖𝑗𝑘𝑙𝑚𝑛𝑜𝑝𝑞𝑟𝑠𝑡𝑢𝑣𝑤𝑥𝑦𝑧',null],
bold_italic:['𝑨𝑩𝑪𝑫𝑬𝑭𝑮𝑯𝑰𝑱𝑲𝑳𝑴𝑵𝑶𝑷𝑸𝑹𝑺𝑻𝑼𝑽𝑾𝑿𝒀𝒁','𝒂𝒃𝒄𝒅𝒆𝒇𝒈𝒉𝒊𝒋𝒌𝒍𝒎𝒏𝒐𝒑𝒒𝒓𝒔𝒕𝒖𝒗𝒘𝒙𝒚𝒛',null],
sans_bold:['𝗔𝗕𝗖𝗗𝗘𝗙𝗚𝗛𝗜𝗝𝗞𝗟𝗠𝗡𝗢𝗣𝗤𝗥𝗦𝗧𝗨𝗩𝗪𝗫𝗬𝗭','𝗮𝗯𝗰𝗱𝗲𝗳𝗴𝗵𝗶𝗷𝗸𝗹𝗺𝗻𝗼𝗽𝗾𝗿𝘀𝘁𝘂𝘃𝘄𝘅𝘆𝘇','𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵'],
mono:['𝙰𝙱𝙲𝙳𝙴𝙵𝙶𝙷𝙸𝙹𝙺𝙻𝙼𝙽𝙾𝙿𝚀𝚁𝚂𝚃𝚄𝚅𝚆𝚇𝚈𝚉','𝚊𝚋𝚌𝚍𝚎𝚏𝚐𝚑𝚒𝚓𝚔𝚕𝚖𝚗𝚘𝚙𝚚𝚛𝚜𝚝𝚞𝚟𝚠𝚡𝚢𝚣','𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿'],
double:['𝔸𝔹ℂ𝔻𝔼𝔽𝔾ℍ𝕀𝕁𝕂𝕃𝕄ℕ𝕆ℙℚℝ𝕊𝕋𝕌𝕍𝕎𝕏𝕐ℤ','𝕒𝕓𝕔𝕕𝕖𝕗𝕘𝕙𝕚𝕛𝕜𝕝𝕞𝕟𝕠𝕡𝕢𝕣𝕤𝕥𝕦𝕧𝕨𝕩𝕪𝕫','𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡'],
script:['𝒜ℬ𝒞𝒟ℰℱ𝒢ℋℐ𝒥𝒦ℒℳ𝒩𝒪𝒫𝒬ℛ𝒮𝒯𝒰𝒱𝒲𝒳𝒴𝒵','𝒶𝒷𝒸𝒹ℯ𝒻ℊ𝒽𝒾𝒿𝓀𝓁𝓂𝓃ℴ𝓅𝓆𝓇𝓈𝓉𝓊𝓋𝓌𝓍𝓎𝓏',null],
fraktur:['𝔄𝔅ℭ𝔇𝔈𝔉𝔊ℌℑ𝔍𝔎𝔏𝔐𝔑𝔒𝔓𝔔ℜ𝔖𝔗𝔘𝔙𝔚𝔛𝔜ℨ','𝔞𝔟𝔠𝔡𝔢𝔣𝔤𝔥𝔦𝔧𝔨𝔩𝔪𝔫𝔬𝔭𝔮𝔯𝔰𝔱𝔲𝔳𝔴𝔵𝔶𝔷',null],
fullwidth:['ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ','ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ','０１２３４５６７８９'],
circled:['ⒶⒷⒸⒹⒺⒻⒼⒽⒾⒿⓀⓁⓂⓃⓄⓅⓆⓇⓈⓉⓊⓋⓌⓍⓎⓏ','ⓐⓑⓒⓓⓔⓕⓖⓗⓘⓙⓚⓛⓜⓝⓞⓟⓠⓡⓢⓣⓤⓥⓦⓧⓨⓩ','⓪①②③④⑤⑥⑦⑧⑨']};
function styleBioSample(sample,font){const map=bioFontMaps[font];if(!map)return sample;const src=['ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz','0123456789'];let out='';for(const ch of sample){let converted=ch;for(let i=0;i<src.length;i++){const at=src[i].indexOf(ch);if(at>=0&&map[i]){converted=Array.from(map[i])[at]||ch;break}}out+=converted}return out}
function renderBioFontOptions(){const root=$('bio-font-options');if(!root)return;root.replaceChildren();for(const font of bioFonts){const button=document.createElement('button');button.type='button';button.className='bio-font-option';button.dataset.font=font;button.setAttribute('aria-pressed',font===$('bio-font').value?'true':'false');const name=document.createElement('span');name.className='bio-font-name';name.textContent=bioFontNames[font];const sample=document.createElement('span');sample.className='bio-font-sample';sample.textContent=styleBioSample('Ramazongacha 10 kun',font);button.append(name,sample);button.addEventListener('click',()=>{$('bio-font').value=font;renderBioFontOptions();saveBioFont()});root.append(button)}}
let templates=[];

/* Accessible custom dropdowns: keep native selects as data/state only. */
function installCustomSelects(){
 const bioFontSelect=$('bio-font');if(bioFontSelect){bioFontSelect.classList.add('native-select-state');bioFontSelect.tabIndex=-1;}
 document.querySelectorAll('.field select:not(#bio-font)').forEach((select,index)=>{
  if(select.dataset.customized==='true')return;
  select.dataset.customized='true';
  const wrap=document.createElement('div');wrap.className='custom-select';wrap.dataset.selectIndex=String(index);
  const trigger=document.createElement('button');trigger.type='button';trigger.className='custom-select-trigger';trigger.setAttribute('aria-haspopup','listbox');trigger.setAttribute('aria-expanded','false');
  const value=document.createElement('span');value.className='custom-select-value';
  const chevron=document.createElement('span');chevron.className='custom-select-chevron';chevron.setAttribute('aria-hidden','true');chevron.textContent='⌄';
  trigger.append(value,chevron);
  const menu=document.createElement('div');menu.className='custom-select-menu';menu.setAttribute('role','listbox');menu.hidden=true;
  const options=Array.from(select.options).map((option,i)=>{
   const item=document.createElement('button');item.type='button';item.className='custom-select-option';item.setAttribute('role','option');item.textContent=option.textContent;item.dataset.value=option.value;
   item.addEventListener('click',()=>{select.value=option.value;select.dispatchEvent(new Event('change',{bubbles:true}));close();trigger.focus()});
   menu.append(item);return item;
  });
  function sync(){value.textContent=select.selectedOptions[0]?.textContent||'Tanlang';options.forEach(item=>{const active=item.dataset.value===select.value;item.setAttribute('aria-selected',String(active));item.classList.toggle('selected',active)})}select._syncCustomSelect=sync;
  function open(){menu.hidden=false;trigger.setAttribute('aria-expanded','true');wrap.classList.add('open');const active=options.find(x=>x.dataset.value===select.value)||options[0];active?.focus()}
  function close(){menu.hidden=true;trigger.setAttribute('aria-expanded','false');wrap.classList.remove('open')}
  trigger.addEventListener('click',()=>menu.hidden?open():close());
  trigger.addEventListener('keydown',event=>{if(['ArrowDown','Enter',' '].includes(event.key)){event.preventDefault();open()}});
  menu.addEventListener('keydown',event=>{const current=options.indexOf(document.activeElement);if(event.key==='Escape'){event.preventDefault();close();trigger.focus()}else if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();const next=(current+(event.key==='ArrowDown'?1:-1)+options.length)%options.length;options[next]?.focus()}});
  document.addEventListener('click',event=>{if(!wrap.contains(event.target))close()});
  select.addEventListener('change',sync);
  select.classList.add('native-select-state');select.tabIndex=-1;
  select.insertAdjacentElement('afterend',wrap);wrap.append(trigger,menu);sync();
 });
}

function preview(){ $('clock-preview').textContent='Ism '+$('clock-separator').value+' '+(fonts[$('clock-font').value]||'12:34') }
function renderTemplates(){
 const list=$('template-list');list.replaceChildren();
 if(!templates.length){const p=document.createElement('p');p.className='hint';p.textContent='Hozircha shablon qo‘shilmagan.';list.append(p);return}
 templates.forEach((item,index)=>{const row=document.createElement('div');row.className='template-item';const text=document.createElement('span');text.textContent=item.template;const del=document.createElement('button');del.type='button';del.className='template-delete';del.textContent='O‘chirish';del.addEventListener('click',()=>{templates.splice(index,1);saveTemplates(isOn('bio-switch'))});row.append(text,del);list.append(row)});
}
function suggested(type,emoji){const map={ramadan:'Ramazongacha {days} kun qoldi',birthday:'Tug‘ilgan kunimgacha {days} kun qoldi',newyear:'Yangi yilgacha {days} kun qoldi',navruz:'Navro‘zgacha {days} kun qoldi',fixed:'Bayramgacha {days} kun qoldi'};return (emoji||'')+' '+map[type]}
function dateVisibility(){const kind=$('template-type').value;$('template-date-wrap').classList.toggle('hidden',!['birthday','fixed'].includes(kind));$('template-text').value=suggested(kind,$('template-emoji').value)}
async function saveTemplates(enabled){try{const r=await api({bio_templates:templates,bio_enabled:!!enabled&&templates.length>0});templates=r.bio_templates||templates;setSwitch('bio-switch',r.bio_enabled);renderTemplates();toast('Bio shablonlari saqlandi')}catch(e){fail(e.message);toast('Bio saqlanmadi')}}
async function saveBioFont(){try{await api({bio_font:$('bio-font').value});renderBioFontOptions();toast('Bio shrift saqlandi')}catch(e){fail(e.message);toast('Bio shriftini saqlab bo‘lmadi')}}
async function saveClock(){try{const r=await api({clock_enabled:isOn('clock-switch'),timezone:$('timezone').value,separator:$('clock-separator').value,font_name:$('clock-font').value});setSwitch('clock-switch',r.clock_enabled);preview();toast('Soat sozlamalari saqlandi')}catch(e){fail(e.message);toast('Soat sozlamalari saqlanmadi')}}
async function init(){try{const d=await get();setSwitch('clock-switch',d.clock_enabled);$('clock-separator').value=d.separator||'|';$('clock-font').value=d.font_name||'plain';$('timezone').value=d.timezone||'Asia/Tashkent';$('bio-font').value=d.bio_font||'plain';renderBioFontOptions();setSwitch('bio-switch',d.bio_enabled);templates=Array.isArray(d.bio_templates)?d.bio_templates:[];document.querySelectorAll('.field select').forEach(select=>select._syncCustomSelect?.());preview();renderTemplates()}catch(e){fail(e.message)}}
$('clock-switch').addEventListener('click',()=>{setSwitch('clock-switch',!isOn('clock-switch'));saveClock()});
['clock-separator','clock-font','timezone'].forEach(id=>$(id).addEventListener('change',saveClock));
$('clock-font').addEventListener('change',preview);$('clock-separator').addEventListener('change',preview);
$('restore-name').addEventListener('click',async()=>{try{const r=await api({restore_name:true,clock_enabled:false});setSwitch('clock-switch',false);toast('Asl ismingiz tiklandi')}catch(e){fail(e.message)}});
$('bio-switch').addEventListener('click',()=>{const enabled=!isOn('bio-switch');if(enabled&&!templates.length){fail('Avval kamida bitta bio shablonini qo‘shing.');setSwitch('bio-switch',false);return}setSwitch('bio-switch',enabled);saveTemplates(enabled)});
$('bio-font').addEventListener('change',()=>{renderBioFontOptions();saveBioFont()});$('template-type').addEventListener('change',dateVisibility);$('template-emoji').addEventListener('change',dateVisibility);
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
installCustomSelects();
window.addEventListener('soatcha:settings-loaded',()=>document.querySelectorAll('.field select').forEach(select=>select._syncCustomSelect?.()));
dateVisibility();
init();
})();