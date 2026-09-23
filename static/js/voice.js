import {$,toast} from './ui.js';
export function setupVoice(getText){
  const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  const button=$('mic'),status=$('voice-status');let recognition,listening=false;
  button.onclick=()=>{
    if(!Recognition){status.textContent='الميكروفون غير مدعوم في هذا المتصفح. اكتب الجملة يدويًا.';return;}
    if(!window.isSecureContext){status.textContent='الإدخال الصوتي يحتاج إلى HTTPS أو localhost.';return;}
    if(listening){recognition.stop();return;}
    recognition=new Recognition();recognition.lang='ar-AE';recognition.interimResults=false;recognition.maxAlternatives=1;
    recognition.onstart=()=>{listening=true;status.textContent='جاري الاستماع…';button.textContent='■ إيقاف';};
    recognition.onresult=e=>{const text=e.results[0][0].transcript;$('translation-input').value=text.slice(0,2000);$('translation-input').dispatchEvent(new Event('input'));status.textContent='تم التقاط الكلام. اضغط فصّحها.';};
    recognition.onnomatch=()=>status.textContent='لم يتم التعرف على الكلام. حاول مرة أخرى.';
    recognition.onerror=e=>status.textContent=e.error==='not-allowed'?'لم يُسمح باستخدام الميكروفون. راجع أذونات المتصفح.':'لم يتم التعرف على الكلام. تحقق من الاتصال وحاول مرة أخرى.';
    recognition.onend=()=>{listening=false;button.textContent='♩ تحدث';if(status.textContent==='جاري الاستماع…')status.textContent='لم يتم التعرف على الكلام. حاول مرة أخرى.';};
    try{recognition.start();}catch{status.textContent='تعذر تشغيل الميكروفون. حاول مرة أخرى.';}
  };
  $('speak').onclick=()=>{
    if(!('speechSynthesis' in window)){toast('قراءة النص غير مدعومة في هذا المتصفح.');return;}
    speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(getText());utterance.lang='ar-SA';
    const voice=speechSynthesis.getVoices().find(v=>v.lang.startsWith('ar'));if(voice)utterance.voice=voice;
    utterance.onerror=()=>toast('تعذرت القراءة. قد تحتاج إلى تثبيت صوت عربي على جهازك.');speechSynthesis.speak(utterance);
  };
  $('copy').onclick=async()=>{try{await navigator.clipboard.writeText(getText());toast('تم نسخ النص.');}catch{toast('تعذر النسخ التلقائي. حدّد النص وانسخه يدويًا.');}};
}
