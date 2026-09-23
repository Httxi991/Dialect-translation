export const $ = id => document.getElementById(id);
export const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
let toastTimer;
export function toast(message) { const box=$('toast');box.textContent=message;box.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>box.hidden=true,5000); }
export function errorHTML(message) {return `<div class="error" role="alert">${esc(message)}</div>`;}
export async function busy(target, button, label, operation) {
  if (target.dataset.busy) return;
  target.dataset.busy='true';target.setAttribute('aria-busy','true');
  target.innerHTML=`<div class="loading" role="status"><span class="spinner" aria-hidden="true"></span>${esc(label)}</div>`;
  if (button) button.disabled=true;
  try {await operation();} catch(e) {target.innerHTML=errorHTML(e.message);}
  finally {delete target.dataset.busy;target.removeAttribute('aria-busy');if(button)button.disabled=false;}
}
export function changesHTML(changes) {
  return changes.map(c=>`<div class="change"><del>${esc(c.original)}</del> ← <strong>${esc(c.replacement)}</strong><p>${esc(c.reason)}</p></div>`).join('');
}
export function saveLocal(key,value) {try{localStorage.setItem(key,JSON.stringify(value));}catch{toast('تعذر حفظ الإعدادات في المتصفح.');}}
export function readLocal(key,fallback) {try{const v=localStorage.getItem(key);return v===null?fallback:JSON.parse(v);}catch{return fallback;}}
