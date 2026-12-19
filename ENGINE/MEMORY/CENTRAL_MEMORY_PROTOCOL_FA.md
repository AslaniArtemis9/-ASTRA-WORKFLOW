# موتور حافظهٔ مرکزی ASTRA — نسخهٔ ۰.۸

## هدف
ذخیره و بازیابی صریح و ساختاریافتهٔ پروژه‌ها، تصمیم‌ها، یادداشت‌ها، فرضیات، یافته‌های پژوهش و وظایف در یک پایگاه‌دادهٔ SQLite محلی.

## پیاده‌سازی
- ابزار: `TOOLS/memory_cli.py`
- پایگاه داده: `astra_memory.sqlite3`
- کتابخانه: `sqlite3` از کتابخانهٔ استاندارد Python
- جداول: `projects`, `records`, `tasks`
- شناسه‌های اصلی یکتا و ارجاع‌های پروژه با کلید خارجی کنترل می‌شوند.
- عملیات نوشتن با تراکنش SQLite انجام می‌شود.
- پایگاه داده دارای schema version و `PRAGMA integrity_check` است.

## نوع رکوردها
`note`, `decision`, `assumption`, `research`, `lesson`, `fact`, `reference`

## اجرای مستقیم
```bash
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory init
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory add-project --input EXAMPLES/memory_project.example.json
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory add-record --input EXAMPLES/memory_record.example.json
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory add-task --input EXAMPLES/memory_task.example.json
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory search --query traceability
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory validate
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory report --output memory-report.md
```

## حدود و حریم خصوصی
- این پایگاه‌داده، حافظهٔ مستقل و محلی ASTRA است؛ حافظهٔ داخلی حساب ChatGPT نیست.
- هیچ مکالمه‌ای به‌طور خودکار جمع‌آوری نمی‌شود؛ رکوردها باید صریحاً ثبت شوند.
- همگام‌سازی ابری، رمزنگاری در حالت سکون، کنترل دسترسی چندکاربره و بازیابی خودکار اطلاعات از تاریخچهٔ ChatGPT در این نسخه پیاده نشده است.
- داده‌ها ممکن است حساس باشند؛ رمز عبور، توکن، کلید API، اطلاعات هویتی و داده‌های خصوصی را در این مخزن یا فایل‌های عمومی ثبت نکنید.
- جست‌وجو، تطبیق متنی ساده با SQLite `LIKE` است و موتور معناشناختی یا برداری نیست.
- حذف پروژه به‌صورت خودکار سوابق وابسته را حذف نمی‌کند؛ رکوردها با `ON DELETE SET NULL` بدون پیوند می‌مانند.
