# معماری اجرایی STORM Training Lab — Radar Only

## هدف و مرزها
آزمایشگاه مستقل برای ممیزی تجربه Radar، ساخت دیتاست تاریخی point-in-time، آموزش مدل cross-symbol برای کیفیت/اولویت فرصت‌های Profit Focus، اعتبارسنجی Walk-Forward/OOS و تولید بسته shadow/rank-only.

خارج از محدوده: Genesis و همه وابستگی‌های آن، تغییر برنامه اصلی TradingSignalAIPro، سفارش واقعی/AutoPilot، و بازنویسی حافظه زنده `storm_learning.sqlite3`.

## Pipeline
```
Historical Sources
  -> Point-in-Time Snapshots
  -> Experience Store
  -> Independent Labels (Profitability + Major Move)
  -> Dataset Builder
  -> Cross-Symbol Trainer
  -> Walk-Forward + OOS Validation
  -> Approval Gate
  -> Model Package (shadow/rank-only)
  -> Safe Install (backup + rollback; separate main-app operation)
```

## ساختار مخزن
| مسیر | نقش |
|---|---|
| `docs/` | قراردادها، معماری، ممیزی، برنامه اجرا و گزارش‌ها |
| `config/training.example.yaml` | افق‌ها، آستانه‌ها، split و release gate نمونه |
| `data/raw/` | داده خام محلی؛ در Git ثبت نمی‌شود |
| `data/processed/` | داده پاک‌سازی‌شده و نسخه‌دار؛ در Git ثبت نمی‌شود |
| `data/experience/` | کپی/استخراج فقط‌خواندنی از تجربه؛ DB اصلی تغییر نمی‌کند |
| `training/radar_temporal.py` | split زمانی، purge و embargo |
| `training/labeling.py` | برچسب‌های مستقل سودآوری و حرکت بزرگ |
| `training/dataset_builder.py` | ساخت dataset از snapshotهای point-in-time |
| `tools/radar_db_audit.py` | ممیزی فقط‌خواندنی دیتابیس تجربه |
| `tests/` | تست‌های واحد، مرزی و ضدنشت |
| `artifacts/radar/` | بسته‌های candidate/approved؛ فایل مدل در Git ثبت نمی‌شود |
| `reports/` | گزارش‌های ممیزی و اعتبارسنجی |
| `requirements.txt` | وابستگی‌های حداقلی Python |
| `.github/workflows/ci.yml` | اجرای خودکار تست‌ها |

## 1. منابع تاریخی
کندل، حجم، معاملات، جریان جهت‌دار، نقدینگی، زمینه بازار و داده چندمنبعی. هر رکورد باید provenance شامل `source`، `venue`، `market_type`، `quote`، `timestamp` و کیفیت داشته باشد. داده ساختگی ممنوع است؛ Spot/Perp/Inverse بدون قرارداد مشخص مخلوط نمی‌شوند.

## 2. Snapshot نقطه در زمان
فقط اطلاعاتی که در لحظه معرفی فرصت (`observed_ts`) واقعاً در دسترس بوده‌اند. ویژگی‌های کاندید: قیمت و ساختار کندل، روند، نوسان، حجم و شتاب، فشار خرید/فروش، عمق دفتر، تأیید چندبازاری، رژیم BTC، قدرت نسبی، fee/spread/slippage. داده مفقود با مقدار ساختگی پر نمی‌شود. زمان رخداد منبع و زمان دریافت باید جدا نگهداری شوند.

## 3. Experience Store
منبع مرجع عملیاتی: `data/storm_learning.sqlite3` در برنامه اصلی. در این Lab فقط کپی/استخراج read-only وارد `data/experience/` می‌شود. تجربه موفق، ناموفق، خنثی، مبهم، pending و ناقص حفظ می‌شود.

## 4. Labeler — دو هدف مستقل
- **Profitability:** بازده جهت‌دار خالص پس از fee + spread + slippage.
- **Major Move:** عبور بازده جهت‌دار خالص از آستانه افق.
- افق‌ها: 1h، 4h، 24h، 3d، 7d.
- آستانه‌های نمونه در config: 10%، 15%، 25%، 40%، 60%.
- حد حرکت مخالف مرجع: 2%.
- اگر هدف و حد مخالف در یک کندل لمس شوند و ترتیب رخداد معلوم نباشد، نتیجه ambiguous است و برچسب دودویی نمی‌گیرد.
- MFE/MAE، لمس هدف/حد، زمان رسیدن و هزینه‌ها جداگانه حفظ می‌شوند.

آستانه‌ها پیش از اجرای آموزش باید با منطق واقعی نسخه مرجع تطبیق داده شوند؛ فایل config به‌تنهایی اثبات رفتار برنامه اصلی نیست.

## 5. Trainer
هدف اصلی مدل cross-symbol برای کیفیت و اولویت Profit Focus است. این Trainer با `backend/trainer.py` برنامه اصلی که pipeline کندلی Triple-Barrier نماد–تایم‌فریم است، یکی نیست. Trainer مستقل Lab باید پس از تثبیت schema و labelها تکمیل شود.

## 6. Validation
- split زمانی سخت، expanding walk-forward و OOS
- purge هر نمونه‌ای که `label_end_ts` آن به مرز split برسد/عبور کند
- embargo حداقل برابر افق برچسب task
- scaler/imputer/selector/calibrator فقط روی train fit شوند
- آزمون unseen-symbol و regime
- معیارهای پس از هزینه: expectancy، profit factor، precision/recall فرصت‌های باارزش، drawdown، coverage و calibration؛ Accuracy به‌تنهایی کافی نیست.

## 7. Approval و بسته مدل
خروجی در `artifacts/radar/`:
- `radar_profit_focus.joblib` فقط پس از عبور واقعی از OOS
- `metadata.json`، `feature_schema.json`، `training_config.json`
- `data_manifest.json`، `walk_forward_report.json`، `SHA256SUMS.txt`

تا قبل از عبور gate فقط `candidate` یا `rejected`. بدون auto-promotion. مدل اولیه shadow/rank-only است و نباید عضویت Radar، امتیاز پایه یا اجرای سفارش را تغییر دهد.

## سیاست Shared Learning موجود
طبق قرارداد نسخه مرجع: حداقل 30 موفق بالغ + 30 ناموفق بالغ، حداقل 3 نماد، پوشش ویژگی حداقل 60% و سقف تعدیل Profit Focus برابر ±1.5 امتیاز. این gate مربوط به Shared Learning موجود است و نباید با gate مدل مستقل Lab یکی فرض شود.

## تفکیک موتور
| موتور | نقش |
|---|---|
| Radar / Profit Focus | snapshot معرفی + outcome بالغ؛ اولویت بین نمادها؛ هدف اصلی Lab |
| Trainer عمومی برنامه اصلی | Triple-Barrier کندلی نماد–تایم‌فریم؛ مرجع برچسب/شبیه‌سازی، نه Trainer اختصاصی Radar |

## Safe Install
نصب به برنامه اصلی در این مخزن اجرا نمی‌شود. فقط دستورالعمل بسته، backup، سازگاری schema و rollback مستند می‌شود؛ اجرای نصب نیازمند کار جداگانه و تأیید صریح است.
