import {api} from './api.js';
import {$,esc,toast,busy,changesHTML} from './ui.js';
const labels={expression:'نافذة التعبير',humor_rewrite:'تحويل المواقف',literature_refine:'تهذيب الأدب',legacy_expression:'تقييمات التعبير القديمة — معيار سابق'};
export function renderWritingStats(stats){
 $('writing-stats').innerHTML=Object.entries(stats||{}).map(([key,s])=>`<div class="stat"><b>${labels[key]||esc(key)}</b><strong>${s.average===null?'—':esc(s.average)+' / 100'}</strong><span>${s.count} نص · أفضل درجة: ${s.best===null?'—':esc(s.best)}</span></div>`).join('');
}
const list=items=>items.length?'<ul>'+items.map(s=>`<li>${esc(s)}</li>`).join('')+'</ul>':'<p class="muted">لا توجد ملاحظات إضافية.</p>';
export function addTextActions(container,text){
 const actions=document.createElement('div');actions.className='row result-actions';
 const copy=document.createElement('button');copy.type='button';copy.className='quiet';copy.textContent='▣ نسخ النتيجة';
 copy.onclick=async()=>{try{await navigator.clipboard.writeText(text);toast('تم نسخ النص.');}catch{toast('تعذر النسخ التلقائي؛ حدّد النص وانسخه يدويًا.');}};
 const speak=document.createElement('button');speak.type='button';speak.className='quiet';speak.textContent='◖ استمع';
 speak.onclick=()=>{if(!('speechSynthesis' in window)){toast('القراءة الصوتية غير مدعومة في هذا المتصفح.');return;}speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(text);u.lang='ar-SA';const voice=speechSynthesis.getVoices().find(v=>v.lang.startsWith('ar'));if(voice)u.voice=voice;u.onerror=()=>toast('تعذرت القراءة؛ تحقق من توفر صوت عربي على الجهاز.');speechSynthesis.speak(u);};
 actions.append(copy,speak);container.append(actions);
}
export function showAssessment(container,r){
 container.innerHTML=`<span class="pill">✓ اكتملت المعالجة</span><p class="notice">تقييم تعليمي تقريبي للنص الأصلي. العامية ليست خطأً نحويًا في ذاتها.</p><h3>النص الأصلي</h3><p class="original-text">${esc(r.original)}</p><h3>الصياغة المقترحة بالفصحى</h3><p class="fusha">${esc(r.corrected)}</p><h3>${esc(r.score_label||'تقييم النص الأصلي')}: ${r.score}/100</h3><p class="muted">${esc(r.level)} · كل معيار من 25، والمجموع من 100.</p><div class="rubric-grid">${r.criteria.map(c=>`<div class="rubric-item"><strong>${esc(c.name)}: ${c.score}/25</strong><p>${esc(c.explanation)}</p></div>`).join('')}</div><h3>تصحيح الأخطاء وتحسين الصياغة</h3>${r.corrections.length?r.corrections.map(c=>`<span class="pill">${esc(c.category)}</span>${changesHTML([c])}`).join(''):'<p class="muted">لم تُذكر أخطاء تحتاج إلى تصحيح.</p>'}<h3>من العامية إلى الفصحى</h3><p class="muted">تغيير السجل اللغوي منفصل عن تصحيح النحو والإملاء.</p>${r.dialect_changes.length?changesHTML(r.dialect_changes):'<p class="muted">لم تُرصد كلمات عامية تحتاج إلى تحويل.</p>'}<h3>نقاط القوة</h3>${list(r.strengths)}<h3>ملاحظات التحسين</h3>${list(r.improvements)}${r.rhetoric.length?'<h3>الصور المجازية والأساليب البلاغية</h3>'+list(r.rhetoric):''}${r.humor_note?`<h3>ملاحظة عن الطرافة</h3><p>${esc(r.humor_note)}</p>`:''}${r.alternative?`<div class="notice"><h3>اقتراح بديل — ليس نقلًا حرفيًا للموقف</h3><p>${esc(r.alternative)}</p></div>`:''}${r.vocabulary.length?'<h3>مفردات وتعبيرات</h3>'+changesHTML(r.vocabulary):''}<p>${esc(r.feedback)}</p><div class="notice">تمرينك: ${esc(r.exercise)}</div><p class="muted">${r.counts_as_user_performance?'النص الأصلي من كتابة المستخدم؛ '+(r.points?'+'+r.points+' نقاط.':'لم تُمنح نقاط إضافية (تكرار النص أو بلوغ الحد اليومي).'):'نص تدريبي أو مولّد: لا يدخل في درجات كتابتك أو نقاط إعادة الصياغة.'}</p>`;
 addTextActions(container,r.corrected);
}
export function selectWritingTab(id,focus=false){
 const panel=$(id);if(!panel)return;
 const tabs=panel.closest('.view').querySelectorAll('[data-writing-tab]');
 tabs.forEach(b=>{const active=b.dataset.writingTab===id;b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1;$(b.dataset.writingTab).hidden=!active;if(active&&focus)b.focus();});
}
export function setupWriting(refresh){
 let examples={humor:[],literature:[]},savedResult=null,uploadSequence=0;
 const protectedControls=()=>document.querySelectorAll('#literature-process input,#literature-process select,#literature-process textarea,#literature-process button');
 async function loadSaved(){const data=await api('literature/saved');$('saved-text-select').innerHTML='<option value="">اختر نصًا محفوظًا</option>'+data.items.map(s=>`<option value="${esc(s.id)}">${esc(s.title)}</option>`).join('');}
 // Load once; failure is visible and the refresh button retries.
 api('writing/examples').then(data=>{examples=data;for(const kind of ['humor','literature'])$(kind+'-example').innerHTML+='<optgroup label="أمثلة تدريبية">'+data[kind].map(e=>`<option value="${esc(e.id)}">${esc(e.title)}</option>`).join('')+'</optgroup>';}).catch(e=>toast(e.message));
 document.querySelectorAll('[data-writing-tab]').forEach(b=>{
  b.onclick=()=>selectWritingTab(b.dataset.writingTab);
  b.onkeydown=e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();const buttons=[...b.parentElement.querySelectorAll('[role=tab]')];const index=buttons.indexOf(b);const next=e.key==='Home'?0:e.key==='End'?buttons.length-1:(index+1)%buttons.length;selectWritingTab(buttons[next].dataset.writingTab,true);};
 });
 $('humor-example').onchange=()=>{const item=examples.humor.find(e=>e.id===$('humor-example').value);if(item)$('humor-input').value=item.text;};
 $('literature-example').onchange=()=>{const item=examples.literature.find(e=>e.id===$('literature-example').value);if(item){$('literature-input').value=item.text;$('literature-type').value=item.text_type;}};
 $('literature-input-method').onchange=()=>{const method=$('literature-input-method').value;$('literature-upload-panel').hidden=method!=='upload';$('literature-library-panel').hidden=method!=='library';if(method==='library')loadSaved().catch(e=>toast(e.message));};
 $('literature-file').onchange=async()=>{
  const file=$('literature-file').files[0];if(!file)return;const seq=++uploadSequence;
  const status=$('upload-status');status.textContent='جاري قراءة الملف…';
  try{
   if(!file.name.toLowerCase().endsWith('.txt'))throw new Error('ارفع ملف TXT فقط.');
   if(file.size>16384)throw new Error('الملف أكبر من 16 كيلوبايت.');
   if(!file.size)throw new Error('الملف النصي فارغ.');
   const bytes=new Uint8Array(await file.arrayBuffer());let binary='';for(const b of bytes)binary+=String.fromCharCode(b);
   const result=await api('literature/import-txt',{filename:file.name,content_base64:btoa(binary)});
   if(seq!==uploadSequence)return;$('literature-input').value=result.text;status.textContent=`تم تحميل النص (${result.characters} حرف). راجعه ثم اضغط هذّب النص وقيّمه.`;
  }catch(e){if(seq===uploadSequence)status.textContent=e.message;}
  finally{$('literature-file').value='';}
 };
 const configs=[['expression','expression-form','expression-result','expression',()=>({text:$('expression-input').value,style:$('expression-style').value})],['humor','humor-rewrite-form','humor-rewrite-result','humor/rewrite',()=>({text:$('humor-input').value,style:$('humor-style').value})],['literature','literature-refine-form','literature-refine-result','literature/refine',()=>({text:$('literature-input').value,text_type:$('literature-type').value,tone:$('literature-tone').value})]];
 for(const [kind,form,resultId,route,data] of configs){$(form).onsubmit=async e=>{
  e.preventDefault();const input=data();if(!input.text.trim()){toast('اكتب النص أولًا.');return;}if(input.text.length>4000){toast('النص يتجاوز 4000 حرف.');return;}
  if($(resultId).dataset.busy)return;
  if(kind==='literature'){++uploadSequence;savedResult=null;$('save-literature-form').hidden=true;protectedControls().forEach(el=>el.disabled=true);}
  await busy($(resultId),e.submitter,'جاري إعادة الصياغة وتقييم النص الأصلي…',async()=>{
   const r=await api(route,input);showAssessment($(resultId),r);
   if(kind==='literature'){savedResult=r;$('save-literature-form').hidden=false;}
   try{await refresh();}catch(err){toast('تمت المعالجة، لكن تعذر تحديث الإحصاءات: '+err.message);}
  });
  if(kind==='literature')protectedControls().forEach(el=>el.disabled=false);
 };}
 $('refresh-saved-texts').onclick=()=>loadSaved().catch(e=>toast(e.message));
 $('open-saved-text').onclick=async e=>{
  const sid=$('saved-text-select').value;if(!sid){toast('اختر نصًا محفوظًا أولًا.');return;}
  const b=e.currentTarget;b.disabled=true;
  try{const saved=await api('literature/saved/'+encodeURIComponent(sid));const r=saved.result;
   $('literature-input').value=r.original;$('literature-type').value=r.options.text_type;$('literature-tone').value=r.options.tone;$('saved-title').value=saved.title;
   savedResult=r;showAssessment($('literature-refine-result'),{...r,points:0});$('save-literature-form').hidden=false;toast('تم فتح الأصل والنسخة المهذبة دون إعادة تقييم أو نقاط.');
  }catch(err){toast(err.message);}finally{b.disabled=false;}
 };
 $('save-literature-form').onsubmit=async e=>{
  e.preventDefault();if(!savedResult){toast('هذّب النص أولًا.');return;}const b=e.submitter;b.disabled=true;
  try{await api('literature/saved',{title:$('saved-title').value,result_id:savedResult.result_id});toast('تم حفظ النص الأصلي ونسخته المهذبة.');await loadSaved();}
  catch(err){toast(err.message);}finally{b.disabled=false;}
 };
}
