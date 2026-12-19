# ASTRA Workflow Orchestrator — نسخهٔ ۰.۷

## هدف
هماهنگ‌سازی عملیات مشخص موتورهای پژوهش، استدلال، مهندسی و حافظه در یک گردش‌کار JSON قابل اعتبارسنجی و تکرار، سپس اجرای دروازهٔ کیفیت روی گزارش اجرا.

## اصول طراحی
- فقط عملیات صریح و allow-list شده اجرا می‌شوند.
- manifest قادر به اجرای shell، Python دلخواه یا فرمان سیستم‌عامل نیست.
- شناسهٔ مراحل باید یکتا باشد.
- مسیرهای ورودی و خروجی باید نسبی باشند؛ traversal با `..` و مسیر مطلق رد می‌شود.
- هر مرحله وضعیت، زمان شروع/پایان، مدت، خروجی یا خطای خود را ثبت می‌کند.
- با تنظیم پیش‌فرض `stop_on_error=true`، شکست یک مرحله مراحل بعدی را متوقف و skipped می‌کند.
- هر شکست باعث می‌شود وضعیت کل گردش‌کار failed باشد؛ موفقیت جزئی به‌عنوان موفقیت کامل گزارش نمی‌شود.
- پس از اجرا، Quality Gate به‌طور خودکار وضعیت مراحل، شمارش‌ها، پوشش موتورهای الزامی و پرچم بازبینی انسانی را ممیزی می‌کند.
- اگر Quality Gate به وضعیت FAIL برسد، وضعیت نهایی گردش‌کار نیز failed خواهد بود؛ WARN در گزارش باقی می‌ماند اما اجرای موفق را به‌تنهایی نقض نمی‌کند.

## موتورهای مجاز
- research: init, add-source, add-claim, validate, report
- reasoning: validate, analyze
- engineering: init, add-project, add-issue, add-change, validate, report
- memory: init, add-project, add-record, add-task, search, validate, report

## اجرای نمونه
از ریشهٔ مخزن:
```bash
python TOOLS/workflow_cli.py validate --manifest EXAMPLES/workflow.example.json
python TOOLS/workflow_cli.py run --manifest EXAMPLES/workflow.example.json --report astra-workflow-run.json
```

خروجی‌های گزارشی در workspace تعیین‌شده در manifest ساخته می‌شوند. مسیر input نسبت به محل manifest و مسیر output نسبت به workspace است.

## دروازهٔ کنترل کیفیت

در manifest می‌توان موتورهای الزامی را مشخص کرد:
```json
{
  "required_engines": ["research", "reasoning", "engineering", "memory"]
}
```

گزارش گردش‌کار شامل بخش `quality` با وضعیت PASS، WARN یا FAIL است. ممیزی مستقل:
```bash
python TOOLS/quality_cli.py --input workflow-run.json --output quality-report.md --json-output quality-result.json --require-engine research --require-engine reasoning --require-engine engineering --require-engine memory
```

## نکته‌های عملیاتی
- این هماهنگ‌ساز، موتورهای Python محلی را اجرا می‌کند؛ صرف افزودن فایل‌ها به ChatGPT Project اجرای خودکار ایجاد نمی‌کند.
- نتیجهٔ تحلیل تصمیم، رتبه‌بندی ترجیح تحت ورودی‌هاست و نیازمند بازبینی انسانی است.
- گزارش‌های research، engineering و memory بر اساس داده‌های ثبت‌شده ساخته می‌شوند و ادعاهای علمی یا کیفیت واقعی کد را مستقل اثبات نمی‌کنند.
- داده‌های research و engineering در فایل‌های JSON محلی و حافظه در SQLite ذخیره می‌شوند؛ همگام‌سازی ابری و چندکاربره در این نسخه پیاده نشده است.
- حافظهٔ مرکزی SQLite، مستقل از حافظهٔ داخلی ChatGPT است و گفتگوها را خودکار جمع‌آوری نمی‌کند.
