import {setupWriting,renderWritingStats,addTextActions,selectWritingTab} from './writing.js';
import {api} from './api.js';
import {$,esc,toast,busy,changesHTML,saveLocal,readLocal} from './ui.js';
import {setupActivities} from './activities.js';
import {setupVoice} from './voice.js';
let state,level='مباشر',fusha='',chatHistory=[],current='translate',installPrompt;
const viewLabels={translate:'التحويل',dashboard:'لوحة التقدم',quiz:'الاختبارات',games:'الألعاب',daily:'التحدي اليومي',weekly:'المسار الأسبوعي',expression:'نافذة التعبير',humor:'اضحك مع الفصحى',literature:'أدبنا الفصيح',humaid:'Humaid',shop:'المكافآت',profile:'ملفي الشخصي'};
function navigate(view,updateHash=true){
  if(!viewLabels[view])view='translate';current=view;
  document.querySelectorAll('.view').forEach(el=>el.hidden=el.id!=='view-'+view);
  document.querySelectorAll('[data-view]').forEach(el=>{const active=el.dataset.view===view;el.classList.toggle('active',active);if(active)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current');});
  if($('page-label'))$('page-label').textContent=viewLabels[view];
  if($('drawer')?.open){$('drawer').close();$('drawer-open').setAttribute('aria-expanded','false');}
  if(updateHash)history.replaceState(null,'','#'+view);
  document.title=viewLabels[view]+' | مُفصّح اللسان';
  window.scrollTo({top:0,behavior:'instant'});
  if(['profile','dashboard','weekly','shop'].includes(view)&&state)refresh().catch(e=>toast(e.message));
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-view]');if(b)navigate(b.dataset.view);});
window.addEventListener('hashchange',()=>navigate(location.hash.slice(1),false));
if($('drawer-open')){
  $('drawer-open').onclick=()=>{$('drawer').showModal();$('drawer-open').setAttribute('aria-expanded','true');};
  $('drawer-close').onclick=()=>$('drawer').close();
  $('drawer').addEventListener('close',()=>$('drawer-open').setAttribute('aria-expanded','false'));
  $('drawer').addEventListener('click',e=>{if(e.target===$('drawer')){const r=$('drawer').getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right)$('drawer').close();}});
}
let dark=readLocal('mufassih.dark',window.matchMedia('(prefers-color-scheme: dark)').matches);
document.body.classList.toggle('dark',!!dark);
document.querySelectorAll('.theme-toggle').forEach(b=>b.onclick=()=>{dark=!dark;document.body.classList.toggle('dark',dark);saveLocal('mufassih.dark',dark);});
function renderState(){
 const s=state.stats,p=state.profile,eq=state.equipped;
 renderWritingStats(s.writing);
 document.querySelectorAll('[data-points]').forEach(el=>el.textContent=s.points);
 document.querySelectorAll('[data-name]').forEach(el=>el.textContent=p.name);
 document.querySelectorAll('[data-avatar]').forEach(el=>el.textContent=eq.avatar||p.avatar);
 document.body.classList.toggle('blue',eq.theme==='blue');document.body.classList.toggle('garden',eq.background==='garden');
 $('profile-title').textContent=eq.title||`المستوى ${s.level} · متعلّم الفصحى`;
 if(!['profile-name','profile-bio','profile-avatar'].includes(document.activeElement?.id)){
  $('profile-name').value=p.name;$('profile-bio').value=p.bio;$('profile-avatar').value=p.avatar;
 }
 const metrics=[['الترجمات',s.translations],['الاختبارات',s.quizzes],['متوسط الدرجة',s.average_score+'%'],['الألعاب المكتملة',s.games],['أيام متتالية',s.streak],['النقاط المتاحة',s.points],['كلمات تعلّمتها',s.learned_words.length],['المستوى',s.level]];
 $('stats-grid').innerHTML=metrics.map(([label,value])=>`<div class="stat"><strong>${esc(value)}</strong><span>${label}</span></div>`).join('');
 $('profile-stats').innerHTML=metrics.filter((_,i)=>[1,2,3,4].includes(i)).map(([label,value])=>`<div class="stat"><strong>${esc(value)}</strong><span>${label}</span></div>`).join('');
 $('badges').innerHTML=[...state.badges,...(eq.badge?[eq.badge]:[])].map(b=>`<span class="chip">✦ ${esc(b)}</span>`).join('')||'<p class="muted">ابدأ التحويل لتفتح شارتك الأولى.</p>';
 $('learned-words').innerHTML=s.learned_words.slice(-60).map(w=>`<span class="chip">${esc(w)}</span>`).join('')||'<p class="muted">الكلمات التي تعلّمتها ستظهر هنا.</p>';
 $('score-chart').innerHTML=s.quiz_history.length?s.quiz_history.map((score,i)=>`<div class="chart-column"><strong>${score}%</strong><svg viewBox="0 0 40 110" role="img" aria-label="الاختبار ${i+1}: ${score}%"><rect x="4" y="${105-score}" width="32" height="${Math.max(1,score)}" rx="5" fill="currentColor"/></svg><span>${i+1}</span></div>`).join(''):'<p class="muted">أكمل أول اختبار لرؤية نتائجك.</p>';
 $('dialect-stats').innerHTML=`<p>الأكثر استخدامًا: <strong>${esc(s.favorite_dialect)}</strong></p>`+Object.entries(s.dialects).sort((a,b)=>b[1]-a[1]).map(([d,n])=>`<div class="dialect-row"><span>${esc(d)}</span><progress value="${n}" max="${Math.max(s.translations,1)}" aria-label="${esc(d)}"></progress><b>${n}</b></div>`).join('');
 $('week-caption').textContent=`${state.weekly.week} · موضوع الأسبوع: ${state.weekly.theme} · يبدأ الاثنين، بتوقيت UTC.`;
 $('weekly-tasks').innerHTML=state.weekly.tasks.map(t=>`<article class="weekly-task ${t.done?'done':''}"><small>اليوم ${t.day} ${t.done?'· ✓ مكتمل':''}</small><h3>${esc(t.title)}</h3><p class="muted">${esc(state.weekly.theme)}</p><button class="quiet" data-week-route="${t.route}">${t.done?'تدرّب مجددًا':'ابدأ النشاط'} ↗</button></article>`).join('');
 $('claim-week').disabled=!state.weekly.complete;
 $('shop-items').innerHTML=state.rewards.map((r,i)=>{const owned=state.inventory.includes(r.id);return `<article class="card shop-item"><span class="tile-icon ${i%2?'amber':'green'}">${['🦉','◐','✧','❧','★'][i]}</span><h2>${esc(r.name)}</h2><p>${r.cost} نقطة · مكافأة افتراضية</p><button class="primary" data-reward="${r.id}" data-owned="${owned}" ${!owned&&s.points<r.cost?'disabled':''}>${owned?'استخدام':'استبدال النقاط'}</button></article>`;}).join('');
}
async function refresh(){const data=await api('profile');state={...state,...data};renderState();}
function populateDialects(){
 const groups={};state.dialects.forEach(d=>(groups[d.region]??=[]).push(d.name));
 const options=Object.entries(groups).map(([region,names])=>`<optgroup label="${esc(region)}">${names.map(n=>`<option>${esc(n)}</option>`).join('')}</optgroup>`).join('');
 $('translate-dialect').innerHTML='<option value="auto">اكتشاف تلقائي</option>'+options+'<option value="other">لهجة عربية أخرى</option>';
 document.querySelectorAll('.learning-dialect').forEach(el=>el.innerHTML=options);
 const prefs=readLocal('mufassih.preferences',{});
 if([...$('translate-dialect').options].some(o=>o.value===prefs.dialect))$('translate-dialect').value=prefs.dialect;
 $('custom-dialect-wrap').hidden=$('translate-dialect').value!=='other';
 if(['مباشر','محسّن','بليغ'].includes(prefs.level))setLevel(prefs.level);
}
function setLevel(value){level=value;document.querySelectorAll('[data-level]').forEach(b=>{b.classList.toggle('selected',b.dataset.level===value);b.setAttribute('aria-pressed',String(b.dataset.level===value));});}
document.querySelectorAll('[data-level]').forEach(b=>b.onclick=()=>setLevel(b.dataset.level));
$('translate-dialect').onchange=()=>$('custom-dialect-wrap').hidden=$('translate-dialect').value!=='other';
$('translation-input').addEventListener('input',()=>{$('char-count').textContent=$('translation-input').value.length+' / 2000';});
$('translate-form').onsubmit=e=>{
 e.preventDefault();const text=$('translation-input').value.trim();const d=$('translate-dialect').value;const dialect=d==='other'?$('custom-dialect').value.trim():d;
 if(!text||!dialect){toast('اكتب النص واختر اللهجة أو أدخل اسمها.');return;}
 saveLocal('mufassih.preferences',{dialect:d,level});
 $('copy').disabled=$('speak').disabled=true;fusha='';
 busy($('translation-result'),e.submitter,'جاري تحليل اللهجة وتحويل الجملة…',async()=>{
  const r=await api('translate',{text,dialect,level});fusha=r.fusha;
  $('translation-source').textContent=r.source==='ai'?'✦ ذكاء اصطناعي':'قاموس محلي';
  $('translation-result').innerHTML=`${r.warning?`<div class="notice">${esc(r.warning)}<br>${esc(r.ai_message)}</div>`:''}<span class="pill">${r.confidence>=.8?'اللهجة المكتشفة':'اللهجة المحتملة'}: ${esc(r.detected_dialect)}</span><p class="fusha">${esc(r.fusha)}</p><p class="explanation">${esc(r.explanation)}</p>${changesHTML(r.changes)}<p class="notice">${esc(r.learning_note)}</p>`;
  $('copy').disabled=$('speak').disabled=false;await refresh();
 });
};
setupVoice(()=>fusha);setupActivities(refresh);
['humor','literature'].forEach(kind=>{$(kind+'-form').onsubmit=e=>{e.preventDefault();busy($(kind+'-result'),e.submitter,'جاري إنشاء محتوى جديد…',async()=>{
 const r=await api('content',{kind,topic:$(kind+'-topic').value});$(kind+'-result').innerHTML=`<span class="pill">✦ محتوى تعليمي مولّد</span><h2>${esc(r.title)}</h2><p class="literary">${esc(r.body)}</p><p>${esc(r.explanation)}</p>${changesHTML(r.vocabulary)}<small>${esc(r.attribution)}</small><p class="notice">مولّد بالذكاء الاصطناعي؛ لا يدخل في تقييم كتابتك.</p>`;addTextActions($(kind+'-result'),r.body);try{await refresh();}catch(err){toast(err.message);}
});};});
$('chat-form').onsubmit=async e=>{
 e.preventDefault();const button=e.submitter,message=$('chat-input').value.trim();if(!message||button.disabled)return;button.disabled=true;
 const bubble=document.createElement('div');bubble.className='message user';bubble.textContent=message;$('chat-log').append(bubble);
 const reply=document.createElement('div');reply.className='message assistant';reply.textContent='حميد يفكر في سؤالك…';$('chat-log').append(reply);reply.scrollIntoView({block:'nearest'});
 try{const r=await api('humaid',{message,history:chatHistory.slice(-6)});reply.textContent=r.answer;chatHistory.push({role:'user',content:message},{role:'assistant',content:r.answer.slice(0,2000)});chatHistory=chatHistory.slice(-6);$('chat-input').value='';$('chat-suggestions').replaceChildren();r.suggestions.forEach(s=>{const b=document.createElement('button');b.className='chip';b.textContent=s;b.onclick=()=>{$('chat-input').value=s;$('chat-input').focus();};$('chat-suggestions').append(b);});}
 catch(err){reply.textContent=err.message;}finally{button.disabled=false;reply.scrollIntoView({block:'nearest'});}
};
$('clear-chat').onclick=()=>{if($('chat-form button').disabled)return;chatHistory=[];$('chat-log').innerHTML='<div class="message assistant">لنبدأ من جديد. ما الذي تحب تعلّمه؟</div>';$('chat-suggestions').replaceChildren();};
$('profile-form').onsubmit=async e=>{e.preventDefault();const b=e.submitter;b.disabled=true;try{const r=await api('profile',{name:$('profile-name').value,bio:$('profile-bio').value,avatar:$('profile-avatar').value});state={...state,...r};renderState();toast('تم حفظ ملفك.');}catch(err){toast(err.message);}finally{b.disabled=false;}};
$('claim-week').onclick=async e=>{const b=e.currentTarget;b.disabled=true;try{const r=await api('weekly/claim',{});toast(r.points?`أحسنت! حصلت على ${r.points} نقطة.`:'سبق استلام مكافأة هذا الأسبوع.');await refresh();}catch(err){toast(err.message);}finally{b.disabled=!state?.weekly.complete;}};
document.addEventListener('click',async e=>{
 const week=e.target.closest('[data-week-route]');if(week){const route=week.dataset.weekRoute;if(['literature','humor'].includes(route)){$(route+'-topic').value=state.weekly.theme;selectWritingTab(route+'-generate');}else if(route==='expression'&&!$('expression-input').value)$('expression-input').placeholder='اكتب فقرة عن '+state.weekly.theme;navigate(route);}
 const b=e.target.closest('[data-reward]');if(!b)return;b.disabled=true;
 try{const data=await api(b.dataset.owned==='true'?'shop/equip':'shop/redeem',{reward_id:b.dataset.reward});state={...state,...data};renderState();toast(b.dataset.owned==='true'?'تم تطبيق المكافأة.':'تم فتح المكافأة. اضغط استخدام لتطبيقها.');}catch(err){toast(err.message);b.disabled=false;}
});
$('reset-rewards').onclick=async()=>{try{const r=await api('shop/equip',{reward_id:'default'});state={...state,...r};renderState();toast('تم تطبيق المظهر الافتراضي.');}catch(e){toast(e.message);}};
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installPrompt=e;$('install').hidden=false;});
$('install').onclick=async()=>{if(installPrompt){await installPrompt.prompt();installPrompt=null;$('install').hidden=true;}};
window.addEventListener('offline',()=>toast('انقطع الاتصال بالشبكة. يحتاج التحويل المحلي إلى بقاء الخادم متاحًا.'));
if('serviceWorker' in navigator&&window.isSecureContext){navigator.serviceWorker.register('/service-worker.js').catch(()=>toast('تعذر تفعيل وضع التثبيت. يمكنك متابعة استخدام الموقع.'));}
async function init(){
 try{state=await api('bootstrap');setupWriting(refresh);populateDialects();renderState();if(!state.ai_configured){$('connection-note').hidden=false;$('connection-note').textContent='الوضع المحلي نشط: التحويل المعجمي متاح بحدود. لتشغيل حميد والاختبارات والألعاب، أضف مفتاح OpenAI إلى .env وأعد تشغيل الخادم.';}navigate(location.hash.slice(1)||'translate',false);}
 catch(e){$('connection-note').hidden=false;$('connection-note').textContent=e.message;}
}
init();
