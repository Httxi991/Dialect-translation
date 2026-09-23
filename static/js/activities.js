import {api} from './api.js';
import {$,esc,busy,toast} from './ui.js';
export function resultHTML(r) {
  return `<div class="feedback"><h2>${r.score}% — ${r.score===100?'أحسنت، إجابات موفقة!':'كل محاولة تعلّمك شيئًا'}</h2><p>النقاط المكتسبة: ${r.points}${r.improvement_bonus?' · تتضمن مكافأة تحسّن':''}</p>${r.details.map((d,i)=>`<div class="feedback-item"><strong>${i+1}. ${d.correct?'✓ إجابة صحيحة':'حاول أن تتذكر هذا المقابل'}</strong><p>${esc(d.correct_answer)}</p><p>${esc(d.explanation)}</p></div>`).join('')}</div>`;
}
export function activityUI(container, attempt, refresh) {
  if(attempt.result){container.innerHTML=`<p class="pill">سبق إكمال هذا النشاط</p>${resultHTML(attempt.result)}`;return;}
  const a=attempt.activity,kind=attempt.kind;
  const form=document.createElement('form');form.className='activity-form';
  let selected=[],order=[];
  if(['quiz','match','daily'].includes(kind)){
    const questions=kind==='quiz'?a.questions:[a];
    form.innerHTML=questions.map((q,i)=>`<div class="question"><fieldset><legend><span class="pill">${i+1} / ${questions.length}</span> ${esc(q.question)}</legend><div class="choices">${q.choices.map((c,j)=>`<label class="choice"><input type="radio" name="q${i}" value="${j}" required><span>${esc(c)}</span></label>`).join('')}</div></fieldset></div>`).join('');
  } else {
    form.innerHTML=`<h2>${esc(a.question)}</h2><p class="muted">${kind==='order'?'اضغط الكلمات بالترتيب، واضغط الكلمة المختارة لإعادتها.':'اختر كل الكلمات العامية في الجملة، ثم تحقّق.'}</p><div class="word-bank"></div>${kind==='order'?'<div class="word-answer" aria-live="polite">جملتك ستظهر هنا…</div><button type="button" class="quiet reset-order">إعادة الترتيب</button>':''}`;
    const bank=form.querySelector('.word-bank');
    a.words.forEach((w,i)=>{const b=document.createElement('button');b.type='button';b.textContent=w;b.setAttribute('aria-pressed','false');b.onclick=()=>{
      if(kind==='hunt'){selected=selected.includes(i)?selected.filter(x=>x!==i):[...selected,i];b.classList.toggle('selected',selected.includes(i));b.setAttribute('aria-pressed',String(selected.includes(i)));}
      else {order=order.includes(i)?order.filter(x=>x!==i):[...order,i];b.classList.toggle('selected',order.includes(i));b.setAttribute('aria-pressed',String(order.includes(i)));form.querySelector('.word-answer').textContent=order.map(n=>a.words[n]).join(' ')||'جملتك ستظهر هنا…';}
    };bank.append(b);});
    if(kind==='order')form.querySelector('.reset-order').onclick=()=>{order=[];bank.querySelectorAll('button').forEach(b=>{b.classList.remove('selected');b.setAttribute('aria-pressed','false');});form.querySelector('.word-answer').textContent='جملتك ستظهر هنا…';};
  }
  const submit=document.createElement('button');submit.type='submit';submit.className='primary';submit.textContent='تحقّق من إجابتي ✓';form.append(submit);
  const feedback=document.createElement('div');feedback.setAttribute('aria-live','polite');form.append(feedback);
  form.onsubmit=async e=>{
    e.preventDefault();if(submit.disabled)return;
    let answers;
    if(kind==='hunt'){if(!selected.length){toast('اختر كلمة واحدة على الأقل.');return;}answers=[selected];}
    else if(kind==='order'){if(order.length!==a.words.length){toast('استخدم كل الكلمات لإكمال الجملة.');return;}answers=[order.map(i=>a.words[i]).join(' ')];}
    else{const qs=kind==='quiz'?a.questions:[a];answers=qs.map((q,i)=>q.choices[Number(new FormData(form).get('q'+i))]);}
    submit.disabled=true;
    try{const r=await api(`activities/${attempt.id}/submit`,{answers});feedback.innerHTML=resultHTML(r);form.querySelectorAll('input,button').forEach(b=>b.disabled=true);await refresh();feedback.scrollIntoView({behavior:'smooth',block:'nearest'});}
    catch(err){toast(err.message);submit.disabled=false;}
  };
  container.replaceChildren(form);
}
export function setupActivities(refresh){
  async function start(kind,target,button,prefix){
    const dialect=$(prefix+'-dialect').value;
    const data={dialect,level:$(prefix+'-level').value};
    await busy($(target),button,kind==='quiz'?'جاري إنشاء الاختبار…':'جاري إنشاء سؤال جديد…',async()=>{
      const route=['match','order','hunt'].includes(kind)?'games':kind;
      const attempt=await api(route,route==='games'?{...data,kind}:data);
      activityUI($(target),attempt,refresh);
    });
  }
  $('start-quiz').onclick=e=>start('quiz','quiz-activity',e.currentTarget,'quiz');
  $('start-daily').onclick=e=>start('daily','daily-activity',e.currentTarget,'daily');
  document.querySelectorAll('[data-game]').forEach(b=>b.onclick=()=>start(b.dataset.game,'game-activity',b,'game'));
}
