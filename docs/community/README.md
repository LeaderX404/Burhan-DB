# Community and reproducible proof explorer | المجتمع ومختبر البرهان

- [مختبر البرهان](../playground/index.html): سبعة أجوبة أصلية قابلة للمشاركة بواسطة `#case=1` إلى `#case=7`. الواجهة تعرض بيانات ثابتة موثقة؛ لا تنفذ استعلامات عامة أو محركًا حيًا داخل المتصفح.
- [البصمات](../playground/SHA256SUMS) و[إيصال التأهيل](../playground/receipt.json): التزام المصدر، بصمة البذرة، بصمات المدخلات والناتج ومصادر البناء.
- [بطاقة المشاركة](../media/social-preview.png) (1280×640): صالحة لإعداد Social preview في GitHub، وتستخدمها صفحة المختبر في Open Graph. رفعها إلى إعدادات المستودع يحتاج صلاحية الإدارة.
- شارة اختيارية للمشروعات التي تستخدم قاعدة البرهان بالفعل (بعد نشر موقع Pages):

```markdown
[![Powered by Burhan-DB](https://leaderx404.github.io/Burhan-DB/media/powered-by-burhan-db.svg)](https://github.com/LeaderX404/Burhan-DB)
```

## إعادة إنتاج الأجوبة على Linux x86-64

احفظ [requests.json](../playground/requests.json) و[results.json](../playground/results.json) خارج نسخة المصدر، ثم استخدم نسخة منفصلة من المستودع عند الالتزام `1f1469c4d4545bc3bdbde01638fdc3775b8674d7`. نزّل بذرة Linux x86-64 من [التزام اللغة المثبت](https://github.com/LeaderX404/Burhan/tree/cdadecf1bc124ecdddf6f28470899af624535706/لينكس/إكس86_64)، وطابق بصمتها قبل التنفيذ.

```sh
seed=/absolute/path/to/بذرة1
requests=/absolute/path/to/requests.json
expected=/absolute/path/to/results.json
printf '%s  %s\n' 16d627c60867ff7ec81e03c5dedc99fb6000cf25a22d0ee1bfc8cb3b3978dcae "$seed" | sha256sum -c -
chmod +x "$seed"
work="$(mktemp -d)"
"$seed" ادعاءات.برهان -o "$work/claims"
"$work/claims" اكتب "$work/sample.bdb"
"$work/claims" اقرأ "$work/sample.bdb"
"$work/claims" دفعة "$work/sample.bdb" "$requests" > "$work/results.json"
cmp "$expected" "$work/results.json"
sha256sum "$work/results.json"
```

بصمة الناتج المتوقعة: `b86e21178cf1660105a12aaeafd5374aa833cd666ac21767f92f5d22ec6d56ac`. تكرار إنشاء العينة والاستعلام أعاد نفس بايتات العينة والناتج محليًا. بصمة الملف التنفيذي في الإيصال قياس لهذه البيئة، لا ضمان للتطابق على كل بيئة.

## النشر

المسار المقترح لـ Pages هو `/docs`، والرابط بعد النشر: https://leaderx404.github.io/Burhan-DB/playground/ . لا يُفترض أن الموقع منشور قبل التحقق الفعلي. لا تتضمن المرحلة إرسالًا تلقائيًا إلى الشبكات أو خدمة مدفوعة. مولد إعلان الإصدار يكتفي بإنشاء مسودة عربية/إنجليزية من حدث إصدار منشور؛ تفعيل سير العمل اختياري بواسطة متغير المستودع `BURHAN_DB_ANNOUNCEMENT_DRAFTS=enabled`. افحص المسودة قبل مشاركتها. لا تُرسل طلبات إلى قوائم Awesome قبل التحقق من عنوان النشر ومعايير القائمة.
