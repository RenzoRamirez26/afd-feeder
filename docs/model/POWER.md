# Power budget

Written by `docs/model/power_budget.py` (`make power`). **Nothing here is measured.** The design record, the options rejected and the switch's circuit are in [`docs/design/power.md`](../design/power.md).

The requirement is 7 days between charges. On the 2,600 mAh pack that allows 13.9 mA on average. The firmware as it is draws about 70 mA and lasts about 1.4 days (0.7 to 2.6).

## 1. Firmware alone, on board Rev E, 2,600 mAh

| Case | Battery mA: low / typical / high | Days: best / typical / worst |
|---|---|---|
| Firmware today | 40 / 70 / 122 | 2.6 / 1.4 / 0.7 |
| Wi-Fi up, 80 MHz, scale and servo off | 29 / 45 / 76 | 3.6 / 2.1 / 1.1 |
| Wi-Fi up, automatic light sleep | 15 / 28 / 55 | 6.6 / 3.4 / 1.6 |
| Deep sleep, page never up | 14 / 25 / 50 | 7.4 / 3.8 / 1.7 |

## 2. What stays on in deep sleep (typical, at the battery)

| Part | mA |
|---|---|
| TMC2208 motor supply, driver disabled | 7.00 |
| Two A3144 Hall switches | 7.00 |
| DevKit's own regulator, LED and USB chip | 5.56 |
| FS90MG servo, no signal | 3.18 |
| DS3231 module with its LED | 1.19 |
| D24V22F5 regulator, no load | 1.00 |
| TMC2208 logic supply | 0.40 |
| Battery divider, 133 kOhm | 0.06 |
| **Total** | **25.4** |

## 3. A power switch run by the clock, 2,600 mAh

Days, typical (worst), with the firmware awake at today's draw.

| Page is up | Regulator switched off only | Whole battery switched off |
|---|---|---|
| feedings and the button only (0.2 h a day) | 12 (7.3) | 87 (47) |
| plus 30 minutes a day (0.8 h a day) | 10.0 (5.9) | 32 (17) |
| plus 2 hours a day (2.2 h a day) | 7.3 (4.1) | 14 (7.2) |
| 08:00 to 17:00 on weekdays (6.6 h a day) | 3.9 (2.1) | 4.9 (2.5) |

Off, the regulator-only switch still draws about 7.2 mA (the stepper driver is fed straight from the battery); the whole-battery switch about 0.17 mA, half of it the pack's own loss.

## 4. Packs, with the whole battery switched off between wake-ups

Days, typical (worst), firmware awake at today's draw.

| Pack | mAh | Size, mm | Mass | Price | feedings and the button only | plus 30 minutes a day | plus 2 hours a day | 08:00 to 17:00 on weekdays |
|---|---|---|---|---|---|---|---|---|
| Tenergy AT31004, 2S1P (now) | 2,600 | 67 x 37 x 21 | 99 g | $44.99 | 87 (47) | 32 (17) | 14 (7.2) | 4.9 (2.5) |
| Tenergy 31005, 2S2P | 5,200 | 72 x 70 x 20 | 190 g | $73.95 | 174 (93) | 65 (34) | 28 (14) | 9.8 (5.0) |
| **Tenergy 31031, 2S3P** | 7,800 | 109 x 70 x 19 | 266 g | $89.99 | 260 (140) | 97 (51) | 42 (22) | 15 (7.5) |
| Tenergy 31577, 2S4P | 10,400 | 68 x 56 x 56 | 370 g | $113.99 | 347 (186) | 130 (68) | 56 (29) | 20 (10) |

With the firmware's awake draw trimmed (80 MHz, a loop that rests), the chosen pack on the working-day plan lasts 23 days (12 worst).

## 5. The switch's bias currents

| Battery | Off: battery uA | Off: Q5 gain | Wake: gate volts | Wake: Q4 gain | Held by GPIO: Q4 gain (nominal / minimum output) | Alarm pin if Q5's base opens |
|---|---|---|---|---|---|---|
| 6.0 V | 71 | 7.1 | -5.41 | 8.2 | 8.4 / 16.3 | 1.91 V |
| 7.4 V | 88 | 6.4 | -6.68 | 7.3 | 10.4 / 20.2 | 2.36 V |
| 8.4 V | 100 | 6.2 | -7.59 | 6.9 | 11.9 / 22.9 | 2.68 V |

Gain is collector current over base current. A 2N3904's own gain is at least 40 at these currents (datasheet, recalled), so a figure under 30 keeps it switched fully on; the margin is thinnest when the GPIO alone holds it. The alarm pin's limit is 5.5 V.

## Inputs

| Part and state | Rail | mA: low / typ / high | Kind | Source |
|---|---|---|---|---|
| ESP32, Wi-Fi up, 240 MHz, loop never rests | 3V3 | 30 / 50 / 68 | datasheet, read | Espressif ESP32 datasheet, power modes table: modem sleep at 240 MHz is 30 to 68 mA. arduino-esp32 turns modem sleep on by default in station mode (WiFiGeneric.cpp). The typical figure is a guess inside that range |
| ESP32, Wi-Fi up, 80 MHz, loop rests | 3V3 | 20 / 25 / 31 | datasheet, read | Espressif ESP32 datasheet, power modes table: modem sleep at 80 MHz is 20 to 31 mA |
| ESP32, Wi-Fi up, automatic light sleep | 3V3 | 2.2 / 3.3 / 6 | datasheet, read | Espressif low-power Wi-Fi guide: 3.34 mA at DTIM 1, measured on a bare module in a shielded box. Needs a build with power management on, which the Arduino core's is not |
| ESP32 in deep sleep | 3V3 | 0.01 / 0.01 / 0.15 | datasheet, read | Espressif ESP32 datasheet: 10 uA |
| Two A3144 Hall switches | 3V3 | 6 / 8.8 / 18 | datasheet, read | Allegro A3141-4 datasheet: 4.4 typ, 9.0 max mA each, given at 8 V. Its supply range is 4.5 to 24 V and the board gives them 3.3 V, so the low figure is a guess |
| HX711 and the load cell's bridge | 3V3 | 3 / 4.5 / 5.5 | datasheet, recalled | Avia HX711 datasheet (1.5 mA) plus about 3 V across a 1 kOhm bridge |
| HX711 powered down | 3V3 | 0 / 0.001 / 0.01 | datasheet, recalled | Avia HX711 datasheet: under 1 uA |
| DS3231 module with its LED | 3V3 | 0.2 / 1.5 / 3 | guess | DS3231 datasheet for the chip (0.2 mA); the ZS-042 module's LED is a guess |
| TMC2208 logic supply | 3V3 | 0.1 / 0.5 / 1.5 | guess | small; not found in the datasheet |
| TMC2208 motor supply, driver disabled | VBAT | 4 / 7 / 10 | datasheet, read | Trinamic TMC2202/2208/2224 datasheet rev 1.14, section 18.2: 7 typ, 10 max mA with the driver disabled, given at 24 V. The TMC2208 has no standby pin. The low figure is a guess |
| DevKit's own regulator, LED and USB chip | 5V | 4 / 7 / 14 | datasheet, recalled | AMS1117 datasheet (5 typ, 11 max mA) plus the LED; DevKit copies differ |
| FS90MG servo, signal held | 5V | 4 / 6 / 20 | guess | the maker lists no idle current |
| FS90MG servo, no signal | 5V | 2 / 4 / 8 | guess | the maker lists no idle current |
| D24V22F5 regulator, no load | VBAT | 0.5 / 1 / 2 | datasheet, read | Pololu item 2858: about 1 mA with no load; 5 to 10 uA per volt with EN held low |
| Battery divider, 133 kOhm | VBAT | 0.045 / 0.056 / 0.063 | calculated | 6.0, 7.4 and 8.4 V over R1 + R2 |
| DRV8874 asleep | VBAT | 0.001 / 0.002 / 0.02 | datasheet, recalled | TI DRV8874 datasheet |

- Buck efficiency at light load: 0.90 / 0.85 / 0.80 (best, typical, worst). Pololu gives 85 to 95 % typical and no light-load figure: a guess.
- Usable share of the label capacity above the 6.6 V lockout: 0.95 / 0.90 / 0.80. No discharge curve was read: a guess.
- One round takes 2.5 / 5 / 8 mAh from the battery; 3 rounds, 4 feedings a week (`config.h`). The motors are under 2 % of the budget.
- The pack's own loss while off: 0.03 / 0.08 / 0.15 mA: a guess. Past about 60 days it sets the answer, so read longer figures as "months".
- Pack sizes, masses and prices are from the sellers' pages, read on 2026-12-04.
