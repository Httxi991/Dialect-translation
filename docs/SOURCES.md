# المصادر وقرارات إعادة البناء

## مرفقات المستخدم

- `github لهجات(1).zip`: قراءة HTML وCSS لفهم تنظيم الأقسام، البطاقات، درج التنقل، الملف والألعاب. أعيد بناء التصميم من الصفر بلوني الأخضر والبيج وواجهتين مستقلتين. لا نعيد استخدام شاشة الدخول الشكلية أو إطار الهاتف الثابت أو بيانات الطلاب الافتراضية.
- `مترجم اللهجات جديد(1).zip`: قراءة خدمات التحويل وOpenAI وملف mappings. نُقلت بيانات القاموس المحدودة بعد تصحيح المقابلات الملتبسة وإضافة عبارات أطول، وأعيد بناء منطق المطابقة. لم تُنسخ خدمات الشبكة القديمة أو ملفات pyc أو بيانات المستخدمين.
- وجد في المصدر القديم نص يشبه مفتاح API؛ لم يُنقل إلى المشروع. إذا كان مفتاحًا فعليًا يجب إلغاؤه من حساب صاحبه، لا مجرد حذفه من الملفات.

الأيقونات الجديدة مرسومة برمجيًا خصيصًا لهذا المشروع، والواجهة لا تعتمد صورًا أو شعارًا من المصدرين.

## مراجع تقنية رسمية

راجعت وثائق OpenAI ونموذج GPT-5.6 Luna وService Worker أثناء البناء بتاريخ 2026-09-21:

- OpenAI، [Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs): استخدام Responses.parse ومخطط Pydantic، مع تحقق إضافي منطقي على الخادم.
- OpenAI، [Model catalog](https://developers.openai.com/api/docs/models): الاسم الافتراضي `gpt-5.6-luna`. وجوده في الدليل لا يثبت إمكانية حساب محدد الوصول إليه.
- MDN، [Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API): شرط السياق الآمن واعتبار localhost للتطوير.

روابط رسمية إضافية للاستكمال:

- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [Python sqlite3](https://docs.python.org/3/library/sqlite3.html)
- [MDN SpeechRecognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition)
- [MDN SpeechSynthesis](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis)
- [MDN Web app manifests](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest)

التعليمات والإرشادات العربية داخل الواجهة نصوص أصلية لهذا المشروع. المحتوى الذي ينشئه المستخدم لاحقًا عبر AI ليس اقتباسًا من هذه المراجع ولا يثبت صحته اللغوية بمجرد اجتياز JSON validation.
