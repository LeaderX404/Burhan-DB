# أدوات التحقق الأصلية

يتحقق `تحقق` من توقيع ادعاء واحد أو سلسلة نقاط تحقق L2. تنفّذ برهان اختيار البايتات والتحقق البنيوي وربط السلسلة، وتستدعي الأداة OpenSSL المثبّت في `/usr/bin/openssl` للتحقق من Ed25519 وحساب SHA-256. لا يستدعي المسار Python أو Shell. معرّف الدفتر والمفتاح العام والرأس المرجعي مدخلات موثوقة من خارج العبوة؛ لا تستخرجها من العبوة نفسها.

من جذر المستودع، ابنِ مترجم نواة الاختبار والمغلّف كما في [دليل الاختبارات](../tests/README.md)، ثم:

```text
/tmp/bdb-test-core < tools/تحقق.burhan > /tmp/bdb-verify.hex
/tmp/bdb-test-packer /tmp/bdb-verify.hex /tmp/bdb-verify
/absolute/path/to/seed1 توثيق.burhan -o /tmp/bdb-attest
```

```text
/tmp/bdb-verify claim /tmp/bdb-attest /trusted/warehouse.pem orders warehouse 2 /path/orders.bdb /path/event-2.sig
/tmp/bdb-verify chain /tmp/bdb-attest /trusted/issuer.pem orders PINNED_HEAD_HEX /path/1 /path/2
```

- `claim` دون ملف التوقيع يطبع البيان للتوقيع الخارجي، لا إيصالًا موثّقًا.
- `chain` يقبل `-` مكان الرأس لقراءة سلسلة لا يُشترط فيها رأس مثبّت. لا تستخدم هذا الخيار لاكتشاف التراجع أو للتحقق من الحداثة.
- الأداة تستخدم ملفات عمل خاصة وتتحقق من البايتات نفسها. ترفض الروابط الرمزية النهائية والملفات غير العادية وأحجام المدخلات الزائدة. لا تقرأ مفتاحًا خاصًا في مسار التحقق.
- مرجع `l2_verify.py` لا يزال مطلوبًا لأدوات النسخ والمزامنة القديمة؛ لا حاجة إليه للأمرين أعلاه.
