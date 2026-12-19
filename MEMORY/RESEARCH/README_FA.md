# دفتر مرکزی پژوهش

در فضای کاری محلی، موتور پژوهش دو فایل داده ایجاد می‌کند:
- `sources.json`: فرادادهٔ منابع.
- `claims.json`: ادعاها و پیوند آن‌ها با منابع.

شناسهٔ هر منبع و هر ادعا باید یکتا باشد. داده‌های خصوصی یا دارای محدودیت انتشار را وارد مخزن عمومی نکنید.

نمونهٔ منبع:
```json
{
  "source_id": "S-001",
  "title": "عنوان مقاله",
  "authors_or_institution": "نام نویسنده یا نهاد",
  "publication_date": "2026-01-15",
  "url_or_doi": "https://doi.org/...",
  "source_type": "primary",
  "claims_supported": ["C-001"],
  "methods": "روش پژوهش",
  "limitations": "محدودیت‌ها",
  "conflicts_of_interest": "تعارض منافع اعلام‌شده یا نامشخص",
  "verification_status": "unverified"
}
```
