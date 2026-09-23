# عقد API

الطلبات POST تستخدم `Content-Type: application/json` و`X-Mufassih-Client: web`، مع ملف تعريف ارتباط الجلسة من الخادم. جميع المسارات تحت `/api`. لا ترسل مفاتيح OpenAI أو عدد النقاط من المتصفح.

| الطريقة والمسار | المدخلات | النتيجة |
|---|---|---|
| GET /health | — | حالة الخادم ووجود إعداد المفتاح (ليس اختبار اتصال فعليًا) |
| GET /bootstrap | — | الملف، الإحصائيات، القواميس المتاحة، المتجر، إعداد AI العام |
| GET /profile | — | الملف والإحصائيات والتقدم |
| POST /profile | name, bio, avatar | ملف محدث؛ لا يقبل نقاطًا |
| POST /translate | text, dialect, level | original, fusha, detected_dialect, confidence, explanation, changes, learning_note, source, warning |
| POST /quiz | dialect, level | id, kind, activity.questions؛ الإجابات مخفية |
| POST /games | dialect, level, kind=match/order/hunt | نشاط جديد صالح بنيويًا |
| POST /daily | dialect, level | نفس نشاط اليوم للملف، مع result بعد الإكمال |
| POST /activities/{id}/submit | answers: قائمة الإجابات | score, points, details؛ التكرار يعيد replayed=true وawarded_now=0 |
| POST /weekly/claim | {} | نقاط المكافأة، صفر عند إعادة المطالبة |
| POST /expression | text | corrected, score, level, corrections, dialect_words, feedback, exercise, points |
| POST /content | kind=humor/literature, topic | title, body, explanation, vocabulary, attribution |
| POST /humaid | message, history | answer, suggestions |
| POST /shop/redeem | reward_id | الملف بعد خصم النقاط وفتح المكافأة |
| POST /shop/equip | reward_id أو default | الملف بعد تطبيق المكافأة |

الاختبارات: answers قائمة من خمسة نصوص مطابقة للخيارات. طابق والتحدي: قائمة بنص واحد. ترتيب: قائمة بجملة واحدة. اصطياد: قائمة داخلية بفهرسة كلمات النشاط من صفر، مثال `{"answers":[[2,4]]}`.

حدود JSON على مستوى HTTP: 40000 بايت، وتوجد حدود أقل لكل حقل. أخطاء التطبيق: `{"error":{"code":"...","message":"رسالة عربية"}}`. طلبات غير صالحة 422، إجراءات غير متاحة 400، حدود استخدام 429، AI غير متاح 503، واستجابة AI غير صالحة 502. في التحويل، أخطاء AI تؤدي إلى استجابة 200 محلية مع source=local وai_error، لأن البديل المحلي يبقى صالحًا كخدمة محدودة.

المحاولة المصححة لا تُمنح نقاطها مرتين. غير المصححة تنتهي بعد 7 أيام، والتحدي اليومي ينتهي بنهاية يومه UTC. مفتاح اليومية الفريد يمنع تعدد نسخ السؤال لنفس المستخدم في اليوم، حتى عند طلبين متزامنين؛ قد يُستهلك طلبا AI متزامنان قبل حسم الحفظ، لذلك لا تستخدم الطلب المكرر لإعادة التوليد.

المخطط الكامل للمدخلات والمخرجات متاح في `/openapi.json`. أُغلقت واجهات Swagger/ReDoc المعتمدة على CDN للحفاظ على تشغيل محلي دون اتصالات واجهة خارجية؛ هذا المستند دليل الاستخدام المحلي.


## إضافات 1.1

| المسار | المدخلات | المخرجات |
|---|---|---|
| POST /expression | text (1–4000), style: فصيح مباشر/فصيح مجازي/بلاغي | تقييم الأصل وإعادة صياغة منظمة |
| POST /humor/rewrite | text، style: خفيف ومباشر/مدرسي لطيف/ذكي وسريع | تقييم اللغة والوضوح، humor_note وصفي وalternative معلن |
| POST /literature/refine | text، text_type: قصة قصيرة/خاطرة/وصف/مثل أو حكمة، tone: واضح/أدبي/أقوى تعبيرًا | تقييم الأصل، النص المهذب وresult_id للحفظ |
| POST /literature/import-txt | filename، content_base64 | نص UTF-8 صالح؛ لا يستدعي AI |
| GET /writing/examples | — | أمثلة أصلية للفكاهة والأدب، مصنفة تدريبية |
| GET /literature/saved | — | قائمة معرّفات النصوص وعناوينها |
| POST /literature/saved | title، result_id | معرّف الحفظ؛ تحدّث تسمية النتيجة ذاتها دون تكرار |
| GET /literature/saved/{id} | — | الأصل والمهذب والتقييم والخيارات لصاحب النص فقط |

الحقول المشتركة: original, corrected, score, criteria (4×25), corrections مع category, dialect_words, dialect_changes, strengths, improvements, rhetoric, humor_note, alternative, vocabulary, feedback, exercise, points, input_origin, counts_as_user_performance, score_label, rubric_version. لا يوجد تقييم للصياغة المولدة محسوب على المستخدم.

مسار /content يبقى للتوليد فقط؛ يضيف mode=generate وcounts_as_user_performance=false ولا يقبل نص معالجة بدل الموضوع. درجات الكتابة المفصولة في stats.writing؛ بيانات المستوى والنقاط والاختبارات القديمة تبقى كما هي. title الأصلي ونتيجة AI ليستا HTML قابلًا للتنفيذ.
