# I2C ADC Peripheral — Register Map

**Device:** PIC16F13145 Voltage Monitor  
**I2C Address:** 0x0A (7-bit)  
**Bus Speed:** Standard (100 kHz) / Fast (400 kHz) with clock stretching  
**Pins:** SDA = RB4, SCL = RB6  

---

## Register Summary

| Address     | Name          | R/W | Reset  | Description                          |
|-------------|---------------|-----|--------|--------------------------------------|
| 0x00        | DEVICE_ID     | R   | 0x13   | Device identifier                    |
| 0x01        | STATUS        | R   | 0x00   | Status flags                         |
| 0x02        | NUM_CH        | R   | 0x08   | Number of ADC channels               |
| 0x03        | —             | —   | —      | Reserved                             |
| 0x10–0x1F   | CHx_DATA      | R   | 0x0000 | Scaled millivolt readings (x8)       |
| 0x20–0x2F   | CHx_RAW       | R   | 0x0000 | Raw 10-bit ADC counts (x8)           |
| 0x40–0x4F   | CHx_SCALE     | R/W | 0x0CE4 | Scale factors (x8), default 3300     |

---

## Register Details

### 0x00 — DEVICE_ID (Read-only)

| Bit 7 | Bit 6 | Bit 5 | Bit 4 | Bit 3 | Bit 2 | Bit 1 | Bit 0 |
|-------|-------|-------|-------|-------|-------|-------|-------|
| 0     | 0     | 0     | 1     | 0     | 0     | 1     | 1     |

Always returns **0x13**. Can be used to verify device presence on the bus.

### 0x01 — STATUS (Read-only)

| Bit 7 | Bit 6 | Bit 5 | Bit 4 | Bit 3 | Bit 2 | Bit 1 | Bit 0   |
|-------|-------|-------|-------|-------|-------|-------|---------|
| —     | —     | —     | —     | —     | —     | —     | DRDY    |

- **DRDY** (bit 0): Data Ready. Set to 1 after the first ADC scan completes. Remains 1 thereafter.

### 0x02 — NUM_CH (Read-only)

Returns the number of active ADC channels: **8**.

### 0x10–0x1F — CHx_DATA (Read-only, 16-bit big-endian)

Scaled ADC readings in millivolts. Each channel occupies 2 bytes (high byte first).

| Address | Name       | Description                    |
|---------|------------|--------------------------------|
| 0x10    | CH0_DATA_H | Channel 0 scaled mV, high byte |
| 0x11    | CH0_DATA_L | Channel 0 scaled mV, low byte  |
| 0x12    | CH1_DATA_H | Channel 1 scaled mV, high byte |
| 0x13    | CH1_DATA_L | Channel 1 scaled mV, low byte  |
| 0x14    | CH2_DATA_H | Channel 2 scaled mV, high byte |
| 0x15    | CH2_DATA_L | Channel 2 scaled mV, low byte  |
| 0x16    | CH3_DATA_H | Channel 3 scaled mV, high byte |
| 0x17    | CH3_DATA_L | Channel 3 scaled mV, low byte  |
| 0x18    | CH4_DATA_H | Channel 4 scaled mV, high byte |
| 0x19    | CH4_DATA_L | Channel 4 scaled mV, low byte  |
| 0x1A    | CH5_DATA_H | Channel 5 scaled mV, high byte |
| 0x1B    | CH5_DATA_L | Channel 5 scaled mV, low byte  |
| 0x1C    | CH6_DATA_H | Channel 6 scaled mV, high byte |
| 0x1D    | CH6_DATA_L | Channel 6 scaled mV, low byte  |
| 0x1E    | CH7_DATA_H | Channel 7 scaled mV, high byte |
| 0x1F    | CH7_DATA_L | Channel 7 scaled mV, low byte  |

**Formula:** `mV = raw_adc * scale_factor / 1023`

Values are frozen (not updated) during an active I2C transaction to ensure read consistency.

### 0x20–0x2F — CHx_RAW (Read-only, 16-bit big-endian)

Raw 10-bit ADC conversion results (0–1023). Each channel occupies 2 bytes (high byte first).

| Address | Name      | Description                   |
|---------|-----------|-------------------------------|
| 0x20    | CH0_RAW_H | Channel 0 raw ADC, high byte  |
| 0x21    | CH0_RAW_L | Channel 0 raw ADC, low byte   |
| 0x22    | CH1_RAW_H | Channel 1 raw ADC, high byte  |
| 0x23    | CH1_RAW_L | Channel 1 raw ADC, low byte   |
| 0x24    | CH2_RAW_H | Channel 2 raw ADC, high byte  |
| 0x25    | CH2_RAW_L | Channel 2 raw ADC, low byte   |
| 0x26    | CH3_RAW_H | Channel 3 raw ADC, high byte  |
| 0x27    | CH3_RAW_L | Channel 3 raw ADC, low byte   |
| 0x28    | CH4_RAW_H | Channel 4 raw ADC, high byte  |
| 0x29    | CH4_RAW_L | Channel 4 raw ADC, low byte   |
| 0x2A    | CH5_RAW_H | Channel 5 raw ADC, high byte  |
| 0x2B    | CH5_RAW_L | Channel 5 raw ADC, low byte   |
| 0x2C    | CH6_RAW_H | Channel 6 raw ADC, high byte  |
| 0x2D    | CH6_RAW_L | Channel 6 raw ADC, low byte   |
| 0x2E    | CH7_RAW_H | Channel 7 raw ADC, high byte  |
| 0x2F    | CH7_RAW_L | Channel 7 raw ADC, low byte   |

### 0x40–0x4F — CHx_SCALE (Read/Write, 16-bit big-endian)

Per-channel scale factors used in the millivolt conversion. Writing these registers recalibrates the corresponding channel output. Default: **3300** (0x0CE4) = 3.3V full-scale with no external divider.

| Address | Name        | Description                     |
|---------|-------------|---------------------------------|
| 0x40    | CH0_SCALE_H | Channel 0 scale factor, high    |
| 0x41    | CH0_SCALE_L | Channel 0 scale factor, low     |
| 0x42    | CH1_SCALE_H | Channel 1 scale factor, high    |
| 0x43    | CH1_SCALE_L | Channel 1 scale factor, low     |
| 0x44    | CH2_SCALE_H | Channel 2 scale factor, high    |
| 0x45    | CH2_SCALE_L | Channel 2 scale factor, low     |
| 0x46    | CH3_SCALE_H | Channel 3 scale factor, high    |
| 0x47    | CH3_SCALE_L | Channel 3 scale factor, low     |
| 0x48    | CH4_SCALE_H | Channel 4 scale factor, high    |
| 0x49    | CH4_SCALE_L | Channel 4 scale factor, low     |
| 0x4A    | CH5_SCALE_H | Channel 5 scale factor, high    |
| 0x4B    | CH5_SCALE_L | Channel 5 scale factor, low     |
| 0x4C    | CH6_SCALE_H | Channel 6 scale factor, high    |
| 0x4D    | CH6_SCALE_L | Channel 6 scale factor, low     |
| 0x4E    | CH7_SCALE_H | Channel 7 scale factor, high    |
| 0x4F    | CH7_SCALE_L | Channel 7 scale factor, low     |

**Computing scale factors for voltage dividers:**  
`scale = 3300 * (R1 + R2) / R2`

| Divider Example     | Scale  | Max Measurable |
|---------------------|--------|----------------|
| No divider (direct) | 3300   | 3.3V           |
| 2.2k / 3.3k        | 5500   | 5.5V           |
| 6.8k / 3.3k        | 10100  | 10.1V          |
| 10k / 3.3k         | 13300  | 13.3V          |

---

## Channel-to-Pin Mapping

| Channel | Register Offset | ADC Pin | Port Pin |
|---------|-----------------|---------|----------|
| CH0     | +0x00           | ANA0    | RA0      |
| CH1     | +0x02           | ANA1    | RA1      |
| CH2     | +0x04           | ANA2    | RA2      |
| CH3     | +0x06           | ANA5    | RA5      |
| CH4     | +0x08           | ANC0    | RC0      |
| CH5     | +0x0A           | ANC1    | RC1      |
| CH6     | +0x0C           | ANC2    | RC2      |
| CH7     | +0x0E           | ANC3    | RC3      |

---

## I2C Protocol

### Reading a Register

Standard I2C register read with repeated start:

```
[S] [0x0A W] [ACK] [reg_addr] [ACK] [Sr] [0x0A R] [ACK] [data_H] [ACK] [data_L] [NACK] [P]
```

1. Start + write address (0x14)
2. Send register address byte
3. Repeated start + read address (0x15)
4. Read N bytes (auto-increment), NACK last byte
5. Stop

### Writing a Register

```
[S] [0x0A W] [ACK] [reg_addr] [ACK] [data_H] [ACK] [data_L] [ACK] [P]
```

1. Start + write address (0x14)
2. Send register address byte
3. Send data bytes (auto-increment)
4. Stop

### Burst Read Example (all 8 scaled mV values)

```
[S] [0x0A W] [ACK] [0x10] [ACK] [Sr] [0x0A R] [ACK] [16 bytes...] [NACK] [P]
```

Reads 16 bytes starting at 0x10 to get all 8 channels in one transaction.
All values are consistent (snapshot is frozen for the duration of the read).

---

## Host Usage Examples

### Linux (i2c-tools)

```bash
# Read device ID
i2cget -y 1 0x0A 0x00

# Read CH0 scaled mV (2 bytes)
i2ctransfer -y 1 w1@0x0A 0x10 r2

# Read all 8 scaled mV values (16 bytes)
i2ctransfer -y 1 w1@0x0A 0x10 r16

# Read all 8 raw ADC values (16 bytes)
i2ctransfer -y 1 w1@0x0A 0x20 r16

# Write CH0 scale factor to 5500 (0x157C)
i2ctransfer -y 1 w3@0x0A 0x40 0x15 0x7C

# Write all 8 scale factors (16 bytes starting at 0x40)
i2ctransfer -y 1 w17@0x0A 0x40 0x0C 0xE4 0x0C 0xE4 ...
```

### Arduino / C

```c
#include <Wire.h>
#define ADC_ADDR 0x0A

uint16_t read_channel_mv(uint8_t ch) {
    Wire.beginTransmission(ADC_ADDR);
    Wire.write(0x10 + ch * 2);       // register pointer
    Wire.endTransmission(false);      // repeated start
    Wire.requestFrom(ADC_ADDR, 2);
    uint16_t val = (uint16_t)Wire.read() << 8;
    val |= Wire.read();
    return val;                       // millivolts
}

void write_scale(uint8_t ch, uint16_t scale) {
    Wire.beginTransmission(ADC_ADDR);
    Wire.write(0x40 + ch * 2);       // register pointer
    Wire.write(scale >> 8);          // high byte
    Wire.write(scale & 0xFF);        // low byte
    Wire.endTransmission();
}
```

---

## Timing and Performance

| Parameter              | Value                |
|------------------------|----------------------|
| ADC scan (8 channels)  | ~160 us              |
| ADC TAD                | 0.5 us (FOSC/16)    |
| Acquisition time       | 3 us (6 TAD)         |
| Snapshot update rate    | Continuous (~6 kHz)  |
| I2C clock stretching   | ~10-50 us per byte   |
| UART debug interval    | ~2 seconds           |

Data consistency: the ADC snapshot is frozen for the entire duration of an I2C
transaction (from start to stop condition). The host always reads a coherent
set of values from a single ADC scan cycle.
