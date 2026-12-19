# پروتکل موتور مهندسی ASTRA — نسخهٔ ۰.۶

## هدف
ثبت ساختاریافتهٔ پروژه‌ها، خطاها و تغییرات؛ اعتبارسنجی ارتباط میان رکوردها؛ و تولید گزارش مهندسی قابل بازبینی.

## اجزای پیاده‌سازی
- `TOOLS/engineering_cli.py`: ابزار خط فرمان مبتنی بر کتابخانهٔ استاندارد Python.
- `projects.json`: فهرست پروژه‌ها.
- `issues.json`: خطاها و موارد نیازمند پیگیری.
- `changes.json`: سابقهٔ تغییرات ثبت‌شده.
- `TESTS/test_engineering_cli.py`: آزمون‌های واحد.

## چرخهٔ کار
1. فضای کاری را با `init` ایجاد کن.
2. هر پروژه را با شناسهٔ یکتا ثبت کن.
3. خطاها را با شدت، وضعیت و مراحل بازتولید ثبت کن.
4. تغییرات را با نوع، خلاصه و فایل‌های مرتبط ثبت کن.
5. با `validate` ساختار رکوردها، یکتایی شناسه‌ها و ارجاع به پروژه‌ها را بررسی کن.
6. با `report` گزارش Markdown تولید کن.

## مقادیر مجاز
- وضعیت پروژه: `planned`, `active`, `blocked`, `completed`, `cancelled`
- شدت خطا: `low`, `medium`, `high`, `critical`
- وضعیت خطا: `open`, `in_progress`, `resolved`, `closed`
- نوع تغییر: `feature`, `fix`, `refactor`, `docs`, `test`, `security`, `other`

## فرمان‌ها
```bash
python TOOLS/engineering_cli.py --workspace ./astra_workspace init
python TOOLS/engineering_cli.py --workspace ./astra_workspace add-project --input EXAMPLES/engineering_project.example.json
python TOOLS/engineering_cli.py --workspace ./astra_workspace add-issue --input EXAMPLES/engineering_issue.example.json
python TOOLS/engineering_cli.py --workspace ./astra_workspace validate
python TOOLS/engineering_cli.py --workspace ./astra_workspace report --output engineering-report.md
```

## محدودیت‌ها
- ابزار، رکوردها و ارجاعات را اعتبارسنجی می‌کند؛ کیفیت واقعی کد را به‌طور خودکار داوری نمی‌کند.
- وضعیت پروژه یا رفع خطا بر اساس دادهٔ ثبت‌شده گزارش می‌شود و مستقلاً تأیید نمی‌شود.
- این نسخه مدیریت سادهٔ محلی است؛ همگام‌سازی چندکاربره، پایگاه‌دادهٔ تراکنشی و اتصال خودکار به Git هنوز در آن وجود ندارد.
- از ثبت رمز عبور، توکن، کلید API یا اطلاعات محرمانه در فضای کاری عمومی خودداری کن.
