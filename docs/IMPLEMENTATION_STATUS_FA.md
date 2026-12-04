# وضعیت پیاده‌سازی STORM Training Lab

آخرین بازبینی: 2026-12-04

| جزء | وضعیت | توضیح |
|---|---|---|
| محدوده Radar-only | انجام شد | Genesis، اجرای سفارش و تغییر برنامه اصلی خارج از محدوده |
| معماری و pipeline | انجام شد | در ARCHITECTURE_FA.md |
| config نمونه | انجام شد | افق‌ها، داده، validation و release gate |
| ممیزی DB read-only | انجام شد | ابزار و تست عدم تغییر DB |
| split زمانی | انجام شد | purge و embargo؛ تست‌های مرزی |
| برچسب سودآوری | پایه پیاده‌سازی شد | بازده جهت‌دار خالص؛ نیازمند تطبیق قرارداد هزینه واقعی |
| برچسب Major Move | پایه پیاده‌سازی شد | آستانه‌های افق config؛ باید با منبع نسخه مرجع تطبیق شوند |
| Dataset Builder | primitive اولیه انجام شد | join بر اساس snapshot_id و کنترل timestamp ویژگی |
| Feature extraction کامل | انجام نشده | باید از snapshot واقعی و source audit استخراج شود |
| Outcome reconstruction تاریخی | انجام نشده | نیازمند کندل/قیمت واقعی و provenance |
| Trainer cross-symbol | انجام نشده | بعد از تثبیت feature/label schema |
| Walk-forward runner و metric suite | انجام نشده | ابزار split پایه موجود است |
| Approval/package builder | انجام نشده | پس از artifact واقعی OOS |

## قاعده گزارش‌دهی
وجود فایل یا سبز شدن تست واحد به معنی آموزش مدل یا تأیید مدل نیست. هر مرحله باید با داده واقعی، گزارش قابل بازتولید و تست integration تکمیل شود.
