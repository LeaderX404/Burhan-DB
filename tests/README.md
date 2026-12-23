# تشغيل اختبارات Burhan-DB ببرهان

مشغّل الاختبارات مكتوب ببرهان لهدف نواتها Linux x86-64. يطلق الحالات في عمليات منفصلة بوسائط مباشرة. لا تحتاج أدوات المستودع إلى ملفات Shell أو Python؛ يمرّر مسار قياس PostgreSQL بيئة محدودة للخادم. يفحص الخرج الدقيق، وحالة الخروج ووجهة رسالة الرفض، وإذن الملفات، وتطابق الإيصالات. الاختبار الذي يفشل يترك سجليه في مجلد الاختبار للفحص، والذي ينجح ينظف مجلده.

## البناء

يلزم توفر بذرة برهان الأصلية ونسخة محلية من **مصادر** برهان تحوي `apps/compiler.burhan` و`linux/x86_64/core.burhan` و`linux/x86_64/compiler_linux.burhan`. لا يغيّر المولّد هذه النسخة ولا ينسخها إلى المستودع. نفّذ الأوامر من جذر `Burhan-DB`، واستبدل المسارين الأولين بمواقعك الفعلية. يجب ألا تكون المخرجات موجودة عند البدء:

```text
/absolute/path/to/seed1 ولد_نواة_الاختبار.burhan -o /tmp/bdb-core-generator
/tmp/bdb-core-generator /absolute/path/to/Burhan /tmp/bdb-test-core.burhan
/absolute/path/to/seed1 /tmp/bdb-test-core.burhan -o /tmp/bdb-test-core
/tmp/bdb-test-core < tests/مشغل.burhan > /tmp/bdb-test-runner.hex
/absolute/path/to/seed1 غلف_المشغل.burhan -o /tmp/bdb-test-packer
/tmp/bdb-test-packer /tmp/bdb-test-runner.hex /tmp/bdb-test
```

علامتا `<` و`>` تعيدان توجيه الدخل والخرج في الطرفية أثناء البناء فقط. المشغّل الناتج لا يحتاجهما:

```text
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-base-test أساس
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-decision-test قرارات
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-claim-test ادعاءات
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-branch-test علاقات
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-causal-test أثر-القرار
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-claim-causal-test أثر-الادعاءات
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-inference-test استدلال
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-replica-test نصاب
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-index-test فهرس
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-capacity-test سعة
```

- «فهرس» يطابق ٨٠٠٠ إيصالًا ويختبر رفض اللقطات والفهارس غير الصالحة.
- «سعة» ينتظر جاهزية عملية الاستعلام قبل بدء القياس؛ يقارن ١٠٬٠٠٠ حدث و٢٥ برهانًا تاريخيًا و١٦ جوابًا ساخنًا.
- المقارنة التاريخية مع PostgreSQL تُشغّل ببرهان أيضًا؛ راجع [أوامر إعادة القياس](../bench/README.md#reproduce).

بعد [بناء موثّق برهان](../tools/README.md)، يشغّل الأمران التاليان اختبارات OpenSSL بمفاتيح مؤقتة:

```text
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-claim-signature-test توثيق-حدث /tmp/bdb-verify
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-chain-signature-test توثيق-سلسلة /tmp/bdb-verify
```

اختبار المزامنة والنصاب: `/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-catch-up-test مزامنة /tmp/bdb-verify`.
اختبار تكامل الطبقات: `/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-cross-layer-test طبقات /tmp/bdb-verify`.
اختبار الشبكة بتثبيت مفاتيح مستقلة: `/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-net-test شبكة /tmp/bdb-verify`. راجع [عنقود etcd بثلاث عقد وmTLS](../REPLICA-WRITES.md#اختبار-فعلي).

- اختبار القارئ الأصلي والتحقق من عدم إخراج نتائج جزئية: `/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-index-native-test فهرس /tmp/bdb-native-index`. [تعليمات بناء القارئ](../bench/README.md#native-batch-executor).
- اختبار نشر لقطة جديدة ورفض الكتابة فوق الاسم القائم: `/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-publish-test نشر /tmp/bdb-verify`.

اختبار شجرة B+ وتصادم بصمة الادعاء وتقاطع الجذور: `/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-history-test فهارس`. راجع [دليل فهارس التاريخ](../docs/فهارس-التاريخ.md).

اختبار دليل الحقائق المحفوظ، بما فيه رفض حدث محذوف أو مكرر وطلب متأخر معيب دون خرج جزئي: `/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-cold-history-test دليل-محفوظ /tmp/bdb-cold-history`. [بناء قارئ الفتح البارد](../docs/فهارس-التاريخ.md#دليل-التاريخ-المحفوظ).

اختبار المخطّط واختيار المسار ومطابقته بالمرجع: `/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-query-planner-test مخطط`. راجع [خطة الاستعلام والدفعات](../docs/مخطط-الاستعلام.md).

مجموعة `مراجعة` تختبر واجهة `راجع()` وسطر أوامرها فوق لقطة فعلية، بما في ذلك التعارض الناتج من سلسلة قواعد، واختيار الأدلة بالأولوية، ورفض المدخلات المخفية والمتجاوزة للسقف. راجع [عقد المراجعة](../docs/مراجعة-الادعاءات.md).

مجموعة `نظرية` تفحص عمليات AGM بمرجع حقيقة مستقل، وواجهة JSON، وإسقاطًا اختياريًا من الدفتر. راجع [محرك نظرية AGM](../docs/نظرية-المراجعة.md).

مجموعة `متجهات` تقارن العد الخطي وSSE2 وJIT بمرجع مستقل، وتقارن معرّفات ٢٨٨ استعلامًا مركّبًا بمرجع المرحلة الثانية وتختبر الرفض دون خرج جزئي. راجع [بناء المنفذ المتجهي](../docs/تنفيذ-متجهي.md).

لاختبار معاملات الدفتر، ابنِ [ناشر المعاملات ومنطقها](../docs/معاملات-محلية.md) ثم غلّف `tests/معاملات.burhan` بمترجم النواة. يجري الاختبار كتابات متزامنة ويتحقق من إيقاف الناشر واستعادته عند خمس نقاط التزام، ويفحص استمرار القراءة أثناء توقيف الكاتب المحضّر ورفض نشره إذا تغيّرت هوية المؤشر. ويتحقق من ترحيل الإصدار السابق ورفض فساد المقدمة والنسخ دون تضمين الذيل غير الملتزم.

لمراجعة تقارير القطع والحمل المختلط، راجع [اختبار صمود المعاملات](../docs/صمود-المعاملات.md). مدقّق التقارير ببرهان، أما القطع فجرى في ضيف منفصل بمخزن ذي ذاكرة متطايرة، وليس بمجرد إيقاف عملية CLI.


### تدوير L4 والموصلات

تشغّل ملفات `اختبار_إجماع_دوار.burhan` و`اختبار_نافذة_إجماع.burhan` و`اختبار_لقطة_إجماع.burhan` ببذرة برهان من الجذر لاختبار ثبات الإيصال والانتخاب بعد التدوير. يبقى `اختبار_حد_انتخاب.burhan` تشخيصًا متوقع الرفض للوضع غير المدوّر عند امتلائه، لا اختبار نجاح. [نتائج التدوير وقطع التخزين](../docs/تدوير-سجل-L4.md).

ينفّذ `اختبار_نتيجة_مصدر.burhan` عقد تجميع الأدلة للموصلات. راجع [تشغيل PostgreSQL وValkey محليًا وأرقام الاختبار](../موصلات/README.md).

تحقق `اختبار_سبعة_مصادر.burhan` من قواعد التجميع عند سبعة مصادر: اتفاق الجميع، وخلاف مصدر واحد، وجواب جزئي، وغياب البيانات. لا يشغّل الاختبار وحده المحركات الخارجية؛ راجع [دليل الموصلات](../موصلات/README.md) لنتائج التحقق الحي وحدود كل مصدر.

يفحص `اختبار_مفتاح_المصدر.burhan` مطابقة مراجع الموصلات السبعة للمفتاح المتوقع، ورفض مفتاح آخر يشترك معه حتى في البادئة.

`tests/موصل_مصطنع.burhan` ملف تنفيذي اختباري لمسار تشغيل الموصلات؛ لا يقرأ قواعد فعلية. بعد بنائه بأدوات النواة، خصّص دليلًا اختباريًا منفصلًا فيه المجمّع الحقيقي باسم `aggregate` ونسخة من الملف الاصطناعي تحت أسماء الموصلات المطلوبة في [جدول الأسماء](../موصلات/README.md#تشغيل-القراءات-بأمر-واحد). لا تثبّته في دليل الموصلات الحقيقية. المفتاح ١ يسمح بفحص الترتيب والأدلة السبعة؛ المفتاح ٨ يجعل Valkey يعيد التعذّر؛ المفتاح ٩ يخرج بمرجع خاطئ يجب رفضه؛ والمفتاح ٩٩ يعلّق Valkey عمدًا لفحص المهلة. بقية قواعد التشغيل في دليل الموصلات.

جرّب قارئ `تاريخ_محفوظ` في وضع الملف ثم وضع `--session` مع الطلبات نفسها. يشغّل `اختبار_جلسة_التاريخ.burhan` مقارنة الخرجين ويتأكد من أن الإطار غير الصالح لم يكتب جوابًا بعد `READY`. التفاصيل في [جلسة الفهرس المحفوظ](../docs/قياس-التدقيق-التاريخي.md#جلسة-على-فهرس-محفوظ-بدل-إعادة-بنائه).

يبني `اختبار_بداية_أرشيف_صفحي.burhan` زوجًا من حالة التصويت والمقاطع لأرضية مختبر فوق أو قرب سقف L4 السابق. لا تستعمله لترحيل مخزن أو تشغيله. [اختبارات الانتخاب والالتزام والقطع](../docs/أرشيف-L4-صفحي.md).

اختبار فهرس إيصالات L4 على الأرشيف الصفحي: [بناء المخزن والتحقق من كل موضع مفهرس](../docs/فهرس-إيصالات-L4.md).

### مختبر سجل العضوية البحثي

استخدم دليلًا جديدًا لا يحوي أي بيانات عقدة. الاختبار التالي يبني الغلاف الأصلي والمنطق البحثي ومشغل قطع العمليات ببرهان، بعد بناء `/tmp/bdb-test-core` و`/tmp/bdb-test-packer` وفق الخطوات أعلاه:

```text
/tmp/bdb-test-core < عقدة_إجماع_أصلي.burhan > /tmp/bdb-member-wrapper.hex
/tmp/bdb-test-packer /tmp/bdb-member-wrapper.hex /tmp/bdb-member-wrapper
/absolute/path/to/seed1 اختبار_منطق_عضوية.burhan -o /tmp/bdb-member-logic
/tmp/bdb-test-core < tests/عضوية-متينة.burhan > /tmp/bdb-member-tests.hex
/tmp/bdb-test-packer /tmp/bdb-member-tests.hex /tmp/bdb-member-tests
/tmp/bdb-member-tests /tmp/bdb-member-wrapper /tmp/bdb-member-logic /tmp/bdb-member-lab-new
```

الخرج المنتظر: `نجحت ١٢ نقطة قطع و٢٦ رفضًا لقيود العضوية البحثية.` رسائل الرفض على قناة الخطأ متوقعة. يبقى دليل الاختبار للفحص. لا تصل هذه الصيغة إلى محرك الإجماع الفعلي.
