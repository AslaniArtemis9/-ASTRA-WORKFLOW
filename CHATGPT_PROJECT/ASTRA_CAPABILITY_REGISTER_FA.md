# ثبت قابلیت‌ها و مرزهای ASTRA

**مبنای ثبت:** وضعیت مستند مخزن ASTRA WORKFLOW 1.2.1 و بستهٔ مرجع 1.1  
**کاربرد:** جلوگیری از اشتباه گرفتن دستورالعمل، کد موجود، اجرای واقعی و قابلیت آینده.

## 1. طبقه‌بندی وضعیت

- **Implemented:** کد/پروتکل در مخزن پیاده‌سازی شده است.
- **Runnable locally:** برای اجرا به محیط Python و داده‌های محلی نیاز دارد.
- **Available in this Project:** فایل یا دستورالعمل در ChatGPT Project قابل استفاده است.
- **Deployed:** سرویس روی زیرساخت مشخص مستقر و قابل دسترسی است.
- **Connected:** اتصال خارجی با آزمون عملی تأیید شده است.
- **Planned:** در نقشهٔ راه است، اما نباید قابلیت موجود تلقی شود.

## 2. ثبت قابلیت‌های نسخهٔ 1.2.1

| قابلیت | وضعیت در مخزن | نیاز برای اجرای واقعی |
|---|---|---|
| پروتکل Core | Implemented | استفاده از دستورالعمل و ابزارهای مربوط |
| Research CLI | Implemented / Runnable locally | Python و workspace محلی |
| Reasoning CLI | Implemented / Runnable locally | ورودی تصمیم و Python |
| Engineering CLI | Implemented / Runnable locally | workspace و رکوردهای پروژه |
| Central Memory CLI | Implemented / Runnable locally | فایل SQLite محلی و Python |
| Workflow Orchestrator | Implemented / Runnable locally | manifest معتبر و Python |
| Quality Gate | Implemented / Runnable locally | گزارش اجرای workflow |
| Doctor / backup / restore | Implemented / Runnable locally | محیط Python و مسیرهای محلی |
| HTTP Hosted Adapter | Implemented | استقرار امن و پیکربندی محیط |
| MCP endpoint | Implemented | میزبان در دسترس، احراز هویت و کلاینت سازگار |
| دستورالعمل ChatGPT Project | Available in this Project پس از بارگذاری | فایل‌ها و Project Instructions |
| اجرای خودکار Python در ChatGPT Project | Not provided by file upload | محیط اجرا و اتصال ابزار مستقل |
| همگام‌سازی خودکار چت با SQLite | Not implemented | طراحی و توسعهٔ همگام‌سازی مجاز |
| تغییر وزن‌ها یا توانایی ذاتی GPT | خارج از دامنه | ASTRA چنین تغییری انجام نمی‌دهد |

## 3. حاکمیت بستهٔ مرجع (Pack 1.1)

| قابلیت | وضعیت | مرز |
|---|---|---|
| Reference Pack Manifest | Implemented (documentation) | نسخه و مسیر فایل‌ها را ثبت می‌کند؛ اعتبارسنج اجرایی نیست |
| Governance Protocol | Implemented (documentation) | روند انتشار و کنترل سازگاری را تعریف می‌کند |
| Automatic Project file synchronization | Not implemented | به‌روزرسانی Sources نیازمند اقدام کاربر است |
| Automatic file integrity/hash verification | Not implemented | Manifest فعلی checksum ندارد |
| Automatic Project file upload validation | Not implemented | پس از بارگذاری باید دستی بررسی شود |

## 4. وضعیت استقرار و اتصال

وجود کد سرور در مخزن به معنی آنلاین بودن سرویس نیست. برای اعلام Deployed باید URL واقعی HTTPS، پاسخ سلامت و وضعیت محیط استقرار بررسی شود.

وجود endpoint MCP به معنی Connected بودن ChatGPT یا هر کلاینت دیگری نیست. برای اعلام Connected باید کلاینت واقعی متصل شود و ابزارهای منتشرشده با موفقیت فراخوانی شوند.

## 5. تفسیر Quality Gate

- **PASS:** کنترل‌های فرایندی پیکربندی‌شده عبور کرده‌اند.
- **WARN:** اجرای قابل استفاده است، اما هشدار یا محدودیت ثبت شده است.
- **FAIL:** یافتهٔ مهم/بحرانی وجود دارد؛ نتیجه نباید اجرای سالم تلقی شود.

PASS، صحت علمی، کیفیت واقعی کد یا مناسب‌بودن تصمیم را به‌تنهایی اثبات نمی‌کند.

## 6. محدودیت‌های شناخته‌شده

- موتور Reasoning از جمع وزنی و ورودی‌های امتیازدهی‌شده استفاده می‌کند؛ خروجی پیش‌بینی قطعی یا حقیقت مستقل نیست.
- امتیاز کیفیت فرادادهٔ Research اعتبار علمی ادعا را اثبات نمی‌کند.
- Engineering رکوردهای ساختاریافته را بررسی می‌کند، نه کیفیت واقعی کد را به‌صورت خودکار.
- حافظهٔ SQLite محلی است و خودکار از ChatGPT چت جمع‌آوری نمی‌کند.
- Orchestrator فقط عملیات allow-list شده را اجرا می‌کند.
- Hosted Adapter در حالت فعلی تک‌مستاجری است و به پیکربندی امن استقرار نیاز دارد.

## 7. قانون گزارش‌دهی

در هر گزارش وضعیت، تاریخ بررسی و منبع شاهد را درج کن. وضعیت را به‌روز فرض نکن مگر آنکه همان محیط یا مخزن دوباره بررسی شده باشد. اگر شاهدی در دسترس نیست، وضعیت را «تأییدنشده» ثبت کن.
