# تجديد شهادة SSL تلقائياً لمتجر AppMaster

الشهادة: `i.appmaster.app` (Let's Encrypt، 90 يوماً). يجدّدها GitHub Actions تلقائياً قبل الانتهاء بـ 45 يوماً،
وينشرها كملف `pack.json` على `https://cert.appmaster.app/pack.json`، والتطبيق يحمّلها بنفسه مرة يومياً.

## الخطوات (مرة واحدة فقط)

### 1) Cloudflare ← DNS لدومين appmaster.app (كلاهما DNS only، السحابة رمادية)
| Type  | Name   | Content                    |
|-------|--------|----------------------------|
| A     | `i`    | `127.0.0.1`                |
| CNAME | `cert` | `اسم_حسابك_في_GitHub.github.io` |

> إذا كان للدومين سجل CAA فأضف `0 issue "letsencrypt.org"`.

### 2) Cloudflare ← API Token
My Profile ← API Tokens ← Create Token ← قالب **Edit zone DNS** ← Zone Resources: `appmaster.app` ← انسخ التوكن.

### 3) GitHub ← مستودع جديد عام (Public) باسم `appmaster-cert`
- ارفع محتويات هذا الـ zip في جذر المستودع (مع مجلد `.github`).
- Settings ← Secrets and variables ← Actions ← New repository secret:
  - `CLOUDFLARE_API_TOKEN` = التوكن من الخطوة 2
  - `LE_EMAIL` = بريدك (اختياري، لإشعارات Let's Encrypt)
- Settings ← Actions ← General ← Workflow permissions ← **Read and write permissions**.
- Settings ← Pages ← Source: **Deploy from a branch** ← `main` / `(root)` ← Custom domain: `cert.appmaster.app` ← فعّل **Enforce HTTPS**.

### 4) أول تشغيل
Actions ← **Renew SSL certificate** ← Run workflow (فعّل `force`). بعد دقيقتين افتح:
`https://cert.appmaster.app/pack.json` — يجب أن يظهر الملف.

### 5) المتجر
استخدم ملفات `AppMaster-changes-v32.zip` وابنِ الـ IPA كالمعتاد. من الآن كل بناء يأخذ شهادة جديدة،
والتطبيق يحدّثها يومياً دون إعادة بناء.

## ملاحظات
- لا يوجد تدخل يدوي بعد الخطوة 4. لو فشل التجديد يصلك إيميل من GitHub (Actions failed).
- مفتاح الشهادة علني (مثل backloop.dev) لأنه داخل التطبيق أصلاً؛ لا تستخدم `i.appmaster.app` لأي شيء آخر.
- لا تحذف المستودع ولا سجلات DNS أعلاه، وإلا يتوقف التجديد.
