/*
 * iv_app.h - the application: commands, sweep loop, diagnosis, report-by-exception.
 * Pure C, no hardware access except through hal.h. Tested on a PC with hal_sim.c.
 *
 * SERIAL COMMANDS (type a line + Enter in the terminal):
 *   C                 commission: record 5 sweeps on the CLEAN, HEALTHY string as the baseline
 *   S                 take one sweep now and print it
 *   B                 take one BACKWARD sweep (gate high to low) and print it, for the hysteresis test
 *   G,c0,...,c255*k   store a new 256-entry gate table (k = sum of the 256 codes mod 65536)
 *   ?                 print status
 *   V0 / V1           raw SW lines off / on
 */
#ifndef IV_APP_H
#define IV_APP_H
#include "hal.h"

#ifndef IV_SWEEP_PERIOD_MS
#define IV_SWEEP_PERIOD_MS 5000u
#endif      /* time between automatic sweeps (demo value) */
#ifndef IV_DEBOUNCE_SWEEPS
#define IV_DEBOUNCE_SWEEPS 3u
#endif         /* identical results needed before a change is believed */
#ifndef IV_HEARTBEAT_MS
#define IV_HEARTBEAT_MS 600000u
#endif    /* 10 minutes: see the 10x arithmetic in the study pack */
#ifndef IV_REF_DRIFT_MAX_PCT
#define IV_REF_DRIFT_MAX_PCT 5u
#endif         /* reject a sweep if the reference cell moved more than this */
#define IV_GATE_LO_DEFAULT   1500u      /* ILLUSTRATIVE: replace after the bench gate test (DAC codes) */
#define IV_GATE_HI_DEFAULT   3500u
#define IV_COMMISSION_SWEEPS 5u

typedef struct {
    iv_cal_t        cal;                          /* measured front-end constants */
    iv_persist_t    persist;                      /* baseline + gate table as held in flash */
    uint8_t         persist_ok;                   /* 1 = loaded from flash and the checksum passed */
    iv_filter_t     filter;
    iv_workspace_t  ws;
    uint16_t        vcode[IV_MAX_POINTS], icode[IV_MAX_POINTS];
    uint32_t        next_sweep_ms, seq;
    uint8_t         verbose_sw;                   /* print raw SW lines */
    uint8_t         ref_valid_min_code;           /* reference cell below this ADC code = "no usable reference" */
} iv_app_t;

void iv_app_init(iv_app_t *a, const iv_cal_t *cal);
void iv_app_step(iv_app_t *a);                    /* call forever from main(); it sleeps through the waiting */
/* exposed for the PC test: */
uint8_t iv_app_do_sweep(iv_app_t *a, iv_features_t *f, iv_label_t *label, uint16_t *ref_code);
void    iv_app_handle_line(iv_app_t *a, const char *line);
#endif
