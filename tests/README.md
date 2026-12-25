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

للمسار البحثي ذي الأرشيف المبرهن والمفاتيح والعضوية الصريحة، راجع أوامر إعادة الاختبار في [شهادات العضوية](../docs/شهادات-عضوية-L4.md)، [أجسام البيانات الموقعة](../docs/أجسام-بيانات-عضوية-L4.md)، [غلاف رسائل النظائر](../docs/مصادقة-نظائر-عضوية-L4.md)، [مختبر SSH](../docs/نقل-عضوية-L4-عبر-SSH.md) و[اختبار سياج نوع المخزن وفقد قرص مصوّت](../docs/فقد-قرص-مصوت-L4.md). تستخدم العينات مفاتيح عامة وتوقيعات اصطناعية فقط؛ لا تشغّل الاختبارات على دلائل العقد الحقيقية.

اختبار عقد مستهلك القرار: [إعادة حساب جواب L0 من لقطة ونسخة محددتين](../docs/قرار-قابل-للتدقيق.md#نتائج-اختبار-العقد).

اختبار [حزمة القرار الموثقة ببيانات L2](../docs/قرار-موثق-ببيانات-L2.md) يعيد بناء العينات الموقعة العامة، ويفحص التوقيعات الصحيحة على تاريخ خاطئ وسباق استبدال اللقطة والردود المخالفة.

اختبار [دفعات القرار الموثق](../docs/دفعات-القرار-الموثق.md) يتحقق من ترتيب ومعرفات الأجوبة، رفض تقرير وطلب معيبين، وسباق استبدال الطلبات.

اختبار [مستهلك القرار للتطبيقات](../docs/مستهلك-القرار.md) يبني العميل من الصفر من بذرة ومصادر محلية مثبتة، ويفحص جميع الحالات المعرفية ورفض إطارات منتحلة مع الاحتفاظ بالبرهان الكامل.

اختبار [حزمة قرار برهان](../docs/حزمة-قرار.md#إعادة-اختبار-سلامة-التثبيت) يبني حزمتين ويطابق الملفات وينقل إحداهما ويختبر الرفض والقطع قبل النشر.

اختبار [أرشيف القرار](../docs/أرشيف-قرار.md#نتائج-الاختبارات) يقارن الأرشيفين ويستخرج الحزمة بأداة tar ويختبر تشغيلها ورفض تغيير الملفات.

### عقد التجميع المرمّز الاختياري

`اختبار_تجميع_مرمز.burhan` يقارن خرج `وصل_اجمع_مرمز` بخرج `تقرير_JSON(وصل_اجمع(...))` بايتًا ببايت. يبني 865 حالة للقيم المركبة والنصية والعددية وNULL والتعارض والتعذر والتهريب، ويثبت عدم تسريب حقول زائدة. شغّل دون وسائط لقبول هذه الحالات، ثم شغّله بعشرة وسائط منفصلة من 0 إلى 9: كل تشغيل يجب أن يرفض بلا سطر جواب (قائمة فارغة، مصدر مكرر، نوع خاطئ، مرجع مفقود، حالة وقيمة غير صالحتين، أو خطأ في آخر مشاهدة).

```text
/absolute/path/to/seed1 اختبار_تجميع_مرمز.burhan -o /tmp/bdb-encoded-aggregation
/tmp/bdb-encoded-aggregation
/tmp/bdb-encoded-aggregation 0
```

الأمر الأخير يجب أن يعيد رمز خروج غير صفري؛ لا تعده نجاحًا بمجرد طباعة رسالة رفض.

### عقد المشاهدات النصية الأصلية

[دليل بناء وتشغيل اختبار المشاهدات](../docs/مشاهدات-أصلية.md): 133 جوابًا بايتًا ببايت (حتى 64 مصدرًا)، 2048 جوابًا إضافيًا، 13 إطار رفض بلا خرج JSON، ورفض لقطة غير موسومة قبل الجاهزية.

### قبول رأس WAL4

أعد بناء المساعد واختبار برهان الأصلي، ثم شغله على **نسخة مختبرية قابلة للتغيير من WAL3** مع فهرس وختم مطابقين ومرساة الختم مثبتة مستقلًا. لا تستخدم مصدرًا حقيقيًا.

```text
/tmp/bdb-test-core < فهرس_مصادق_أصلي.burhan > /tmp/bdb-wal4.hex
/tmp/bdb-test-packer /tmp/bdb-wal4.hex /tmp/bdb-wal4
/tmp/bdb-test-core < tests/رأس4.burhan > /tmp/bdb-wal4-test.hex
/tmp/bdb-test-packer /tmp/bdb-wal4-test.hex /tmp/bdb-wal4-test
/tmp/bdb-wal4-test /tmp/bdb-wal4 /isolated/source /isolated/index /isolated/seal <trusted-old-seal-root> /tmp/wal4-new-test
```

النتيجة `PASS WAL4 migration cuts 1/2/3, recovery, full verification, reject wrong pin`. يحاكي الاختبار قطع العملية؛ تأهيل القرص الافتراضي مستقل، راجع [رأس WAL4](../docs/رأس-WAL4.md).

### قبول كاتب WAL4

استعمل نفس أدوات اختبار كاتب الدلتا المختوم، بما فيها موزع الدلتا المتناثر، بعد إعادة بنائها جميعًا من الفرع نفسه. اختبار `tests/كاتب_رأس4.burhan` ينشئ مصدرًا جديدًا، ويرقي رأسه، ويقطع الكاتب قبل الختم وبعد اسم الجيل وبعد رأس المصدر، ثم يستعيد الرأس ويطابق الإيصال المعاد ويقرأ البرهان.

```text
/tmp/bdb-test-core < tests/كاتب_رأس4.burhan > /tmp/bdb-wal4-writer-test.hex
/tmp/bdb-test-packer /tmp/bdb-wal4-writer-test.hex /tmp/bdb-wal4-writer-test
/tmp/bdb-wal4-writer-test /absolute/مقاطع_أصلي /absolute/مقاطع_منطق /absolute/بناء_فهرس_برهاني_أصلي /absolute/قراءة_فهرس_دلتا_أصلي /absolute/مقاطع_فحص_بنية /absolute/تدقيق_مقطع_صفحي /absolute/توزيع_دلاء_أصلي /absolute/تدقيق_دلو_صفحي /absolute/كاتب_دلتا_مختوم /absolute/منطق_كاتب_مفهرس /absolute/بناء_فهرس_دلتا_متناثر /tmp/wal4-writer-new /absolute/توزيع_دلتا_أصلي /absolute/فهرس_مصادق_أصلي
```

النتيجة `PASS WAL4 sealed writer cuts 9/7/4, previous pin recovery, exact replay and proof`. يعاد الاختبار السابق `tests/كاتب_دلتا_مختوم.burhan` بأدوات البناء نفسها للتحقق من عدم كسر WAL3.

### قبول استيراد كائنات WAL4

أعد بناء `فهرس_مصادق_أصلي.burhan` واختبار برهان، ثم استعمل مصدر WAL4 مختبريًا مثبتًا وفهرسه وختمه. ينشئ الاختبار مخزن كائنات جديدًا ويقطع استيراده في أربع نقاط، ثم يطابق إعادة الاستيراد والبرهان المرجعي.

```text
/tmp/bdb-test-core < tests/كائنات4.burhan > /tmp/bdb-object-test.hex
/tmp/bdb-test-packer /tmp/bdb-object-test.hex /tmp/bdb-object-test
/tmp/bdb-object-test /absolute/فهرس_مصادق_أصلي /isolated/source /isolated/index /isolated/seal <trusted-full-head-sha256> /absolute/تدقيق_دلو_صفحي /tmp/object-test-new جاهز 1
```

النتيجة `PASS WAL4 object import cuts 1/2/3/4, exact retry and proof`. يختبر آخر وسيطين موضوعًا وجيلًا صالحين في العينة. لا تستعمل الاختبار على مخزن حقيقي. أعد اختبارات كاتب WAL4 وWAL3 السابقة بأداة الختم الجديدة للتحقق من عدم الانحدار.

### قبول كاتب كائنات WAL4

أعد بناء `فهرس_مصادق_أصلي.burhan` والاختبار بالنواة والمغلف، و`منطق_كاتب_مفهرس.burhan` و`تدقيق_مقطع_صفحي.burhan` و`استخرج_طلبات_مقطع4.burhan` بالبذرة. استعمل نسخة جديدة قابلة للتغيير من مصدر WAL4 مختبري وطلبًا صحيحًا يخلق معاملة جديدة. الاختبار ينشئ مخزن كائنات وأب أجيال خاصين، ويقطع الكاتب قبل نشر الجيل وبعده وبعد اسم رأس السجل، ثم يستعيد المرساة من إعادة اشتقاق المقطع ويطابق الإيصال المعاد والتدقيق الكامل.

```text
/tmp/bdb-test-core < tests/كاتب_كائنات4.burhan > /tmp/bdb-compact-writer-test.hex
/tmp/bdb-test-packer /tmp/bdb-compact-writer-test.hex /tmp/bdb-compact-writer-test
/tmp/bdb-compact-writer-test /absolute/فهرس_مصادق_أصلي /isolated/mutable-source /isolated/flat-index /isolated/seal <trusted-full-head-sha256> /absolute/منطق_كاتب_مفهرس /absolute/تدقيق_مقطع_صفحي /absolute/توزيع_دلتا_أصلي /absolute/استخرج_طلبات_مقطع4 /absolute/تدقيق_دلو_صفحي /absolute/new-request.json /tmp/compact-test-new
```

النتيجة `PASS compact WAL4 writer cuts 1/3/8, derived recovery, full audit and exact replay`. لا تستخدم مصدرًا حقيقيًا؛ الاختبار يغير الرأس.

### قبول الشجرة المستمرة المستقلة

```text
/tmp/bdb-test-core < شجرة_مستمرة_أصلي.burhan > /tmp/bdb-radix.hex
/tmp/bdb-test-packer /tmp/bdb-radix.hex /tmp/bdb-radix
/tmp/bdb-test-core < tests/شجرة_مستمرة.burhan > /tmp/bdb-radix-test.hex
/tmp/bdb-test-packer /tmp/bdb-radix-test.hex /tmp/bdb-radix-test
/tmp/bdb-radix-test /tmp/bdb-radix /tmp/radix-test-new
```

النتيجة `PASS persistent radix cuts 1/2/3/4/5, derived recovery, historical root and high key`. الاختبار ينشئ مخزنًا جديدًا خاصًا، ولا يفتح رأس WAL4.

### قبول مرشح الشجرة غير المنشور

```text
/tmp/bdb-test-core < tests/مرشح_شجرة.burhan > /tmp/bdb-radix-candidate-test.hex
/tmp/bdb-test-packer /tmp/bdb-radix-candidate-test.hex /tmp/bdb-radix-candidate-test
/tmp/bdb-radix-candidate-test /tmp/bdb-radix /tmp/radix-candidate-new
```

النتيجة `PASS bulk candidate cuts 1/2/3/4/5/6, unchanged live head and exact retry`. أعد بناء أداة الشجرة من النسخة نفسها أولًا.

### واجهات النقل المحلية

ابنِ عميل `واجهة-RESP2-محلية.burhan` بالنواة الأصلية، ثم مرّر مقبس `resp.sock` والرأس المثبت لعينة 23 حدثًا كما في [دليل RESP2](../docs/واجهة-RESP2-محلية-P3.md). يستخدم الاختبار عشر اتصالات للتحقق من ترتيب الأطر والبرهان والحدود، ويستدعى منفصلًا بالوسيطة الأخيرة `slow` لاختبار مهلة إطار مبتور، أو `mget-budget` لاختبار حصة 256 مفتاحًا في جلستين مستقلتين (مع ميزانية اتصالين)، أو `wrong-uid` داخل ضيف اختبار معزول فقط لرفض نظير مختلف الهوية. توثّق [واجهة HTTP](../docs/واجهة-HTTP-محلية-P3.md) مسار HTTP واختبارات SQL والبرهان المفرد والدفعات. لا تشغّل اختبارات تغيير الأذونات على خدمة فعلية.

لتأهيل بوابة التفويض راجع [دليل التفويض HTTP](../docs/تفويض-HTTP-محلي-P3.md). عميل `تفويض-HTTP-محلي.burhan` يتلقى المقبس والرأس وترميز قدرة وتوقيع صحيحتين لجسم البرهان المحدد للجيل 23 في العينة المصغرة، ويجري سبعة اتصالات مستقلة. وكيل `فهرس-HTTP-مؤخر.burhan` اختباري فقط، يُبنى بجانب ثنائية الفهرس الفعلية باسم `index-actual` في ضيف معزول ليختبر انقضاء التفويض أثناء التنفيذ. يدعم اختبار SQL القديم `SQL-تفويض-WAL8.burhan` الوسيطة النهائية الاختيارية `small` للعينة المصغرة ذات 23 حدثًا دون تغيير نمط 580 السابق. يولّد المختبر مفاتيح مؤقتة خارج المستودع؛ لا تستخدم مفتاح إنتاج.

في [وضع RESP2 الموقّع](../docs/تفويض-RESP2-محلي-P3.md)، يأخذ `تفويض-RESP2-محلي.burhan` المقبس والرأس وقدرة GET السداسية وتوقيعها ثم قدرة MGET السداسية وتوقيعها، مصدرة لإطاري GET proof:23:عربيّ وMGET proof:22:عربيّ proof:23:عربيّ proof:22:عربيّ المعياريين على العينة المصغرة. يجري اتصالين ويختبر رفض تغيير الإطار وإبطال السياق. المفاتيح مؤقتة، تُنشأ داخل مختبر معزول ولا تحفظ في المستودع.

لتأهيل [PostgreSQL الموقّع](../docs/تفويض-PostgreSQL-محلي-P3.md)، استعمل `تفويض-PostgreSQL-محلي.burhan` مع مقبس burhan_signed ورمز اختبار مؤقت (hex الوثيقة ثم نقطة ثم hex التوقيع) لاستعلام COUNT على subject=other في الجيل 23 بالعينة المصغرة؛ ستة اتصالات. يبنى وكيل `SQL-PostgreSQL-مؤخر.burhan` بجانب sql-actual في ضيف معزول لاختبار انقضاء قدرة أثناء التنفيذ الفعلي دون تأخير المدقق نفسه. لا تستخدم مفتاح إنتاج أو وضع TCP.

لاختبار [القدرة المرتبطة للبوابات](../docs/تفويض-بوابات-PostgreSQL-P3.md)، مرّر إلى `تفويض-بوابات-PostgreSQL.burhan` مقبس burhan_signed ورمز Bound للاستعلام الفعلي SELECT event_id FROM proof_events WHERE subject = 'other' AND generation = 23 ORDER BY event_id DESC; على عينة 23 حدثًا؛ أربعة اتصالات. الوسيطة النهائية `expiry` تختبر بوابة معلقة في اتصال واحد وقدرة قصيرة الصلاحية. لا تستخدم مفاتيح إنتاج.

للتحقق من [قدرة قالب PostgreSQL المستقلة](../docs/تفويض-قالب-PostgreSQL-P3.md)، اجمع `تفويض-قالب-PostgreSQL.burhan` إلى ELF ثم شغّل الاختبار بوسائط `/sql /empty-private-lab /ephemeral-private-key /issuer.der pin head audience`. ملفات المفتاح مؤقتة خارج المستودع، والمختبر خاص ومخصص للاختبار. ينشئ الاختبار الواصف الثنائي ويوقعه، ويشترط 29 نتيجة تحقق بلا stdout، دون تشغيل محرك القراءة.

اختبار الجلسة المزدوجة: شغّل `تفويض-بوابات-PostgreSQL.burhan` بمقبس خاص ورمز Bound+Template ثم الوسيطة `dual` لاختبار خمسة اتصالات، أو `reject` لرفض اعتماد بدء واحد قبل AuthenticationOk، أو `expiry` للرفض بعد تعليق البوابة، أو `describe-expiry` مع وكيل SQL المؤخر لرفض الوصف أثناء انتهاء القدرة الثانية. يجب أن يبقى Bound ساريًا في حالتي انقضاء Template. راجع عقد الواصف في [تفويض القالب](../docs/تفويض-قالب-PostgreSQL-P3.md).

اختبار [سياسة الإبطال الموقعة](../docs/سياسة-إبطال-التفويض-P3.md): اجمع `سياسة-إبطال-التفويض.burhan` إلى ELF وشغله بوسائط `/sql /private-lab /ephemeral-private /issuer.der pin head audience /second-ephemeral-private`. يوقع الاختبار الوثائق ويولد قائمة 60 ألف بصمة، ويتحقق من 43 حالة بلا stdout. لا تستخدم مفاتيح إنتاج ولا تفسر نجاح المدقق المستقل كتفعيل للسياسة في الناقل.

اختبار إيصال حالة الإبطال: `حالة-إبطال-التفويض.burhan` بوسائط `/sql /private-lab /ephemeral-private /issuer.der pin head audience`. يفرض 19 حالة ويفحص جميع حقول الإيصال ودلالة رمز الخروج. اختبار الناقل `إبطال-PostgreSQL-محلي.burhan` يحتاج سياسة موقعة أولية وسلسلة تحديثات اختبارية معدة مسبقًا، وكلها داخل دليل محلي خاص. يدعم حالات `reject` و`describe` و`execute` للتأهيل المنفصل. راجع [عقد سياسة الإبطال](../docs/سياسة-إبطال-التفويض-P3.md).
