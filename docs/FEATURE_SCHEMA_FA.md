# قرارداد Feature و Label آزمایشگاه STORM Radar

این سند قرارداد نسخهٔ اولیهٔ Dataset Builder مستقل است. منبع داده فقط‌خواندنی است و هیچ تغییری در دیتابیس اصلی یا رفتار Radar ایجاد نمی‌شود.

## منبع و اتصال‌ها

```sql
scout_profit_focus_snapshots
  JOIN scout_sightings ON scout_sightings.id = scout_profit_focus_snapshots.sighting_id
  JOIN scout_outcomes ON scout_outcomes.sighting_id = scout_sightings.id
```

برای هر اجرا یک افق مشخص انتخاب می‌شود؛ افق‌های پشتیبانی‌شده: `1h`، `4h`، `24h`، `3d` و `7d`.

## Eligibility

- وضعیت snapshot فقط `TOP_CANDIDATE` یا `STRONG_WATCH`.
- coverage حداقل `0.55`.
- direction snapshot باید `up` یا `down` باشد و با direction رکورد sighting یکسان باشد.
- cooldown شش‌ساعته برای هر زوج `(symbol, direction)`، به ترتیب زمانی و به‌شکل قطعی اعمال می‌شود.
- این gateها نسخهٔ آزمایشی هستند و پیش از تولید مدل باید با منطق دقیق Stage3 تطبیق نهایی شوند. گزارش، تعداد حذف‌شده‌ها را جداگانه ثبت می‌کند.

## Labelها

### Profitability

بازده جهت‌دار خالص:

```text
net = signed(raw_return_pct, direction) - round_trip_cost_pct
y_profitability = 1 if net > 0 else 0
```

اگر Stage3 مقدار `net_directional_return_pct` را ذخیره کرده باشد، همان مقدار مرجع است؛ در غیر این صورت مقدار از بازده خام، جهت و هزینه محاسبه می‌شود. هزینه باید finite و نامنفی و جهت معتبر باشد.

### Major Move

| افق | حداقل بازده خالص |
|---|---:|
| 1h | 10% |
| 4h | 15% |
| 24h | 25% |
| 3d | 40% |
| 7d | 60% |

`y_major_move=1` وقتی net به آستانهٔ مثبت افق برسد؛ در غیر این صورت صفر است. شکست نامطلوب جداگانه ثبت می‌شود: `net <= -2%` یعنی `adverse_failure=1` و `stage3_result=fake`.

موارد pending، missing، late_observation، unresolved، جهت نامشخص، هزینه/بازده نامعتبر و resolve قبل از due قابل آموزش نیستند.

## Featureها

ویژگی‌ها از snapshot لحظهٔ مشاهده استخراج می‌شوند: rank، base_rank، score، coverage، candidate_count، components، phase، verified، pattern، market_regime و feature_snapshot_json. کلیدهای outcome، return، MFE/MAE، label و زمان حل نتیجه از featureها حذف می‌شوند.

`observed_ts` زمان مشاهده و `label_end_ts` زمان واقعی resolve است. قبل از آموزش، availability زمانی تک‌تک featureهای مشتق‌شده باید ممیزی شود؛ نام‌گذاری یا حذف کلید به‌تنهایی اثبات عدم leakage نیست.

## خروجی هر نمونه

`snapshot_id, sighting_id, outcome_id, symbol, direction, horizon, observed_ts, label_end_ts, features, y_profitability, y_major_move, adverse_failure, stage3_result, net_return_pct`

## CLI

```bash
python -m pytest -q
python tools/build_radar_dataset.py /path/to/data/storm_learning.sqlite3 --output reports/summary.json
python tools/build_radar_dataset.py /path/to/data/storm_learning.sqlite3 --horizon 24h --include-samples --output reports/h24.json
```

خروجی `not_ready` به معنی کمبود جدول یا نمونهٔ واجد شرایط است و نباید با دادهٔ ساختگی یا شل‌کردن gateها پنهان شود.
