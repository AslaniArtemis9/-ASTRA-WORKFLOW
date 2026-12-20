# بستهٔ مرجع ASTRA برای ChatGPT Project

**نسخهٔ بستهٔ جاری در مخزن:** 1.2.0 (۲۰۲۶-۱۲-۲۰)

این پوشه مجموعه‌ای از منابع متنی برای استفاده از ASTRA در ChatGPT Project است.

## فایل‌های مرجع

1. `ASTRA_PROJECT_HANDBOOK_FA.md` — مرجع اصلی معماری، چرخهٔ کار، شواهد، تصمیم‌گیری، حافظه و امنیت.
2. `ASTRA_CAPABILITY_REGISTER_FA.md` — وضعیت قابلیت‌های پیاده‌سازی‌شده، نیازهای اجرا و محدودیت‌ها.
3. `ASTRA_REFERENCE_GOVERNANCE_FA.md` — حاکمیت نسخه، تغییر، اعتبارسنجی و بارگذاری بسته.
4. `ASTRA_SESSION_HANDOFF_TEMPLATE_FA.md` — قالب ثبت وضعیت و انتقال کار میان نشست‌ها.
5. `PROJECT_REFERENCE_MANIFEST.json` — فهرست ماشینی فایل‌های اجباری و نسخهٔ بسته؛ برای اعتبارسنجی مخزن.

دستورالعمل کوتاه Project در ریشهٔ مخزن قرار دارد: `ASTRA_PROJECT_INSTRUCTIONS_FA.md`.

## ترتیب پیشنهادی بارگذاری در Project

1. ابتدا `ASTRA_PROJECT_HANDBOOK_FA.md` را در Sources بارگذاری کن.
2. سپس `ASTRA_CAPABILITY_REGISTER_FA.md` را بارگذاری کن.
3. بعد `ASTRA_REFERENCE_GOVERNANCE_FA.md` را بارگذاری کن.
4. در پایان `ASTRA_SESSION_HANDOFF_TEMPLATE_FA.md` را بارگذاری کن.
5. فایل `ASTRA_PROJECT_INSTRUCTIONS_FA.md` را در Project Instructions قرار بده یا متن آن را در دستورالعمل‌های پروژه وارد کن.

Manifest برای کنترل نسخه در مخزن است و بارگذاری آن در Project اجباری نیست.

## متن پیشنهادی Project Instructions

«فایل ASTRA_PROJECT_INSTRUCTIONS_FA.md و بستهٔ مرجع ASTRA در Sources را مبنای کار قرار بده. برای معماری و چرخهٔ کار از ASTRA_PROJECT_HANDBOOK_FA.md، برای تعیین مرز قابلیت‌ها از ASTRA_CAPABILITY_REGISTER_FA.md، برای نسخه‌گذاری از ASTRA_REFERENCE_GOVERNANCE_FA.md و برای ثبت پایان نشست از ASTRA_SESSION_HANDOFF_TEMPLATE_FA.md استفاده کن. هرگز اجرای واقعی، اتصال، آزمون یا ذخیره‌سازی را بدون شاهد ادعا نکن. فایل‌های مرجع دستورالعمل‌اند و به‌تنهایی موتورهای Python یا SQLite را اجرا نمی‌کنند.»

## اعتبارسنجی

در ریشهٔ مخزن اجرا کن:

```bash
python TOOLS/project_pack_doctor.py
```

این ابزار فایل‌های موجود در مخزن را بررسی می‌کند؛ نمی‌تواند محتوای فایل‌های بارگذاری‌شده در Project را مستقیماً بسنجد.

## توجه

این بسته شامل مستندات و قراردادهای کاری است؛ کد اجرایی ASTRA همچنان در پوشه‌های اصلی مخزن قرار دارد و برای اجرا به محیط Python یا سرویس میزبان نیاز دارد.


## به‌روزرسانی Project موجود به بستهٔ 1.2.0

اگر نسخهٔ قبلی بسته را در ChatGPT Project بارگذاری کرده‌ای، پس از انتشار نسخهٔ 1.2.0 این سه فایل را در Sources با نسخهٔ جدید جایگزین کن:

1. `ASTRA_PROJECT_HANDBOOK_FA.md`
2. `ASTRA_CAPABILITY_REGISTER_FA.md`
3. `ASTRA_REFERENCE_GOVERNANCE_FA.md`

فایل `ASTRA_PROJECT_INSTRUCTIONS_FA.md` در این تغییر عوض نشده است؛ بنابراین نیازی به جایگزینی متن Project Instructions نیست. فایل handoff نیز تغییر نکرده است. فایل manifest برای کنترل مخزن است و بارگذاری آن در Project اجباری نیست.

بارگذاری یا جایگزینی باید دستی انجام شود؛ مخزن نمی‌تواند فایل‌های داخل Project را خودکار همگام کند.
