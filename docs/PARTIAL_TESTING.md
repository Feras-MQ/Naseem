# Test the available parts in stages

The team can prepare the software now and later test **SGP30 alone**, then
**SGP30 + PMS7003**, without BME280 or a display. These are partial tests, not a
complete or calibrated air-quality monitor.

**The dust adapter supports PMS7003 only.** A part described simply as a “dust
sensor” is not enough to select it. Confirm its exact model before using this
adapter. MQ-7 acquisition, heater control and calibration are **not implemented**;
keep MQ-7 disconnected from this test even if it has arrived.

## 1. Try the software without connecting anything

From the project folder, with Python 3.10+ installed:

```sh
python scripts/start.py simulate --sensors sgp30 --scenario mixed --samples 72 --db data/sgp30-sim.sqlite3 --jsonl data/sgp30-sim.jsonl --verbose
python scripts/start.py inspect --db data/sgp30-sim.sqlite3 --limit 5
python scripts/start.py export --db data/sgp30-sim.sqlite3 --csv data/sgp30-sim.csv
```

To simulate the two supported sensors instead:

```sh
python scripts/start.py simulate --sensors sgp30-pms7003 --scenario mixed --samples 72 --db data/sgp30-pms-sim.sqlite3 --jsonl data/sgp30-pms-sim.jsonl --verbose
```

On Windows, `py` can replace `python`, or use `Start-Naseem.cmd` followed by the
arguments after `scripts/start.py`. Use fresh output names when repeating the
examples. Keep simulated and future hardware recordings in separate databases.

All these packets remain labelled **synthetic**. Disabled sensor states are
`missing` and their values are `null`, not zero. The terminal shows each status,
data quality and explanation; `inspect` reads saved history and CSV opens in a
spreadsheet. No physical display, USB device or database server is required.

Expected behavior:

| Available signals | Expected interpretation |
|---|---|
| Sensor still warming up | `UNKNOWN / WARMING_UP`, unless another fresh signal supports WATCH/HIGH |
| Available signals below the illustrative rules | `UNKNOWN / PARTIAL`; missing channels prevent NORMAL |
| A fresh available signal reaches a rule or trend | `WATCH` or `HIGH`, with incomplete quality still shown |
| All enabled sensors absent | `UNKNOWN / MISSING` |

SGP30 provides TVOC and an **eCO2 estimate**, not a direct CO2 measurement.
Humidity compensation is not implemented, including in these tests without
BME280. Startup readiness does not establish calibration or a stable baseline.

## 2. Check that the firmware compiles

With the existing PlatformIO toolchain installed, run from the project root:

```sh
pio run -d firmware -e esp32-sgp30-compile-check
pio run -d firmware -e esp32-sgp30-pms7003-compile-check
```

Both targets keep BME280, ILI9341/display and MQ-7 disabled. They use explicitly
marked **arbitrary compiler-test pins**, not the team's wiring. Their upload
script rejects upload/program targets. A successful build checks software and
library compatibility; it does not verify a board or authorize flashing.

`NASEEM_SENSOR_COMPILE_FIXTURE=1` is separate from, and cannot be combined with,
`NASEEM_VERIFIED_WIRING=1`. The shared `[partial_sgp30]` section supplies partial
sensor choices without claiming a board or pinout is verified.

## 3. Prepare a reviewed hardware configuration later

Before enabling physical operation, have the team confirm:

- ESP32 board/model/revision and the matching PlatformIO target. The current pin
  guard supports the classic ESP32 family; other variants need a separate review.
- SGP30 breakout identity, supply requirements and actual I2C pull-up/logic levels.
- Dust-sensor model, connector orientation, power and UART logic levels. Only a
  confirmed PMS7003 can use this dust adapter.
- Actual I2C SDA/SCL pins, plus UART RX/TX pins if PMS7003 is included; check board
  restrictions and collisions. A breakout's “5V” label does not prove safe ESP32
  signal levels. Do not infer wiring from compiler fixtures.

Then create a **separate reviewed local environment based on the dry scaffold**.
Do not extend a `*-compile-check` environment, relabel its pins as verified, or
remove its upload guard to make it flashable. The reviewed environment must name
its actual board and every active-bus pin explicitly, enable `NASEEM_PARTIAL_TEST`
and SGP30, and keep BME280, ILI9341 and MQ-7 off. Enable PMS7003 only in the
confirmed two-sensor configuration. Set the wiring-verification flag only after
that review; fixture mode must be off.

Planning record — fill these from the physical parts, not from example values:

| Item | Team's confirmed value |
|---|---|
| ESP32 board/revision and PlatformIO target | To confirm |
| SGP30 breakout and power/logic review | To confirm |
| I2C SDA / SCL | To confirm |
| Dust model and connector/power/logic review | To confirm before adding PMS |
| UART RX / TX, if PMS7003 | To confirm |
| Configuration reviewed by / date | To record |

There is deliberately no ready-to-flash wiring preset here. See
[hardware handoff](HARDWARE_HANDOFF.md) and [sensor references](SENSOR_SOURCES.md).

## 4. Staged USB testing, with no display

After the correct configuration has been reviewed and flashed by the team:

1. Start with SGP30 alone. Run the optional USB setup from
   [the quick start](QUICK_START.md), then `python scripts/start.py ports`.
   Port listing does not open a device or establish its identity.
2. Identify the actual port and close other serial monitors. Replace the
   placeholder below; do not type it as a real port:

   ```sh
   python scripts/start.py serial --port CONFIRMED_PORT --db data/sgp30-test.sqlite3 --samples 12 --verbose
   ```

3. Observe warm-up and subsequent readings in the terminal. Inspect/export the
   same database afterward. Ctrl+C stops recording if needed. Opening USB may
   reset the ESP32, which restarts warm-up. No automatic reconnect is performed.
4. Only after SGP30 works, repeat with a separately reviewed SGP30 + PMS7003
   configuration and a new hardware database. Check missing/error handling and
   recorded timestamps as well as available readings. Power down before changing
   wiring. Host disconnect/reboot tests can follow once the electrical setup is
   confirmed.

Use ordinary ambient air. **Do not generate smoke, CO, dust clouds or chemical
exposures to trigger a result.** Use the synthetic scenarios for WATCH/HIGH
examples. Keep certified alarms in service; these tests do not establish safety
or measurement accuracy.

## بالعربي — الخطوات المختصرة

1. تقدرون تجربون البرنامج الآن بدون توصيل أي قطعة: شغّلوا أمر المحاكاة فوق
   مع `--sensors sgp30`، أو `--sensors sgp30-pms7003` لتجربة الحساسين.
   البيانات مولدة للتجربة، وتنحفظ في SQLite وCSV.
2. ما تحتاجون شاشة؛ النتائج وأسبابها تظهر في التيرمنال. القنوات الناقصة تظل
   `missing` وقيمها `null`. ظهور `UNKNOWN / PARTIAL` طبيعي في الاختبار الجزئي،
   وما يعني أن الحساس الموجود خربان. الإحماء له حالة مستقلة.
3. حساس الغبار المدعوم هو **PMS7003 فقط**. نحتاج التأكد من موديل القطعة،
   لوحة ESP32 وSGP30، أسماء المنافذ والفولتية قبل التوصيل. منافذ اختبارات
   التجميع في الكود ليست مخطط توصيل لكم، وهذه الملفات تمنع الرفع للجهاز.
4. بعد مراجعة القطع والتوصيل، جهّزوا إعدادًا محليًا منفصلًا بالقيم الفعلية،
   ثم اختبروا SGP30 عبر USB أولًا، وبعده أضيفوا PMS7003 إن تأكد موديله.
   لا توصلون BME280 أو الشاشة أو MQ-7 في هذه المرحلة.
5. **MQ-7 غير جاهز برمجيًا**: التسخين والقراءة والمعايرة لم تُنفّذ بعد.
   وقراءة eCO2 من SGP30 تقديرية وليست قياس CO2 مباشرًا. لا تستخدمون دخانًا أو
   غازات أو تعرّضًا ضارًا لاختبار المشروع؛ جرّبوا الحالات المرتفعة بالمحاكاة.
