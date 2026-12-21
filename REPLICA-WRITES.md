# الكتابة والقراءة من خلال نصاب etcd

يقود مسار etcd برنامج `أحدث_نسخة.burhan` ومشغّل `tools/تحقق.burhan`. يتحققان من السلسلة بواسطة توثيق برهان وOpenSSL، ثم يتصل المشغّل بـetcd عبر curl. لا يتطلب المسار Python، ولا يدمج خادم إجماع داخل Burhan-DB.

الكاتب ينسخ نقاط التحقق إلى مساحة خاصة أولًا، ويثبت الرأس وتوقيعات الملفات نفسها قبل إرسال أي طلب كتابة. تُنشر الأجسام المجزأة بوصفها غير قابلة للاستبدال (256 KiB للجزء، 4 MiB للقطة)؛ ولا تغيّر قراءة رأس الدفتر إلا معاملة شرطية تقارن مراجعة etcd. تعني `head conflict` عدم قبول اقتراح الرأس، ولا تُردّ `committed` بعد فقدان النصاب أو الاتصال. ترحيل رأس قديم يخزن اللقطة كاملة يتم بإعادة إرسال السلسلة الموقّعة بالترتيب.

القارئ يبدأ بطلب خطّي إلى etcd (`serializable=false`) ثم يثبّت الرأس المعاد ويعيد تركيب السلسلة ويتحقق من التوقيعات والتاريخ وعدد الأحداث. غياب الرأس (`empty`) واحتمال فقدان النصاب (`quorum_unavailable`، خروج 2) و«مجهول» في جواب ادعاء حالات مختلفة. لا تعني القراءة أن الرأس لم يتغير بعد بداية الطلب. قد تظل أجزاء يتيمة بعد خسارة المقارنة الشرطية؛ لا يُشار إليها في الرأس.

## التشغيل

[تعليمات بناء الموثّق](tools/README.md). من جذر المستودع:

```text
/absolute/path/to/seed1 أحدث_نسخة.burhan -o /tmp/bdb-replica
/tmp/bdb-verify latest /tmp/bdb-replica /tmp/bdb-attest /trusted/publisher.pem orders دفع 127.0.0.1 2379
/tmp/bdb-verify commit /tmp/bdb-replica /tmp/bdb-attest /trusted/publisher.pem orders PINNED_HEAD 127.0.0.1 2379 plain /path/1 /path/2
```

الاتصال الصريح غير المشفّر محصور في `127.0.0.1`. للاتصال المشفّر استخدم اسم DNS أو IPv4 المطابق لشهادة الخادم. يلزم توفير الملفات الثلاثة معًا بمسارات مطلقة؛ لا تُرسل مفاتيح TLS إلى برنامج منطق النسخ:

```text
/tmp/bdb-verify latest /tmp/bdb-replica /tmp/bdb-attest /trusted/publisher.pem orders دفع etcd.example 2379 /trusted/ca.pem /trusted/client.pem /trusted/client.key
/tmp/bdb-verify commit /tmp/bdb-replica /tmp/bdb-attest /trusted/publisher.pem orders PINNED_HEAD etcd.example 2379 tls /trusted/ca.pem /trusted/client.pem /trusted/client.key /path/1 /path/2
```

يُرفض الاتصال إذا لم تتطابق شهادة الخادم مع المضيف أو تعذّرت المصادقة. لا يُستعمل وكيل ولا يُسمح بإعادة التوجيه. في حالة خروج 2 أثناء الكتابة، راجع الرأس بقراءة خطّية بعد عودة النصاب قبل أن تقرر إعادة الطلب.

## اختبار فعلي

بعد بناء [مشغّل الاختبار](tests/README.md) والملفات أعلاه:

```text
/tmp/bdb-test /absolute/path/to/seed1 /tmp/bdb-etcd-test عنقود /tmp/bdb-verify /tmp/bdb-replica /absolute/path/to/etcd tls
```

يبدأ الاختبار ثلاث عقد loopback بشهادات مؤقتة، ويتحقق من رفض اتصال بلا شهادة عميل، ومن أن كاتبًا واحدًا فقط يفوز، ومن رفض القراءة والكتابة على عضو منفرد، ثم استعادة النصاب وقراءة لقطة موقعة تتجاوز 512 KiB.
