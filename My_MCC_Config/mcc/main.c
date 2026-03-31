/*
 * I2C ADC Peripheral — PIC16F13145
 *
 * Monitors 8 ADC channels (0.5V-2.5V range at ADC pins).
 * Exposes results as an I2C slave register map at address 0x0A.
 * Scale factors writable via I2C for host-side calibration.
 *
 * Register Map:
 *   0x00       DEVICE_ID   (R)    = 0x13
 *   0x01       STATUS      (R)    bit0: data ready
 *   0x02       NUM_CH      (R)    = 8
 *   0x10-0x1F  CHx_DATA    (R)    scaled mV, big-endian 16-bit x8
 *   0x20-0x2F  CHx_RAW     (R)    raw 10-bit ADC, big-endian 16-bit x8
 *   0x40-0x4F  CHx_SCALE   (R/W)  scale factor, big-endian 16-bit x8
 *
 * I2C protocol:
 *   Write 1 byte  = set register pointer (auto-increments on read/write)
 *   Write N bytes = set pointer + write data starting at that address
 *   Read  N bytes = read from current pointer, auto-incrementing
 *
 * ADC: 10-bit, FOSC/16 (0.5us TAD), 3us acquisition, VSS discharge.
 * I2C: SDA=RB4, SCL=RB6, 7-bit addr 0x0A
 * UART: 9600 baud debug output on RC5/TX
 * Clock: 32 MHz HFINTOSC
 */

#ifndef _XTAL_FREQ
#define _XTAL_FREQ 32000000UL
#endif

#include "mcc_generated_files/system/system.h"

/* ---- Constants ---- */

#define NUM_CHANNELS    8
#define DEVICE_ID_VAL   0x13
#define DEFAULT_SCALE   3300    /* mV full-scale (VDD ref, no divider) */

/* Register map addresses */
#define REG_DEVICE_ID   0x00
#define REG_STATUS      0x01
#define REG_NUM_CH      0x02
#define REG_DATA_BASE   0x10    /* 0x10-0x1F: scaled mV, 16-bit BE x8 */
#define REG_RAW_BASE    0x20    /* 0x20-0x2F: raw ADC, 16-bit BE x8 */
#define REG_SCALE_BASE  0x40    /* 0x40-0x4F: scale factors, 16-bit BE x8 */

/* Channel-to-pin mapping */
static const adc_channel_t channels[NUM_CHANNELS] = {
    ADC_CHANNEL_ANA0, ADC_CHANNEL_ANA1, ADC_CHANNEL_ANA2, ADC_CHANNEL_ANA5,
    ADC_CHANNEL_ANC0, ADC_CHANNEL_ANC1, ADC_CHANNEL_ANC2, ADC_CHANNEL_ANC3
};

/* ---- Shared data (main <-> ISR) ---- */

static volatile uint16_t adc_raw_snap[NUM_CHANNELS];   /* I2C-visible raw */
static volatile uint16_t adc_mv_snap[NUM_CHANNELS];    /* I2C-visible mV */
static volatile uint16_t reg_scale[NUM_CHANNELS];      /* writable scales */
static volatile uint8_t  data_ready;                    /* set after 1st scan */

/* ---- I2C register state (written only from ISR) ---- */

static volatile uint8_t i2c_active;     /* 1 while transaction in progress */
static volatile uint8_t reg_ptr;        /* current register pointer */
static volatile uint8_t i2c_first_byte; /* next RX byte is register pointer */

/* ---- UART helpers ---- */

static void uart_tx(uint8_t c)
{
    while (!EUSART1_IsTxReady())
        ;
    EUSART1_Write(c);
}

static void uart_puts(const char *s)
{
    while (*s)
        uart_tx((uint8_t)*s++);
}

static void uart_putu16(uint16_t v)
{
    char buf[6];
    char *p = &buf[5];
    *p = '\0';
    if (v == 0u) {
        *--p = '0';
    } else {
        while (v) {
            *--p = (char)('0' + (v % 10u));
            v /= 10u;
        }
    }
    uart_puts(p);
}

static void uart_put_voltage_v(uint16_t mv)
{
    uint16_t whole = mv / 1000u;
    uint16_t frac  = mv % 1000u;

    uart_putu16(whole);
    uart_tx('.');
    if (frac < 100u) uart_tx('0');
    if (frac < 10u)  uart_tx('0');
    uart_putu16(frac);
}

/* ---- Timer ---- */

/* Read TMR0 as 16-bit microsecond timestamp.
 * TMR0L read latches TMR0H on PIC16F — correct read order. */
static uint16_t timer_us(void)
{
    uint8_t lo = TMR0L;
    return ((uint16_t)TMR0H << 8) | lo;
}

/* ---- ADC fast path ---- */

/* Read one channel with VSS discharge beforehand.
 * Eliminates residual charge from previous channel. */
static adc_result_t adc_read_with_discharge(adc_channel_t ch)
{
    /* Discharge S&H cap to VSS */
    ADPCH = (uint8_t)ADC_CHANNEL_VSS;
    ADCON0bits.GO_nDONE = 1;
    while (ADCON0bits.GO_nDONE)
        ;

    /* Convert actual channel */
    ADPCH = (uint8_t)ch;
    ADCON0bits.GO_nDONE = 1;
    while (ADCON0bits.GO_nDONE)
        ;

    return (adc_result_t)(((uint16_t)ADRESH << 8) | ADRESL);
}

static uint16_t adc_to_mv(uint16_t raw, uint16_t scale)
{
    return (uint16_t)(((uint32_t)raw * (uint32_t)scale) / 1023UL);
}

/* ---- I2C Register Access (called from ISR only) ---- */

static uint8_t reg_read(uint8_t addr)
{
    uint8_t ch, is_lo;

    if (addr == REG_DEVICE_ID) return DEVICE_ID_VAL;
    if (addr == REG_STATUS)    return data_ready ? 0x01u : 0x00u;
    if (addr == REG_NUM_CH)    return NUM_CHANNELS;

    /* Scaled mV: 0x10-0x1F */
    if (addr >= REG_DATA_BASE && addr < (REG_DATA_BASE + NUM_CHANNELS * 2u)) {
        ch    = (uint8_t)((addr - REG_DATA_BASE) >> 1);
        is_lo = (addr - REG_DATA_BASE) & 1u;
        return is_lo ? (uint8_t)adc_mv_snap[ch]
                     : (uint8_t)(adc_mv_snap[ch] >> 8);
    }

    /* Raw ADC: 0x20-0x2F */
    if (addr >= REG_RAW_BASE && addr < (REG_RAW_BASE + NUM_CHANNELS * 2u)) {
        ch    = (uint8_t)((addr - REG_RAW_BASE) >> 1);
        is_lo = (addr - REG_RAW_BASE) & 1u;
        return is_lo ? (uint8_t)adc_raw_snap[ch]
                     : (uint8_t)(adc_raw_snap[ch] >> 8);
    }

    /* Scale factors: 0x40-0x4F */
    if (addr >= REG_SCALE_BASE && addr < (REG_SCALE_BASE + NUM_CHANNELS * 2u)) {
        ch    = (uint8_t)((addr - REG_SCALE_BASE) >> 1);
        is_lo = (addr - REG_SCALE_BASE) & 1u;
        return is_lo ? (uint8_t)reg_scale[ch]
                     : (uint8_t)(reg_scale[ch] >> 8);
    }

    return 0x00;
}

static void reg_write(uint8_t addr, uint8_t val)
{
    uint8_t ch, is_lo;

    /* Only scale factor registers are writable */
    if (addr >= REG_SCALE_BASE && addr < (REG_SCALE_BASE + NUM_CHANNELS * 2u)) {
        ch    = (uint8_t)((addr - REG_SCALE_BASE) >> 1);
        is_lo = (addr - REG_SCALE_BASE) & 1u;
        if (is_lo)
            reg_scale[ch] = (reg_scale[ch] & 0xFF00u) | val;
        else
            reg_scale[ch] = (reg_scale[ch] & 0x00FFu) | ((uint16_t)val << 8);
    }
}

/* ---- I2C Callback (ISR context) ---- */

static bool i2c_callback(i2c_client_transfer_event_t event)
{
    switch (event) {
    case I2C_CLIENT_TRANSFER_EVENT_ADDR_MATCH:
        i2c_active = 1;
        i2c_first_byte = 1;
        return true;

    case I2C_CLIENT_TRANSFER_EVENT_RX_READY:
        /* Host writes to us: first byte = register pointer, rest = data */
        if (i2c_first_byte) {
            reg_ptr = I2C1_ReadByte();
            i2c_first_byte = 0;
        } else {
            reg_write(reg_ptr, I2C1_ReadByte());
            reg_ptr++;
        }
        return true;

    case I2C_CLIENT_TRANSFER_EVENT_TX_READY:
        /* Host reads from us: send byte at current pointer */
        I2C1_WriteByte(reg_read(reg_ptr));
        reg_ptr++;
        return true;

    case I2C_CLIENT_TRANSFER_EVENT_STOP_BIT_RECEIVED:
        i2c_active = 0;
        return true;

    case I2C_CLIENT_TRANSFER_EVENT_ERROR:
        i2c_active = 0;
        return true;

    default:
        return true;
    }
}

/* ---- Main ---- */

int main(void)
{
    uint8_t i;

    SYSTEM_Initialize();

    /* Override MCC ADC defaults for speed + accuracy */
    ADCLK  = 0x07;  /* FOSC/16: TAD = 0.5 us */
    ADACQL = 6;      /* 6 TAD = 3 us acquisition */
    ADACQH = 0;

    /* TMR0: free-running 1 us/tick for UART timing
     * Overflow every 65.536 ms (16-bit mode) */
    TMR0_Stop();
    PIE0bits.TMR0IE = 0;
    PIR0bits.TMR0IF = 0;
    T0CON1 = (uint8_t)((3 << _T0CON1_T0CS_POSN)     /* HFINTOSC       */
            | (5 << _T0CON1_T0CKPS_POSN)             /* prescaler 1:32 */
            | (1 << _T0CON1_T0ASYNC_POSN));           /* async          */
    TMR0H = 0;
    TMR0L = 0;
    TMR0_Start();

    /* Default scale factors: 3300 mV full-scale (VDD ref, direct) */
    for (i = 0; i < NUM_CHANNELS; i++)
        reg_scale[i] = DEFAULT_SCALE;

    /* Register I2C callback */
    I2C1_CallbackRegister(i2c_callback);

    INTERRUPT_GlobalInterruptEnable();
    INTERRUPT_PeripheralInterruptEnable();

    __delay_ms(100);

    uart_puts("\r\n=== I2C ADC Peripheral ===\r\n");
    uart_puts("I2C addr: 0x0A | 8ch | 0-3.3V\r\n\r\n");

    uint8_t uart_tmr_count = 0;

    while (1)
    {
        uint16_t raw[NUM_CHANNELS];
        uint16_t t_before[NUM_CHANNELS]; /* timestamp before each conversion */
        uint16_t t_after[NUM_CHANNELS];  /* timestamp after each conversion */

        /* Scan all 8 channels with per-channel timing */
        uint16_t t_scan_start = timer_us();

        for (i = 0; i < NUM_CHANNELS; i++) {
            t_before[i] = timer_us();
            raw[i] = (uint16_t)adc_read_with_discharge(channels[i]);
            t_after[i] = timer_us();
        }

        uint16_t t_scan_end = timer_us();

        /* Update I2C snapshot when bus is idle (frozen during transaction) */
        if (!i2c_active) {
            for (i = 0; i < NUM_CHANNELS; i++) {
                adc_raw_snap[i] = raw[i];
                adc_mv_snap[i] = adc_to_mv(raw[i], reg_scale[i]);
            }
            data_ready = 1;
        }

        /* UART debug every ~2 seconds (31 * 65ms TMR0 overflows) */
        if (PIR0bits.TMR0IF) {
            PIR0bits.TMR0IF = 0;
            if (++uart_tmr_count >= 31) {
                uart_tmr_count = 0;

                for (i = 0; i < NUM_CHANNELS; i++) {
                    uint16_t conv_us = (uint16_t)(t_after[i] - t_before[i]);
                    uart_puts("CH");
                    uart_putu16(i);
                    uart_puts(": ");
                    uart_put_voltage_v(adc_to_mv(raw[i], reg_scale[i]));
                    uart_puts("V (");
                    uart_putu16(raw[i]);
                    uart_puts(") conv:");
                    uart_putu16(conv_us);
                    uart_puts("us");
                    if (i > 0) {
                        uint16_t sw_us = (uint16_t)(t_before[i] - t_after[i - 1]);
                        uart_puts(" sw:");
                        uart_putu16(sw_us);
                        uart_puts("us");
                    }
                    uart_puts("\r\n");
                }

                uart_puts("Total scan: ");
                uart_putu16((uint16_t)(t_scan_end - t_scan_start));
                uart_puts("us\r\n\r\n");
            }
        }
    }
}
