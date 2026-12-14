/*
 * hal.h - the ONLY things the application needs from the hardware.
 *
 * The application (iv_app.c) never touches registers or FSP. Your friend implements these functions
 * for the RA6E2 (see hal_ra6e2_TEMPLATE.c); hal_sim.c implements them on a PC so the whole
 * application can be tested with no hardware at all.
 */
#ifndef HAL_H
#define HAL_H
#include <stdint.h>
#include "iv_core.h"

/* time and waiting */
uint32_t hal_millis(void);                       /* milliseconds since boot (wrap-around is handled by the app) */
void     hal_sleep_ms(uint32_t ms);              /* wait in a low-power state */

/* the sweep.
 * Step the gate through gate_table[0..n-1] (DAC codes), starting at open circuit and ending at short
 * circuit, reading V and I at every point. Fill vcode[] and icode[] with 12-bit ADC codes.
 * Phase 1 (simple, ship first): CPU loop with a timer delay per point.
 * Phase 2 (the contest claim): GPT -> ELC -> ADC -> DTC -> SRAM and DTC -> DAC, CPU asleep.
 * Both phases present the SAME function to the application. Return 1 on success, 0 on failure. */
uint8_t  hal_sweep(const uint16_t *gate_table, uint16_t n, uint16_t *vcode, uint16_t *icode);
void     hal_gate_off(void);                     /* gate to 0 V: Q1 off, string at open circuit (safe state) */
uint16_t hal_read_ref_code(void);                /* clean reference cell channel, raw ADC code */
uint16_t hal_read_ntc_code(void);                /* panel NTC channel, raw ADC code */

/* non-volatile storage (data flash) for ONE iv_persist_t block */
uint8_t  hal_store_read(iv_persist_t *p);        /* 1 = a block was read (it may still fail the checksum) */
uint8_t  hal_store_write(const iv_persist_t *p); /* 1 = written and verified */

/* text in/out over the serial port */
void     hal_uart_write(const char *s);
uint16_t hal_uart_readline(char *buf, uint16_t size);   /* non-blocking: 0 if no complete line is waiting */

/* Wi-Fi/MQTT through the DA16600 module. Returns 1 if the message was accepted for sending. */
uint8_t  hal_wifi_publish(const char *topic, const char *payload, uint8_t retained);

#endif
