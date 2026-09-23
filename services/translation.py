import json
import re
from services.config import ROOT
from services.schemas import Translation
from services.openai_service import AIError
MAPPINGS = json.loads((ROOT/'data/mappings.json').read_text(encoding='utf-8'))
DIALECTS = json.loads((ROOT/'data/dialects.json').read_text(encoding='utf-8'))
def local_translate(text, dialect):
    group = next((d['local_group'] for d in DIALECTS if d['name']==dialect), None)
    if dialect == 'auto':
        scores = {k:sum(bool(re.search(r'(?<!\w)'+re.escape(w)+r'(?!\w)',text)) for w in v['map']) for k,v in MAPPINGS.items()}
        best = max(scores.values(),default=0)
        winners = [k for k,v in scores.items() if v==best and best>0]
        group = winners[0] if len(winners)==1 else None
    mapping = MAPPINGS.get(group,{}).get('map',{})
    changes=[]
    if mapping:
        pattern = r'(?<!\w)('+'|'.join(re.escape(w) for w in sorted(mapping,key=len,reverse=True))+r')(?!\w)'
        def replace(m):
            old=m.group(); new=mapping[old]
            changes.append({'original':old,'replacement':new,'reason':'مقابل معجمي محلي؛ قد يحتاج إلى تعديل حسب السياق.'})
            return new
        out=re.sub(pattern,replace,text)
    else:
        out=text
    return {'original':text,'fusha':out,'detected_dialect':group or 'غير محددة محليًا','confidence':0.25 if group else 0,
            'explanation':'استبدال معجمي محدود، دون فهم كامل للسياق أو ضمان سلامة التركيب.','changes':changes[:30],
            'learning_note':'المستويات المحسّنة والبليغة تحتاج إلى الذكاء الاصطناعي؛ الوضع المحلي يعرض الاستبدال المباشر فقط.',
            'source':'local','warning':'يعمل التطبيق حاليًا في الوضع المحلي، وقد تكون النتائج أقل دقة.'}
async def translate(data, ai, repo, uid):
    try:
        result=await ai.generate(Translation,
            'حوّل النص وفق المستوى: مباشر بأقل تغيير، محسّن بتركيب طبيعي، بليغ بصياغة جميلة دون إضافة معنى. '
            'احفظ النفي والضمائر والزمان والأسماء. original مطابق للنص. اشرح الكلمات والتغييرات. '
            'اللهجة المختارة تلميح فقط. لا تجزم بلهجة مدينة من عبارة قصيرة؛ اخفض confidence واذكر الاحتمال أو عدم التحديد.',
            data.model_dump(),uid,repo)
        if result.original != data.text:
            raise AIError('ai_invalid','تعذر مطابقة النص الأصلي مع الاستجابة.',502)
        return {**result.model_dump(),'source':'ai','warning':''}
    except AIError as e:
        return {**local_translate(data.text,data.dialect),'ai_error':e.code,'ai_message':e.message}
