(()=> {
const $=id=>document.getElementById(id);
const nav=$('bottom-nav');
const pages=['home','studio','autoreply','game','settings'];
const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
function showPage(name){
 if(!pages.includes(name))name='home';
 pages.forEach(page=>{
  const el=$('page-'+page);
  if(!el)return;
  const active=page===name;
  el.classList.toggle('hidden',!active);
  if(active&&!reduced.matches){
   el.classList.remove('page-enter');
   void el.offsetWidth;
   el.classList.add('page-enter');
  }else el.classList.remove('page-enter');
 });
 nav?.querySelectorAll('[data-page]').forEach(button=>{
  const active=button.dataset.page===name;
  button.classList.toggle('active',active);
  button.setAttribute('aria-current',active?'page':'false');
 });
 window.scrollTo({top:0,behavior:reduced.matches?'auto':'smooth'});
 window.dispatchEvent(new CustomEvent('soatcha:page',{detail:{page:name}}));
}
nav?.querySelectorAll('[data-page]').forEach(button=>button.addEventListener('click',()=>showPage(button.dataset.page)));
const bio=$('bio-text'),preview=$('bio-live-preview');
function updateBioPreview(){if(preview)preview.textContent=bio?.value?.trim()||'Bio matningiz shu yerda ko‘rinadi'}
bio?.addEventListener('input',updateBioPreview);
window.addEventListener('load',()=>{
 const settings=$('settings');
 const observer=new MutationObserver(()=>{nav?.classList.toggle('hidden',!!settings?.classList.contains('hidden'))});
 if(settings&&nav){observer.observe(settings,{attributes:true,attributeFilter:['class']});nav.classList.toggle('hidden',settings.classList.contains('hidden'))}
 updateBioPreview();
});
showPage('home');
})();
