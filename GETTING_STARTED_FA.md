# راهنمای شروع ASTRA WORKFLOW — نرم‌افزار ۱.۲.۱

**نسخهٔ بستهٔ مرجع ChatGPT Project:** ۱.۳.۱  
**تاریخ بازبینی مستند:** ۲۰۲۶-۱۲-۲۰

این راهنما دو مسیر مستقل را توضیح می‌دهد: استفاده از دستورالعمل‌ها و فایل‌های مرجع در ChatGPT Project، و اجرای واقعی ابزارهای Python در یک محیط جداگانه. مسیر اول برای کار با دستیار لازم نیست به سرویس میزبانی‌شده یا اتصال مستقیم MCP متصل باشد.

## ۱. پیش‌نیازهای اجرای محلی

- Python نسخهٔ ۳.۱۱ یا بالاتر.
- دریافت مخزن ASTRA.
- هیچ بستهٔ شخص ثالثی لازم نیست؛ ابزارهای Python از کتابخانهٔ استاندارد استفاده می‌کنند.

اگر فقط می‌خواهی از پروتکل‌ها در ChatGPT Project استفاده کنی، نصب Python و اجرای دستورات این بخش لازم نیست.

## ۲. دریافت و بررسی کد

در محیطی که Python و Git در دسترس است:

```bash
git clone https://github.com/AslaniArtemis9/-ASTRA-WORKFLOW.git
cd -ASTRA-WORKFLOW
python --version
python -m unittest discover -s TESTS -v
python TOOLS/doctor_cli.py
```

برای اجرای Doctor روی یک فضای کاری از قبل ایجادشده:

```bash
python TOOLS/doctor_cli.py --workspace ./astra_workspace
```

موفقیت GitHub Actions فقط آزمون‌های تعریف‌شده در محیط CI را تأیید می‌کند؛ جای اجرای محلی یا بررسی محیط کاربر را نمی‌گیرد.

## ۳. اجرای گردش‌کار یکپارچه

ابتدا ساختار manifest را بررسی کن:

```bash
python TOOLS/workflow_cli.py validate --manifest EXAMPLES/workflow.example.json
```

سپس نمونهٔ چهارموتوره را اجرا کن:

```bash
python TOOLS/workflow_cli.py run --manifest EXAMPLES/workflow.example.json --report workflow-run.json
```

نمونه، workspace را در `EXAMPLES/astra_workspace` می‌سازد. چون شناسه‌های نمونه ثابت‌اند، برای اجرای دوباره از workspace تازه استفاده کن یا دادهٔ نمونه را پس از تهیهٔ پشتیبان پاک کن.

این گردش‌کار نمونه، داده‌های ساختگی دارد و اجرای موفق آن صحت علمی یا کاربرد واقعی تصمیم‌ها را اثبات نمی‌کند.

## ۴. دروازهٔ کیفیت مستقل

پس از اجرای نمونه، گزارش واقعی تولیدشده را به Quality Gate بده. برای نمونهٔ موجود در ریشهٔ مخزن:

```bash
python TOOLS/quality_cli.py --input EXAMPLES/workflow-run.json --output quality-report.md --json-output quality-result.json --require-engine research --require-engine reasoning --require-engine engineering --require-engine memory
```

- **PASS:** کنترل‌های فرایندی پیکربندی‌شده عبور کرده‌اند.
- **WARN:** هشدارهای غیرمسدودکننده وجود دارند.
- **FAIL:** نقص مهم یا بحرانی شناسایی شده است.

PASS به‌تنهایی صحت علمی، کیفیت واقعی کد یا مناسب‌بودن یک تصمیم در جهان واقعی را اثبات نمی‌کند.

## ۵. حافظهٔ مرکزی و پشتیبان‌گیری

حافظهٔ مرکزی ASTRA یک پایگاه‌دادهٔ SQLite محلی است. برای نمونه:

```bash
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory init
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory backup --output ./astra-memory-backup.sqlite3
```

برای بازیابی به یک workspace جدید:

```bash
python TOOLS/memory_cli.py --workspace ./restored-memory restore --input ./astra-memory-backup.sqlite3
python TOOLS/memory_cli.py --workspace ./restored-memory validate
```

جایگزینی پایگاه‌دادهٔ موجود نیازمند گزینهٔ صریح `--overwrite` است. پیش از بازیابی، از فایل فعلی پشتیبان بگیر و مطمئن شو برنامه‌ای هم‌زمان روی پایگاه‌داده نمی‌نویسد.

این SQLite مستقل از حافظهٔ حساب ChatGPT است و مکالمات Project را خودکار دریافت نمی‌کند.

## ۶. استفاده از ASTRA در ChatGPT Project — مسیر اصلی

برای استفاده از ASTRA به‌عنوان چارچوب دستورالعمل و روش کار:

1. یک ChatGPT Project برای ASTRA ایجاد کن.
2. متن فایل ریشهٔ مخزن `ASTRA_PROJECT_INSTRUCTIONS_FA.md` را در بخش Project Instructions قرار بده.
3. این چهار فایل را از پوشهٔ `CHATGPT_PROJECT` در Sources بارگذاری کن و فایل دستورالعمل ریشه را جداگانه در Project Instructions قرار بده:
   - `ASTRA_PROJECT_HANDBOOK_FA.md`
   - `ASTRA_CAPABILITY_REGISTER_FA.md`
   - `ASTRA_REFERENCE_GOVERNANCE_FA.md`
   - `ASTRA_SESSION_HANDOFF_TEMPLATE_FA.md`
4. در نتیجه پنج فایل مرجع/دستورالعمل اجباری در Project خواهی داشت: یک Project Instruction و چهار فایل Sources.
5. در شروع کار، از دستیار بخواه نسخهٔ بسته، فایل‌های مرجع قابل‌دسترسی و محدودیت‌های اجرایی را اعلام کند.
6. در پایان هر فعالیت مهم، handoff تولید کن و در صورت تغییر اسناد رسمی، فایل‌های Project را دستی به‌روزرسانی کن.

**مرز فنی:** این روش از فایل‌ها برای ارائهٔ زمینه و دستورالعمل به دستیار استفاده می‌کند. فایل‌های Project به‌تنهایی کد Python را اجرا نمی‌کنند، به SQLite محلی دسترسی ندارند و مکالمات را با حافظهٔ مرکزی ASTRA همگام نمی‌کنند. برای همین مسیرِ استفاده از Project، اتصال مستقیم ChatGPT، سرویس عمومی یا MCP لازم نیست.

اگر اجرای واقعی موتورهای Python لازم باشد، باید آن‌ها را جداگانه در محیطی که Python در دسترس دارد اجرا کرد. آداپتر HTTP/MCP موجود در مخزن یک گزینهٔ مهندسی مستقل است؛ وجود کد آن به معنی استقرار آنلاین یا اتصال فعال نیست.

## ۷. نسخه و اعتبارسنجی بستهٔ مرجع

نسخه‌ها مستقل‌اند:

- نسخهٔ نرم‌افزار در فایل ریشهٔ `VERSION` نگهداری می‌شود: **۱.۲.۱**.
- نسخهٔ فایل‌های مرجع Project در `CHATGPT_PROJECT/PROJECT_REFERENCE_MANIFEST.json` نگهداری می‌شود: **۱.۳.۱**.

برای بررسی ساختار بسته در مخزن:

```bash
python TOOLS/project_pack_doctor.py
python TOOLS/project_pack_consistency.py
```

این ابزارها فایل‌های موجود در مخزن را بررسی می‌کنند؛ نمی‌توانند محتوای فایل‌های بارگذاری‌شده در Project را مستقیماً بخوانند یا تطابق آن‌ها را تضمین کنند.

## ۸. حریم خصوصی و امنیت

مخزن عمومی است؛ تمام فایل‌هایی که commit شوند ممکن است عمومی باشند. رمزها، توکن‌ها، کلیدهای API، داده‌های شناسایی‌کننده، فایل‌های SQLite و اسناد محرمانه را در مخزن قرار نده. فایل‌های workspace و پایگاه‌داده را خارج از Git نگهداری کن.
