"""
Aardvark I2C — Read all ADC values from PIC16F13145 I2C ADC Peripheral.

Reads device ID, status, all 8 scaled mV values, and all 8 raw ADC counts.

Usage:
    python aardvark_read_adc.py [--port PORT] [--bitrate BITRATE] [--loop SECONDS]
    python aardvark_read_adc.py --scan         # scan bus for devices
"""

import sys
import argparse
from array import array

try:
    from aardvark_py import *
except ImportError:
    print("Error: aardvark_py module not found.")
    print("Install from: https://www.totalphase.com/products/aardvark-software-api/")
    sys.exit(1)

SLAVE_ADDR   = 0x0A
REG_DEVICE_ID = 0x00
REG_STATUS    = 0x01
REG_NUM_CH    = 0x02
REG_DATA_BASE = 0x10
REG_RAW_BASE  = 0x20
REG_SCALE_BASE = 0x40
NUM_CHANNELS  = 8


def bus_scan(handle):
    """Scan I2C bus for responding devices."""
    print("Scanning I2C bus (0x08-0x77)...")
    found = []
    for addr in range(0x08, 0x78):
        # Write 1 data byte — returns 1 if slave ACKs, negative on NACK
        result = aa_i2c_write(handle, addr, AA_I2C_NO_FLAGS,
                              array('B', [0x00]))
        if result > 0:
            found.append(addr)
    if found:
        print(f"  Found {len(found)} device(s):")
        for addr in found:
            label = " <-- ADC_I2C" if addr == SLAVE_ADDR else ""
            print(f"    0x{addr:02X}{label}")
    else:
        print("  No devices found. Check wiring and pull-ups.")
    if len(found) > 20:
        print("\n  WARNING: Too many devices — likely a bus issue.")
        print("  Check: SDA/SCL not shorted, pull-ups present, device powered.")
    print()
    return found


def i2c_reg_read(handle, reg_addr, num_bytes):
    """Write register pointer (no stop / repeated start), then read num_bytes."""
    # Write register address with no stop (repeated start)
    wr_count = aa_i2c_write(handle, SLAVE_ADDR, AA_I2C_NO_STOP,
                            array('B', [reg_addr]))
    if wr_count < 0:
        print(f"  I2C write error at reg 0x{reg_addr:02X}: {wr_count}")
        return None
    if wr_count == 0:
        # NACK on address — device not responding
        # Free the bus since we held it with NO_STOP
        aa_i2c_free_bus(handle)
        print(f"  I2C NACK writing reg pointer 0x{reg_addr:02X} — device not responding")
        return None

    # Read data bytes
    (count, data) = aa_i2c_read(handle, SLAVE_ADDR, AA_I2C_NO_FLAGS, num_bytes)
    if count < 0:
        print(f"  I2C read error at reg 0x{reg_addr:02X}: {count}")
        return None
    if count != num_bytes:
        print(f"  Warning: expected {num_bytes} bytes, got {count}")
        if count == 0:
            return None
    return data


def read_all(handle):
    """Read and display all registers."""
    # Device ID
    data = i2c_reg_read(handle, REG_DEVICE_ID, 1)
    if data is None:
        print("Cannot communicate with device. Run with --scan to check bus.")
        return None
    dev_id = data[0]
    print(f"Device ID:  0x{dev_id:02X}  {'(OK)' if dev_id == 0x13 else '(UNEXPECTED)'}")

    # Status
    data = i2c_reg_read(handle, REG_STATUS, 1)
    if data is None:
        return None
    status = data[0]
    print(f"Status:     0x{status:02X}  {'Data Ready' if status & 0x01 else 'Not Ready'}")

    # Number of channels
    data = i2c_reg_read(handle, REG_NUM_CH, 1)
    if data is None:
        return None
    print(f"Channels:   {data[0]}")

    # Read all 8 scaled mV values in one burst (16 bytes)
    data = i2c_reg_read(handle, REG_DATA_BASE, NUM_CHANNELS * 2)
    if data is None:
        return None
    print("\n  CH  |  Scaled (mV)  |  Voltage")
    print("------+---------------+---------")
    mv_values = []
    for ch in range(NUM_CHANNELS):
        hi = data[ch * 2]
        lo = data[ch * 2 + 1]
        mv = (hi << 8) | lo
        mv_values.append(mv)
        print(f"  {ch}   |  {mv:5d}        |  {mv / 1000.0:.3f} V")

    # Read all 8 raw ADC values in one burst (16 bytes)
    data = i2c_reg_read(handle, REG_RAW_BASE, NUM_CHANNELS * 2)
    if data is None:
        return None
    print("\n  CH  |  Raw ADC  |  Hex")
    print("------+-----------+------")
    for ch in range(NUM_CHANNELS):
        hi = data[ch * 2]
        lo = data[ch * 2 + 1]
        raw = (hi << 8) | lo
        print(f"  {ch}   |  {raw:4d}     |  0x{raw:03X}")

    # Read all 8 scale factors in one burst (16 bytes)
    data = i2c_reg_read(handle, REG_SCALE_BASE, NUM_CHANNELS * 2)
    if data is None:
        return None
    print("\n  CH  |  Scale Factor")
    print("------+--------------")
    for ch in range(NUM_CHANNELS):
        hi = data[ch * 2]
        lo = data[ch * 2 + 1]
        scale = (hi << 8) | lo
        print(f"  {ch}   |  {scale:5d}")

    print()
    return mv_values


def main():
    parser = argparse.ArgumentParser(description="Read PIC16F13145 I2C ADC Peripheral")
    parser.add_argument("--port", type=int, default=0, help="Aardvark port number (default: 0)")
    parser.add_argument("--bitrate", type=int, default=100, help="I2C bitrate in kHz (default: 100)")
    parser.add_argument("--loop", type=float, default=0, help="Repeat every N seconds (0 = once)")
    parser.add_argument("--scan", action="store_true", help="Scan I2C bus for devices")
    args = parser.parse_args()

    handle = aa_open(args.port)
    if handle < 0:
        print(f"Error: Unable to open Aardvark on port {args.port} ({aa_status_string(handle)})")
        sys.exit(1)

    aa_configure(handle, AA_CONFIG_SPI_I2C)
    aa_i2c_pullup(handle, AA_I2C_PULLUP_BOTH)
    actual_bitrate = aa_i2c_bitrate(handle, args.bitrate)
    aa_i2c_free_bus(handle)
    aa_sleep_ms(50)

    print(f"Aardvark opened on port {args.port}, I2C bitrate: {actual_bitrate} kHz")
    print(f"Target: 0x{SLAVE_ADDR:02X}\n")

    try:
        if args.scan:
            bus_scan(handle)
            return

        if args.loop > 0:
            import time
            while True:
                read_all(handle)
                time.sleep(args.loop)
        else:
            read_all(handle)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        aa_close(handle)


if __name__ == "__main__":
    main()
