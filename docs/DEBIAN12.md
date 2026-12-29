# StoryStudio على Debian 12 مع Astra 6.3 Max

يستخدم A01 حساب ChatGPT نفسه الذي سجّل الدخول في Codex CLI على الخادم. يتوقف عند غياب `gpt-6.3-astra` بجهد `max` أو الإبلاغ عن تبديل النموذج. لا يتطلب مفتاح API أو نموذجًا مثبتًا على الخادم. تختلف إتاحة النماذج حسب الحساب وبيئة التشغيل.

## تحديث نسخة Git

استخدم حسابًا عاديًا يستطيع الكتابة في المشروع. غيّر مسار المجلد حسب موقعه. أوقف التشغيل اليدوي السابق بالضغط على Ctrl+C. إذا كنت تشغّل خدمة المستخدم القديمة فأوقفها أولًا بأمر `systemctl --user stop storystudio-producer.service`. لا تشغّل الخدمتين معًا على مجلد واحد.

```bash
cd ~/StoryStudio
git status --short
git remote get-url origin
git fetch origin refs/heads/develop:refs/remotes/origin/develop
git switch develop
git merge --ff-only origin/develop
git log -1 --oneline
python3 -V
```

توقّع اسم المستودع so7ob/StoryStudio. إذا لم يوجد الفرع المحلي، استخدم `git switch -c develop --track origin/develop`. إذا ظهرت تغييرات محلية، احفظها في فرع خاص قبل المتابعة أو استخدم استنساخًا جديدًا. لا تمسح مجلد `work/`. يحافظ التحديث السريع على الالتزامات المحلية ويتوقف عند تفرّع السجل. إذا كانت النسخة الأولى مفكوكة من ZIP أو لا تحوي Git، استخدم مجلدًا جديدًا.

```bash
git clone --branch develop https://github.com/so7ob/StoryStudio.git ~/StoryStudio-Astra
cd ~/StoryStudio-Astra
```

يلزم Python 3.11 أو أحدث. لا يحتاج A01 وحده إلى حزم pip إضافية. يختار المشغّل بيئة `.venv` إن وُجدت. يمكن تشغيل `python3 -m producer --port 8770 --no-open` ببايثون النظام عند تعارض إصدار البيئة. تحتاج معاينة عدد الكلمات في PDF النصي إلى poppler-utils فقط عند استخدام هذه الوظيفة.

## إعداد حساب التشغيل

```bash
command -v codex
codex --version
codex login status
```

إذا غاب الأمر فراجع [التثبيت الرسمي](https://developers.openai.com/codex/cli/). عند الحاجة لتسجيل دخول ChatGPT من خادم بلا متصفح، نفّذ الأمر ثم أكمل الخطوات في متصفحك. لا تشارك رمز الجهاز أو ملف الدخول. إذا كان الحساب لا يسمح بدخول الأجهزة فاتبع [خيارات الدخول الرسمية](https://developers.openai.com/codex/auth/).

```bash
codex login --device-auth
```

## ثلاث درجات من التحقق

1. يفحص الأمر الأول قائمة النماذج وجلسة مؤقتة مع تأكيد المزود والنموذج والجهد من Codex. تعني `PREFLIGHT_ONLY` أن البرنامج لم يرسل نص قصة بعد.
2. ينفّذ الأمر الثاني اختبارًا حيًا معزولًا عبر مدير A01 نفسه. يستهلك من حدود حساب ChatGPT. تُرسل قصة اختبار قصيرة من الكود في طلب قراءة وطلب إخراج. لا تُرسل قصصك المحفوظة ولا تُكتب خطة الاختبار في أرشيفك. لا تشغّله بالتزامن مع قصة أخرى. لا يظهر `PASS_LIVE` إلا بعد اكتمال الاستجابات من الجلسة ذاتها والتحقق من المعرّفات وتغطية اللوحات. هذا اختبار للنقل والتنفيذ، وتبقى جودة المعالجة قرارًا تحريريًا.
3. بعد إكمال قصة جديدة من الصفحة افحص أحدث ملف خطة في مجلد العمل بالأمر الثالث الوارد أدناه. يشير `PASS_SAVED` إلى مطابقة السجل المحفوظ. قارن `plan_id` و`updated` و`thread_id` مع القصة المطلوبة. لا يُستدعى النموذج مجددًا.

```bash
sh ./Start-Astra.sh --check-astra
sh ./Start-Astra.sh --check-astra-live
```

في الناتج ابحث عن `model = gpt-6.3-astra` و`reasoning_effort = max` و`rerouted = false`. لكل عنصر في `calls` معرّف `turn_id` مختلف وحالة `completed`. تظهر إحصاءات الاستخدام عند إبلاغ Codex عنها. لا تدل القيمة null على انعدام الاستهلاك. يُحفظ في الخطة سجل مدخلات ومخرجات ببصماتها. مصدر الإثبات هو [بروتوكول Codex](https://developers.openai.com/codex/app-server/) الذي يعلن إعدادات الجلسة وأحداث الإتمام والتحويل. السجل المحلي قابل للفحص ولا يقدّم تصديقًا مستقلًا من مزود النموذج على أوزانه.

عند `BLOCKED` أو رمز خروج 2 راجع السبب قبل المتابعة. تحقّق من حساب التشغيل ونسخة Codex ومسار PATH وقابلية الكتابة في مجلد الحساب والاتصال. لا تغيّر الاسم إلى نموذج آخر. يعرض خيار المساعدة جميع الأوامر عبر `sh ./Start-Astra.sh --help`.

## فتح الصفحة

```bash
sh ./Start-Astra.sh
```

من جهازك الشخصي افتح طرفية أخرى. استبدل USER وSERVER باسم المستخدم وعنوان الخادم. اترك النفق مفتوحًا وافتح [الصفحة المحلية](http://127.0.0.1:8770/) بنفس العنوان الرقمي.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8770:127.0.0.1:8770 USER@SERVER
```

تستطيع مراجعة «معالجات Astra المحفوظة» دون اتصال بالنموذج. تعرض أربع معالجات و97 لوحة ولا تكتب في سجل التشغيل. لاختبار قصة فعلية افتح «مختبر القصص»، اختر إحدى قصص باب الدكان ثم اضغط «استخدام المثال» و«اختبر المعالجة». راجع «سجل النموذج لهذه النسخة» بعد اكتمالها. من مجلد المشروع نفسه في جلسة ثانية نفّذ

```bash
sh ./Start-Astra.sh --verify-astra-last
```

لا يحتاج النفق إلى فتح المنفذ على الإنترنت. إذا واجهت 403 فتحقق من العنوان الرقمي والمنفذ في طرفي النفق. يبقى `sh ./start-producer.sh` متاحًا على المنفذ السابق 8769، ويشغّل مسار Astra نفسه. عند استخدامه غيّر المنفذ في الطرفين والمتصفح.

## تشغيل مستمر اختياري

يفترض ملف الخدمة أن المجلد هو `%h/StoryStudio`. عند اختلافه غيّر قيمة WorkingDirectory باستخدام `systemctl --user edit storystudio-producer.service`. اجعل PATH الخاص بالخدمة يتضمن مجلد `codex` الذي يعرضه `command -v codex`. لا تضع أي رمز دخول في ملف الخدمة.

```bash
mkdir -p ~/.config/systemd/user
install -m 0644 deploy/storystudio-producer.service ~/.config/systemd/user/storystudio-producer.service
systemctl --user daemon-reload
systemctl --user enable storystudio-producer.service
systemctl --user restart storystudio-producer.service
systemctl --user status storystudio-producer.service --no-pager
```

احفظ تخصيصاتك السابقة قبل نسخ ملف الخدمة. يبدأ الملف المرفق على 8770. للتحقق من السجل نفّذ `journalctl --user -u storystudio-producer.service -n 30 --no-pager`. لبقاء خدمات المستخدم بعد انتهاء جلسة SSH يمكن لمسؤول الخادم تفعيل `sudo loginctl enable-linger USER` حسب سياسة الخادم.

## حدود التشغيل

يُرسل نص الخيال الكامل والهدف وقيود الإخراج والملاحظات إلى حساب ChatGPT عند تشغيل القصة. احتفظ بالأسرار خارج حقولها. تتوقف القصص الدينية والوثائقية عند حد التوثيق. لا يفوّض A01 أي وكيل تالٍ ولا يمنح اعتمادًا تلقائيًا. تُخزّن النسخ وبياناتك الخاصة في `work/` خارج Git. عند تشغيل نسخة أحدث استخدم إعادة التخطيط إذا أردت نتيجة جديدة. لا يُنسب تشغيل سابق إلى Astra بأثر رجعي.
