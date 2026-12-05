(()=> {
const tg=window.Telegram?.WebApp;
const initData=tg?.initData||'';
const $=id=>document.getElementById(id);
const toast=s=>{const el=$('toast');el.textContent=s;el.classList.remove('hidden');setTimeout(()=>el.classList.add('hidden'),2400)};
$('save-bio')?.addEventListener('click',async()=>{
 const button=$('save-bio');
 try{
  button.disabled=true;button.textContent='Saqlanmoqda…';
  const response=await fetch('/api/miniapp/settings',{method:'POST',headers:{'Content-Type':'application/json','X-Telegram-Init-Data':initData},body:JSON.stringify({bio_text:$('bio-text').value.trim()})});
  const result=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(result.error||'Bio saqlanmadi');
  toast('Bio muvaffaqiyatli saqlandi');
 }catch(error){toast(error.message||'Bio saqlanmadi')}
 finally{button.disabled=false;button.textContent='Bio’ni saqlash'}
});
})();