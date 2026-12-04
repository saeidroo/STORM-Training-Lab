# یافته‌های واقعی داده Radar — تفکیک دو اجرای تشخیصی

تاریخ: 2026-12-04

این سند دو خروجی READ-ONLY مستقل را ثبت می‌کند. شمارش‌های 98 و 28 متعلق به دو اجرای جدا هستند و نباید با هم جمع یا به‌عنوان یک snapshot واحد گزارش شوند.

## اجرای تشخیصی A — blockerها
- تعداد snapshot در گزارش: 98
- وضعیت هر 98 مورد: BLOCKED
- componentهای حاضر: structure_timing و liquidity_data_quality
- componentهای غایب در هر 98 مورد: directional_flow، market_alignment، live_microstructure و historical_net_edge
- blocker اصلی در هر 98 مورد: market_candle_not_verified
- blockerهای دیگر: cross_source_identity_or_price_conflict و cross_source_quote_conflict هرکدام 9 مورد
- هشدارهای مهم: historical_net_edge_unavailable در 98، single_price_source در 25، late_or_exhausted_move در 56
- ledger کندل بسته: 15m، Bitget با 546 کندل/2 نماد و KuCoin با 3299 کندل/12 نماد
- کیفیت ledger: duplicate_identical برابر 7608 و timestamp_not_timeframe_aligned برابر 7460؛ این‌ها باید پیش از ساخت دیتاست point-in-time بررسی شوند.

## اجرای تشخیصی B — outcome و eligibility
- 28 sighting، 140 outcome و 28 snapshot Profit Focus
- هر 28 snapshot دارای status=BLOCKED و coverage=0.32
- 28 مورد به‌علت status_not_top_or_watch و 28 مورد به‌علت coverage_missing_or_below_055 رد شده‌اند؛ در نتیجه طبق gate همان Trainer، صفر نمونه eligible است.
- در افق 1h: 14 مورد resolved_ts دارند و 14 مورد result دارند، اما هر 28 مورد return_pct خالی است و complete_valid=0 است. بنابراین هیچ برچسب outcome کامل و معتبر در این افق وجود ندارد.
- در افق‌های 4h، 24h، 3d و 7d: resolved_ts و result برای همه موارد خالی‌اند.
- هیچ افقی در این گزارش نمونه complete_valid ندارد.

## تفسیر فنی
1. نباید 14 مورد 1h را «نتیجه نهایی معتبر» حساب کرد؛ چون بازده لازم خالی است و complete_valid صفر گزارش شده.
2. مشکل اصلی فقط آستانه پوشش نیست. blocker ثبت کندل و componentهای غایب، علت‌های upstream هستند.
3. پایین آوردن threshold از 0.55 یا تغییر status به TOP/WATCH برای عبور مصنوعی داده ممنوع است.
4. ابتدا باید قرارداد ثبت/تأیید کندل و provenance داده رفع شود، سپس componentهای واقعی در لحظه مشاهده بازسازی شوند.
5. outcomeهای تاریخی باید با قیمت واقعی پس از due_ts و cost model همان نسخه ساخته شوند؛ داده‌های آینده نباید در feature snapshot قرار گیرند.
6. تا وقتی نمونه‌های بالغ و کامل نداریم، آموزش مدل اولویت‌بندی باید متوقف بماند. می‌توان pipeline ممیزی، پاک‌سازی و آزمون ضدنشت را توسعه داد، اما مدل را نباید به‌زور train کرد.

## اقدام بعدی
- تکمیل ممیزی read-only با ابزار `tools/radar_db_audit.py`.
- بررسی علت `market_candle_not_verified` در قرارداد Scout candle ledger و تطبیق timestamp alignment با timeframe.
- بررسی component serialization/mapping در زمان capture؛ مشخص شود داده واقعاً جمع‌آوری نشده یا فقط در `components_json` ذخیره نشده است.
- تعریف schema ویژگی ثابت و versioned از `feature_snapshot_json` و `components_json`.
- ساخت outcome labels فقط از رکوردهای complete_valid و matured، همراه با `label_end_ts`.
- پس از آماده شدن داده کافی، اجرای expanding walk-forward و گزارش expectancy/profit factor و کیفیت ranking در سطح چندنمادی.
