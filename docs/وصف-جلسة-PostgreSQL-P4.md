# P4 — اكتشاف جلسة PostgreSQL المحلية

يدعم الجسر غير الموقّع (burhan وburhan_typed) استعلامات محددة لوصف الجلسة نفسها. لا تُقرأ بيانات السجل ولا يُصدر برهان عنه؛ لا يدعي هذا المسار وجود نظام إعدادات PostgreSQL عام أو كتالوج علائقي.

| الاستعلام | القيمة |
|---|---|
| SHOW transaction_read_only / SHOW default_transaction_read_only | on |
| SHOW server_version | 17.0 (Burhan read-only)، قيمة توافق البروتوكول |
| SHOW server_encoding / SHOW client_encoding | UTF8 |
| SHOW standard_conforming_strings / SHOW integer_datetimes | on |
| SHOW session_authorization | burhan |
| SHOW is_superuser | off |
| SELECT version() | Burhan-DB (PostgreSQL wire 3.0, read-only) |
| SELECT current_database() | اسم القاعدة الافتراضية المختار |
| SELECT current_user / SELECT session_user | burhan |

يدعم Simple Query وParse/Bind/Describe/Execute بما في ذلك النص والصيغة الثنائية لقيمة text (OID 25). لا يتغير وضع المعاملة أو التفويض؛ تُحتسب الطلبات ضمن ميزانية الجلسة، وتظل حالة المعاملة المجهضة مغلقة أمام القراءة. يقبل المطابقات المعيارية الكاملة فقط، مع تجاهل حالة ASCII ومسافات الفصل والفاصلة المنقوطة الأخيرة الاختيارية. يرفض الأوامر المركبة وتغيير الإعدادات وما لم يُدعَم، بما فيه ادعاء مستوى عزل PostgreSQL غير مثبت. لا تضيف واجهة الجلسة استثناءً للتفويض الموقّع؛ الوضع الموقّع يطلب مطابقة القدرة لجميع الطلبات؛ أضيف لاحقًا [وصف الجلسة الموقّع](وصف-وكتالوج-PostgreSQL-موقع-P4.md) بقدرات صريحة.

## تأهيل العملاء

نجح عميل برهان في طلب الوصف البسيط والممتد بالبوابتين النصية والثنائية، مع رفض تعليمة ثانية وتغيير القراءة. نجح psql 17.12 الفعلي في إرجاع وصف الجلسة، كما تم الاتصال فعليًا باستخدام target_session_attrs=read-only ورفض target_session_attrs=read-write. نجح usql 0.21.4 عبر pgx الحقيقي في اختيار اتصال القراءة وحده وإعادة on. بقي رأس السجل ثابتًا. نتائج مختبرية محلية.

أثبت انحدار التفويض أن قدرة عدّ موقّعة لا تسمح باستعلام SHOW مختلف؛ وفي مرحلة التأهيل الأصلية رُفض الوصف الموقّع حتى مع القدرة المخصصة؛ لا توجد قفزة عبر البوابة غير الموقّعة. بقيت القراءة الموقّعة الأصلية والإبطال أثناء التنفيذ صحيحة. نجحت 15 معاملة pgbench للقراءة عبر الصيغ الثلاث دون إخفاق. [سجل التأهيل وبصمات التنفيذ](../bench/results/wal8-pg-session-introspection-qualification.json).
