"""
Aardvark I2C — Write scale factors to PIC16F13145 I2C ADC Peripheral.

Sets per-channel scale factors so the device reports correct millivolts
accounting for external voltage dividers.

Usage:
    # Set one channel:
    python aardvark_write_scale.py --ch 0 --scale 13300

    # Set multiple channels:
    python aardvark_write_scale.py --ch 0 --scale 13300 --ch 1 --scale 10100

    # Set all 8 channels at once (comma-separated):
    python aardvark_write_scale.py --all 13300,10100,5500,3630,3300,3300,3300,3300

    # Read back current scale factors (verify):
    python aardvark_write_scale.py --read

Scale factor formula:
    mV = raw_adc * scale / 1023
    For voltage divider: scale = 3300 * (R1 + R2) / R2
    No divider (direct): scale = 3300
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

SLAVE_ADDR     = 0x0A
REG_SCALE_BASE = 0x40
REG_DATA_BASE  = 0x10
NUM_CHANNELS   = 8


def i2c_reg_read(handle, reg_addr, num_bytes):
    """Write register pointer (no stop), then read num_bytes."""
    aa_i2c_write(handle, SLAVE_ADDR, AA_I2C_NO_STOP, array('B', [reg_addr]))
    (count, data) = aa_i2c_read(handle, SLAVE_ADDR, AA_I2C_NO_FLAGS, num_bytes)
    if count != num_bytes:
        print(f"  Warning: expected {num_bytes} bytes, got {count}")
    return data


def i2c_reg_write(handle, reg_addr, data_bytes):
    """Write register pointer + data in one transaction."""
    payload = array('B', [reg_addr] + list(data_bytes))
    aa_i2c_write(handle, SLAVE_ADDR, AA_I2C_NO_FLAGS, payload)


def write_scale(handle, ch, scale):
    """Write a 16-bit scale factor for one channel."""
    if scale < 0 or scale > 65535:
        print(f"  Error: scale {scale} out of range (0-65535)")
        return False
    reg_addr = REG_SCALE_BASE + ch * 2
    hi = (scale >> 8) & 0xFF
    lo = scale & 0xFF
    i2c_reg_write(handle, reg_addr, [hi, lo])
    print(f"  CH{ch}: wrote scale = {scale} (0x{scale:04X})")
    return True


def write_all_scales(handle, scales):
    """Write all 8 scale factors in one burst transaction."""
    if len(scales) != NUM_CHANNELS:
        print(f"  Error: expected {NUM_CHANNELS} values, got {len(scales)}")
        return False
    data = []
    for s in scales:
        if s < 0 or s > 65535:
            print(f"  Error: scale {s} out of range (0-65535)")
            return False
        data.append((s >> 8) & 0xFF)
        data.append(s & 0xFF)
    i2c_reg_write(handle, REG_SCALE_BASE, data)
    print("  Wrote all 8 scale factors:")
    for ch, s in enumerate(scales):
        print(f"    CH{ch}: {s}")
    return True


def read_scales(handle):
    """Read and display current scale factors and resulting mV values."""
    # Scale factors
    data = i2c_reg_read(handle, REG_SCALE_BASE, NUM_CHANNELS * 2)
    scales = []
    for ch in range(NUM_CHANNELS):
        hi = data[ch * 2]
        lo = data[ch * 2 + 1]
        scales.append((hi << 8) | lo)

    # Scaled mV
    data = i2c_reg_read(handle, REG_DATA_BASE, NUM_CHANNELS * 2)
    mv_vals = []
    for ch in range(NUM_CHANNELS):
        hi = data[ch * 2]
        lo = data[ch * 2 + 1]
        mv_vals.append((hi << 8) | lo)

    print("\n  CH  |  Scale  |  Current mV  |  Voltage")
    print("------+---------+--------------+---------")
    for ch in range(NUM_CHANNELS):
        print(f"  {ch}   |  {scales[ch]:5d}  |  {mv_vals[ch]:5d}        |  {mv_vals[ch] / 1000.0:.3f} V")
    print()
    return scales


def main():
    parser = argparse.ArgumentParser(
        description="Write scale factors to PIC16F13145 I2C ADC Peripheral",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  %(prog)s --ch 0 --scale 13300              Set CH0 scale to 13300 (12V rail, 10k/3.3k divider)
  %(prog)s --ch 0 --scale 5500 --ch 1 --scale 3300   Set CH0 and CH1
  %(prog)s --all 3300,3300,3300,3300,3300,3300,3300,3300   Reset all to default
  %(prog)s --read                            Read back current scale factors

Common scale factors:
  3300  = No divider (direct, 3.3V full-scale)
  5500  = 2.2k / 3.3k divider (5.5V full-scale)
  10100 = 6.8k / 3.3k divider (10.1V full-scale)
  13300 = 10k / 3.3k divider (13.3V full-scale)
  Formula: scale = 3300 * (R1 + R2) / R2""")

    parser.add_argument("--port", type=int, default=0, help="Aardvark port (default: 0)")
    parser.add_argument("--bitrate", type=int, default=100, help="I2C bitrate kHz (default: 100)")
    parser.add_argument("--ch", type=int, action="append", help="Channel number (0-7), pair with --scale")
    parser.add_argument("--scale", type=int, action="append", help="Scale factor value, pair with --ch")
    parser.add_argument("--all", type=str, help="Comma-separated list of 8 scale factors")
    parser.add_argument("--read", action="store_true", help="Read back current scale factors")
    args = parser.parse_args()

    # Validate arguments
    has_single = args.ch is not None and args.scale is not None
    has_all = args.all is not None

    if not has_single and not has_all and not args.read:
        parser.print_help()
        sys.exit(1)

    if has_single and len(args.ch) != len(args.scale):
        print("Error: --ch and --scale must be paired (same count)")
        sys.exit(1)

    if has_single:
        for c in args.ch:
            if c < 0 or c >= NUM_CHANNELS:
                print(f"Error: channel {c} out of range (0-{NUM_CHANNELS - 1})")
                sys.exit(1)

    handle = aa_open(args.port)
    if handle < 0:
        print(f"Error: Unable to open Aardvark on port {args.port} ({aa_status_string(handle)})")
        sys.exit(1)

    aa_configure(handle, AA_CONFIG_SPI_I2C)
    aa_i2c_pullup(handle, AA_I2C_PULLUP_BOTH)
    actual_bitrate = aa_i2c_bitrate(handle, args.bitrate)
    print(f"Aardvark opened on port {args.port}, I2C bitrate: {actual_bitrate} kHz")
    print(f"Target: 0x{SLAVE_ADDR:02X}\n")

    try:
        if has_all:
            scales = [int(x.strip()) for x in args.all.split(",")]
            write_all_scales(handle, scales)

        if has_single:
            for ch, scale in zip(args.ch, args.scale):
                write_scale(handle, ch, scale)

        # Always read back after writing, or if --read specified
        print("\nCurrent state:")
        read_scales(handle)

    finally:
        aa_close(handle)


if __name__ == "__main__":
    main()
