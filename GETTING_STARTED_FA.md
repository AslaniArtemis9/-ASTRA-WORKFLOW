# راهنمای شروع سریع ASTRA WORKFLOW — نسخهٔ ۱.۰

## ۱. پیش‌نیازها

- Python نسخهٔ ۳.۱۱ یا بالاتر.
- دریافت مخزن ASTRA.
- هیچ بستهٔ شخص ثالثی لازم نیست؛ ابزارها از کتابخانهٔ استاندارد Python استفاده می‌کنند.

## ۲. دریافت و بررسی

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

## ۴. دروازهٔ کیفیت مستقل

```bash
python TOOLS/quality_cli.py --input EXAMPLES/workflow-run.json --output quality-report.md --json-output quality-result.json --require-engine research --require-engine reasoning --require-engine engineering --require-engine memory
```

- PASS: کنترل‌های فرایندی پیکربندی‌شده عبور کرده‌اند.
- WARN: هشدارهای غیرمسدودکننده وجود دارند.
- FAIL: نقص مهم یا بحرانی وجود دارد.

این بررسی، صحت علمی یا عملی خروجی را اثبات نمی‌کند.

## ۵. حافظهٔ مرکزی و پشتیبان‌گیری

```bash
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory init
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory backup --output ./astra-memory-backup.sqlite3
```

برای بازیابی به یک workspace جدید:
```bash
python TOOLS/memory_cli.py --workspace ./restored-memory restore --input ./astra-memory-backup.sqlite3
python TOOLS/memory_cli.py --workspace ./restored-memory validate
```

جایگزینی پایگاه‌دادهٔ موجود نیازمند گزینهٔ صریح `--overwrite` است. پیش از بازیابی، فایل فعلی را پشتیبان بگیر و مطمئن شو هیچ برنامه‌ای هم‌زمان در حال نوشتن روی پایگاه‌داده نیست.

## ۶. استفاده از ASTRA در ChatGPT

برای استفاده از پروتکل‌ها در ChatGPT:
1. یک Project به نام ASTRA WORKFLOW ایجاد کن.
2. دستورالعمل‌های موجود در `ASTRA_PROJECT_INSTRUCTIONS_FA.md` را در Project instructions قرار بده.
3. فایل‌های مرجع مانند README، پروتکل عملیاتی، پروتکل موتورهای پژوهش/استدلال/مهندسی/حافظه و کیفیت را به Sources اضافه کن.
4. هنگام کار، از پروژه بخواه از چرخه و استانداردهای ASTRA پیروی کند.

**مرز فنی مهم:** دستورالعمل و فایل‌های Project فقط زمینه و روش کار را به ChatGPT می‌دهند. آن‌ها به‌تنهایی کد Python را اجرا نمی‌کنند و به مدل یا وزن‌های آن متصل نمی‌شوند. اجرای موتورهای ASTRA نیازمند محیط Python جداگانه است. اجرای خودکار از داخل ChatGPT به یک سرویس HTTPS میزبانی‌شده و اتصال ابزار/API مناسب نیاز دارد؛ این مخزن در وضعیت فعلی چنین سرویس میزبانی‌شده‌ای ارائه نمی‌دهد.

## ۷. حریم خصوصی

مخزن عمومی است؛ تمام فایل‌هایی که در آن commit شوند ممکن است عمومی باشند. رمزها، توکن‌ها، کلیدهای API، داده‌های شناسایی‌کننده و اسناد محرمانه را در مخزن یا فایل‌های نمونه قرار نده. فایل‌های workspace و پایگاه‌داده باید خارج از Git نگهداری شوند.
