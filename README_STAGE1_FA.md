# STORM Training Lab — مرحله ۱: ممیزی قبل از آموزش

این مرحله فقط دیتابیس Bybit و اتصال خواندنی به ماژول واقعی Profit Focus Radar را بررسی می‌کند. هیچ مدلی آموزش داده نمی‌شود و هیچ فایل یا دیتابیس برنامه اصلی تغییر نمی‌کند.

## اجرا در ویندوز

فایل‌های این بسته را در ریشه مخزن `STORM-Training-Lab` قرار دهید. از CMD اجرا کنید:

```cmd
01_RADAR_PREFLIGHT.cmd
```

مسیرهای پیش‌فرض:

- تاریخچه Bybit: `C:\TradingAI\output\storm_top100_bybit_only.sqlite3`
- سورس برنامه اصلی: `C:\TradingAI\trading_ai`
- دیتابیس تجربه Radar: `C:\TradingAI\trading_ai\data\storm_learning.sqlite3`

برای مسیرهای دیگر:

```cmd
01_RADAR_PREFLIGHT.cmd "D:\data\storm_top100_bybit_only.sqlite3" "D:\TradingSignalAIPro" "D:\TradingSignalAIPro\data\storm_learning.sqlite3"
```

## خروجی‌ها

در `reports\preflight\` سه فایل ساخته می‌شود:

- `preflight_report.json`: وضعیت دیتابیس‌ها، سورس Radar و موانع واقعی.
- `candle_archive_candidates.json`: ارزهایی که از پیش‌بررسی اولیه‌ی کندل عبور کرده‌اند؛ هنوز واجد شرایط کامل Radar نیستند.
- `candle_archive_candidates.csv`: گزارش قابل مشاهده در Excel.

`candle_archive_ready` به معنی واجد شرایط کامل Radar نیست. صلاحیت واقعی هر فرصت در زمان replay باید از خروجی تابع `score_profit_focus_candidate` محاسبه و با gate خود Radar کنترل شود.

دیتابیس ورودی با SQLite `mode=ro` باز می‌شود. هیچ کندل مصنوعی یا flatline پیش از لیست‌شدن وارد تاریخچه آموزش نمی‌شود.