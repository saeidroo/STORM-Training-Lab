# STORM Training Lab — Radar Only

آزمایشگاه مستقل برای ممیزی داده، آموزش تاریخی و اعتبارسنجی مغز **STORM Radar**.

**محدوده این مخزن فقط Radar است.** هرگونه Genesis، فایل آموزشی Genesis، مدل Genesis و وابستگی‌های اختصاصی آن خارج از محدوده است.

## وضعیت فعلی
- قرارداد محدوده و خروجی Radar: `docs/RADAR_ONLY_SCOPE_AND_MODEL_CONTRACT_FA.md`
- ابزار ممیزی فقط‌خواندنی دیتابیس: `tools/radar_db_audit.py`
- split زمانی با purge و embargo: `training/radar_temporal.py`
- تست‌های ضد نشت زمانی: `tests/test_radar_temporal.py`

## اجرای ممیزی دیتابیس
در ریشه نسخه برنامه اصلی یا با مسیر دیتابیس:
```bash
python tools/radar_db_audit.py /path/to/data/storm_learning.sqlite3 --output reports/radar_db_audit.json
```
در ویندوز:
```bat
python tools\radar_db_audit.py data\storm_learning.sqlite3 --output reports\radar_db_audit.json
```

این ابزار دیتابیس را با `mode=ro` باز می‌کند و هیچ رکوردی را تغییر نمی‌دهد.

## تست
```bash
python -m pytest -q
```

## معماری آموزش
اولویت اول، مدل cross-symbol برای کیفیت/اولویت فرصت‌های Profit Focus است که از snapshot زمان معرفی + outcome بالغ‌شده ساخته می‌شود. `backend/trainer.py` مرجع مستقل pipeline کندلی Triple-Barrier است و نباید با Trainer اختصاصی Radar یکی فرض شود.

هیچ مدل تا عبور از Walk-Forward خارج از نمونه، سنجش هزینه، پایداری بین نمادها و gate حداقل نمونه به‌صورت خودکار فعال نمی‌شود. بسته اولیه فقط shadow/rank-only است.
