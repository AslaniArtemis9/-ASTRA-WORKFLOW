# ثبت قابلیت‌ها و مرزهای ASTRA

**مبنای ثبت:** وضعیت مستند مخزن ASTRA WORKFLOW 1.5.0  
**نسخهٔ بستهٔ مرجع:** 1.2.0  
**کاربرد:** جلوگیری از اشتباه گرفتن دستورالعمل، کد موجود، اجرای واقعی و قابلیت آینده.

## 1. طبقه‌بندی وضعیت
- **Implemented:** کد/پروتکل در مخزن پیاده‌سازی شده است.
- **Runnable locally:** برای اجرا به محیط Python و داده‌های محلی نیاز دارد.
- **Available in this Project:** فایل یا دستورالعمل در ChatGPT Project قابل استفاده است.
- **Deployed:** سرویس روی زیرساخت مشخص مستقر و قابل دسترسی است.
- **Connected:** اتصال خارجی با آزمون عملی تأیید شده است.
- **Planned:** در نقشهٔ راه است، اما نباید قابلیت موجود تلقی شود.

## 2. ثبت قابلیت‌های نسخهٔ 1.5.0
| قابلیت | وضعیت در مخزن | نیاز برای اجرای واقعی / محدودیت |
|---|---|---|
| پروتکل Core | Implemented | استفاده از دستورالعمل و ابزارهای مربوط |
| Research CLI و ثبت منابع/ادعاها | Implemented / Runnable locally | Python و workspace محلی |
| بازیابی پژوهشی BM25 | Implemented / Runnable locally | Python و sources.json/claims.json؛ بازیابی واژگانی، نه فهم معنایی |
| معیارسنجی بازیابی | Implemented / Runnable locally | مجموعهٔ دادهٔ برچسب‌خورده؛ مجموعهٔ فعلی مصنوعی و کوچک است |
| ممیزی ساختاری DOI/URL | Implemented / Runnable locally | Python؛ آفلاین و صرفاً نحوی، بدون DNS یا درخواست شبکه |
| Reasoning CLI | Implemented / Runnable locally | ورودی تصمیم و Python |
| Engineering CLI | Implemented / Runnable locally | workspace و رکوردهای پروژه |
| Central Memory CLI | Implemented / Runnable locally | فایل SQLite محلی و Python |
| Workflow Orchestrator | Implemented / Runnable locally | manifest معتبر و Python |
| Quality Gate | Implemented / Runnable locally | گزارش اجرای workflow |
| Doctor / backup / restore | Implemented / Runnable locally | محیط Python و مسیرهای محلی |
| HTTP Hosted Adapter | Implemented | استقرار امن و پیکربندی محیط |
| MCP endpoint | Implemented | میزبان در دسترس، احراز هویت و کلاینت سازگار |
| دستورالعمل و فایل‌های مرجع Project | Available in this Project پس از بارگذاری | فایل‌ها و Project Instructions |
| اعتبارسنجی محلی بستهٔ مرجع | Implemented / Runnable locally | اجرای ابزارهای project_pack_doctor و project_pack_consistency |
| اجرای خودکار Python در ChatGPT Project | Not provided by file upload | محیط اجرا و اتصال ابزار مستقل |
| همگام‌سازی خودکار چت با SQLite | Not implemented | طراحی و توسعهٔ همگام‌سازی مجاز |
| تغییر وزن‌ها یا توانایی ذاتی GPT | خارج از دامنه | ASTRA چنین تغییری انجام نمی‌دهد |

## 3. وضعیت استقرار و اتصال
وجود کد سرور در مخزن به معنی آنلاین بودن سرویس نیست. برای اعلام Deployed باید URL واقعی HTTPS، پاسخ سلامت و وضعیت محیط استقرار بررسی شود.

وجود endpoint MCP به معنی Connected بودن ChatGPT یا هر کلاینت دیگری نیست. اتصال مستقیم ChatGPT در مسیر فعلی Project-file موردنیاز نیست و نباید به‌عنوان معیار تکمیل این مسیر ثبت شود.

## 4. تفسیر Quality Gate
- **PASS:** کنترل‌های فرایندی پیکربندی‌شده عبور کرده‌اند.
- **WARN:** اجرای قابل استفاده است، اما هشدار یا محدودیت ثبت شده است.
- **FAIL:** یافتهٔ مهم/بحرانی وجود دارد؛ نتیجه نباید اجرای سالم تلقی شود.

PASS، صحت علمی، کیفیت واقعی کد یا مناسب‌بودن تصمیم را به‌تنهایی اثبات نمی‌کند.

## 5. محدودیت‌های شناخته‌شده
- موتور Reasoning از جمع وزنی و ورودی‌های امتیازدهی‌شده استفاده می‌کند؛ خروجی پیش‌بینی قطعی یا حقیقت مستقل نیست.
- امتیاز کیفیت فرادادهٔ Research اعتبار علمی ادعا را اثبات نمی‌کند.
- بازیابی BM25 واژگانی است و بدون هم‌پوشانی واژگانی، هم‌معنی‌ها، ترجمه یا مفهوم‌های متفاوت را به‌طور قابل اتکا پیدا نمی‌کند.
- benchmark فعلی فقط smoke/regression test روی دادهٔ مصنوعی کوچک است؛ تعمیم‌پذیری را اثبات نمی‌کند.
- ممیزی DOI/URL فقط ساختار شناسه را بررسی می‌کند؛ وجود DOI، دسترسی URL، محتوای مقصد یا اعتبار علمی منبع را تأیید نمی‌کند.
- Engineering رکوردهای ساختاریافته را بررسی می‌کند، نه کیفیت واقعی کد را به‌صورت خودکار.
- حافظهٔ SQLite محلی است و خودکار از ChatGPT چت جمع‌آوری نمی‌کند.
- Orchestrator فقط عملیات allow-list شده را اجرا می‌کند.
- Hosted Adapter در حالت فعلی تک‌مستاجری است و به پیکربندی امن استقرار نیاز دارد.
- اعتبارسنج Project Pack فقط ساختار فایل‌های موجود در مخزن را بررسی می‌کند؛ فایل‌های بارگذاری‌شده در Project را نمی‌خواند.

## 6. قانون گزارش‌دهی
در هر گزارش وضعیت، تاریخ بررسی و منبع شاهد را درج کن. وضعیت را به‌روز فرض نکن مگر آنکه همان محیط یا مخزن دوباره بررسی شده باشد. اگر شاهدی در دسترس نیست، وضعیت را «تأییدنشده» ثبت کن.
