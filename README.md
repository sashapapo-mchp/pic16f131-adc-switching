
# pic16f13145-adc-switch-test

8-channel I2C ADC peripheral on PIC16F13145.

## What It Does

1. **Continuously scans** 8 analog inputs (0-3.3V full-scale, VDD reference)
   using a fast ADC path with VSS discharge between channels to eliminate
   crosstalk
2. **Applies per-channel scale factors** to convert raw 10-bit ADC counts to
   millivolts, accounting for external voltage dividers
3. **Serves results over I2C** as a register-mapped slave peripheral (address
   0x0A) -- an I2C host can burst-read all 8 scaled or raw values, and write
   custom scale factors at runtime
4. **Double-buffers ADC data** so the I2C-visible snapshot is frozen during a
   transaction -- the host always gets a coherent set from one scan cycle
5. **Logs to UART** every ~2 seconds with per-channel voltage readings and
   microsecond-resolution timing instrumentation (conversion time, channel
   switch overhead, total scan time)

## Hardware

| Parameter | Value |
|-----------|-------|
| MCU       | PIC16F13145 (14-pin) |
| Clock     | 32 MHz HFINTOSC |
| VDD       | 3.3V |
| ADC       | 10-bit, FOSC/16 (0.5us TAD), 3us acquisition, VSS discharge |
| I2C       | Slave, address **0x0A** (7-bit), SDA=RB4, SCL=RB6 |
| UART      | 9600 baud 8N1, TX=RC5, RX=RC4 |

### Pin Map

```
            PIC16F13145
          +--------------+
    VDD --|1  VDD  VSS 14|-- VSS
 CH0 RA0--|2  RA0  RA1  13|-- RA1 CH1
 CH2 RA2--|3  RA2  RA2  12|-- RA5 CH3
     RA3--|4  RA3  RB4  11|-- RB4 I2C SDA
 CH4 RC0--|5  RC0  RB6  10|-- RB6 I2C SCL
 CH5 RC1--|6  RC1  RC5   9|-- RC5 UART TX
 CH6 RC2--|7  RC2  RC4   8|-- RC4 UART RX
 CH7 RC3--|8  RC3        7|
          +--------------+
```

### Pin Assignments

| Pin | Function        | Peripheral   | Direction | Notes |
|-----|-----------------|--------------|-----------|-------|
| RA0 | ADC CH0 (ANA0)  | ADC          | Input     | Analog, 0-3.3V |
| RA1 | ADC CH1 (ANA1)  | ADC          | Input     | Analog, 0-3.3V |
| RA2 | ADC CH2 (ANA2)  | ADC          | Input     | Analog, 0-3.3V |
| RA5 | ADC CH3 (ANA5)  | ADC          | Input     | Analog, 0-3.3V |
| RC0 | ADC CH4 (ANC0)  | ADC          | Input     | Analog, 0-3.3V |
| RC1 | ADC CH5 (ANC1)  | ADC          | Input     | Analog, 0-3.3V |
| RC2 | ADC CH6 (ANC2)  | ADC          | Input     | Analog, 0-3.3V |
| RC3 | ADC CH7 (ANC3)  | ADC          | Input     | Analog, 0-3.3V |
| RB4 | SDA             | MSSP1 (I2C)  | Bidir     | Open-drain, needs pull-up |
| RB6 | SCL             | MSSP1 (I2C)  | Bidir     | Open-drain, needs pull-up |
| RC4 | RX              | EUSART1      | Input     | 9600 baud 8N1 |
| RC5 | TX              | EUSART1      | Output    | 9600 baud 8N1 |
| RA3 | —               | —            | —         | MCLR / unused |

## I2C Interface

The device behaves like a standard I2C ADC peripheral with a register pointer
and auto-increment. See [register_map.md](register_map.md) for the full
register map, protocol details, and host usage examples.

### Register Summary

| Address   | Name      | R/W | Description |
|-----------|-----------|-----|-------------|
| 0x00      | DEVICE_ID | R   | Returns 0x13 |
| 0x01      | STATUS    | R   | bit0: data ready |
| 0x02      | NUM_CH    | R   | Returns 8 |
| 0x10-0x1F | CHx_DATA  | R   | Scaled millivolts, 16-bit big-endian x8 |
| 0x20-0x2F | CHx_RAW   | R   | Raw 10-bit ADC counts, 16-bit big-endian x8 |
| 0x40-0x4F | CHx_SCALE | R/W | Scale factors, 16-bit big-endian x8 |

### Data Consistency

ADC results are double-buffered. The I2C-visible snapshot is frozen for the
entire duration of an I2C transaction (start to stop). The host always reads a
coherent set of values from a single scan cycle.

### Scale Factors

Each channel has a 16-bit scale factor (default 3300 = 3.3V full-scale with no
external divider). The firmware computes: `mV = raw * scale / 1023`.

To account for a voltage divider, write: `scale = 3300 * (R1 + R2) / R2`

| Divider     | Scale | Max Measurable |
|-------------|-------|----------------|
| None        | 3300  | 3.3V |
| 2.2k / 3.3k | 5500  | 5.5V |
| 6.8k / 3.3k | 10100 | 10.1V |
| 10k / 3.3k  | 13300 | 13.3V |

## UART Debug Logging

UART outputs debug data at 9600 baud every ~2 seconds. Connect a terminal to
RC5/TX to view. The output includes per-channel voltage, raw ADC count, and
timing instrumentation:

```
=== I2C ADC Peripheral ===
I2C addr: 0x0A | 8ch | 0-3.3V

CH0: 1.234V (382) conv:20us
CH1: 0.891V (276) conv:19us sw:1us
CH2: 2.105V (652) conv:20us sw:1us
CH3: 1.650V (511) conv:20us sw:1us
CH4: 1.200V (372) conv:19us sw:1us
CH5: 0.876V (271) conv:20us sw:1us
CH6: 0.590V (183) conv:20us sw:1us
CH7: 0.401V (124) conv:19us sw:1us
Total scan: 163us
```

| Field | Meaning |
|-------|---------|
| `conv` | Time for VSS discharge + channel conversion (us) |
| `sw`   | Channel switch overhead between previous conv end and current conv start (us) |
| `Total scan` | Wall-clock time for all 8 channels (us) |

Timing uses TMR0 configured as a free-running 1 us/tick 16-bit counter
(HFINTOSC 32 MHz / prescaler 1:32).

## Aardvark Scripts

Python scripts for Total Phase Aardvark I2C adapter in [scripts/](scripts/):

| Script | Purpose |
|--------|---------|
| `aardvark_read_adc.py`   | Read all ADC values, raw counts, and scale factors |
| `aardvark_write_scale.py` | Write per-channel scale factors |

```bash
# Scan bus for devices
python scripts/aardvark_read_adc.py --scan

# Read all values
python scripts/aardvark_read_adc.py

# Continuous polling every 2 seconds
python scripts/aardvark_read_adc.py --loop 2

# Set CH0 scale factor
python scripts/aardvark_write_scale.py --ch 0 --scale 13300

# Set all 8 scale factors at once
python scripts/aardvark_write_scale.py --all 3300,3300,3300,3300,3300,3300,3300,3300
```

## Structure

| Path | Purpose |
|------|---------|
| `My_MCC_Config/mcc/main.c` | Application code (ADC scan, I2C callback, register map) |
| `My_MCC_Config/mcc/mcc_generated_files/` | MCC Melody generated drivers |
| `register_map.md` | Full I2C register map documentation |
| `scripts/` | Aardvark host-side Python scripts |
| `_build` | [CMake build tree](https://cmake.org/cmake/help/latest/manual/cmake.1.html#introduction-to-cmake-buildsystems), can be deleted |
| `cmake` | Generated [CMake](https://cmake.org/) files |
| `.vscode` | [VSCode](https://code.visualstudio.com/docs/getstarted/settings) workspace settings |
| `out` | Final build artifacts |
