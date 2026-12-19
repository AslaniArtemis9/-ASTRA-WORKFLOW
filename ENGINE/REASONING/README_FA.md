# موتور استدلال ASTRA

ابزار مستقل این بخش TOOLS/reasoning_cli.py است و به کتابخانهٔ استاندارد Python وابسته است.

## اجرا

اعتبارسنجی پرونده:

```bash
python TOOLS/reasoning_cli.py validate --input EXAMPLES/decision_case.example.json
```

ساخت گزارش Markdown و خروجی JSON:

```bash
python TOOLS/reasoning_cli.py analyze \
  --input EXAMPLES/decision_case.example.json \
  --output decision-report.md \
  --json-output decision-result.json
```

## معنای خروجی
رتبه‌بندی حاصل از وزن‌ها و نمره‌های واردشده محاسبه می‌شود. خروجی احتمال، پیش‌بینی یا ارزیابی مستقل حقیقت نیست. تحلیل حساسیت نیز فقط سناریوهای مشخص‌شده در پروتکل را آزمایش می‌کند. بررسی قیود، شواهد، ایمنی و پیامدهای واقعی همچنان بر عهدهٔ تصمیم‌گیر انسانی است.
