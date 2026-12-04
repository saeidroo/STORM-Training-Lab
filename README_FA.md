# STORM Training Lab — فقط Radar

آزمایشگاه مستقل برای ممیزی داده تجربه، آموزش تاریخی و اعتبارسنجی مغز **STORM Radar**.

## محدوده قطعی
- فقط Radar / Profit Focus و یادگیری cross-symbol.
- Genesis و همه وابستگی‌های آن خارج از محدوده‌اند.
- برنامه اصلی TradingSignalAIPro و حافظه زنده آن در این پروژه تغییر نمی‌کنند.
- سفارش واقعی، AutoPilot و فعال‌سازی خودکار مدل وجود ندارد.
- داده خام/خصوصی و مدل‌های محلی در Git ثبت نمی‌شوند.

## Pipeline
`Historical Sources → Point-in-Time Snapshots → Experience Store → Independent Labels → Dataset Builder → Cross-Symbol Trainer → Walk-Forward/OOS → Approval Gate → Shadow Model Package`

جزئیات: [معماری اجرایی](docs/ARCHITECTURE_FA.md) | [قرارداد Radar-only](docs/RADAR_ONLY_SCOPE_AND_MODEL_CONTRACT_FA.md) | [برنامه اجرا](docs/EXECUTION_PLAN_FA.md)

## ساختار
- `config/`: تنظیمات نمونه آموزش
- `data/raw/`: داده خام محلی (غیرقابل commit)
- `data/processed/`: داده پاک‌سازی‌شده محلی
- `data/experience/`: استخراج read-only از دفتر تجربه
- `training/`: split زمانی، labeler، dataset builder و trainer
- `tools/`: ممیزی‌های read-only
- `tests/`: تست‌های واحد و ضدنشت
- `artifacts/radar/`: بسته‌های مدل محلی
- `reports/`: گزارش‌ها

## شروع
Python 3.10+:
```bash
python -m pip install -r requirements.txt
python -m pytest -q
python tools/radar_db_audit.py PATH_TO_READ_ONLY_COPY_OF_storm_learning.sqlite3 --output reports/radar_db_audit.json
```

ابزار ممیزی SQLite با `mode=ro` باز می‌کند. هرگز فایل دیتابیس زنده برنامه اصلی را برای آموزش overwrite نکنید.

## وضعیت واقعی
زیرساخت قرارداد، ممیزی read-only، split زمانی و تست‌های پایه در مخزن وجود دارند. Labeler و Dataset Builder در حال پیاده‌سازی‌اند؛ Trainer کامل cross-symbol هنوز آماده نیست. هیچ ادعایی درباره آموزش تاریخی یا اعتبارسنجی مدل منتشر نشده است. مدل فقط پس از وجود داده واقعی کافی و عبور از Walk-Forward/OOS قابل تأیید است.

## داده و امنیت
مخزن عمومی است. API key، token، password، دیتابیس شخصی، داده دارای مجوز محدود یا مدل خصوصی commit نکنید. Spot، Perpetual و Inverse را بدون قرارداد و manifest جداگانه ترکیب نکنید.
