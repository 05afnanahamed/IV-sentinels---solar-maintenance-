/*
 * iv_core.h - portable C core of IV-Sentinel (NO Renesas/FSP code in here).
 *
 * What it does:  ADC codes of one sweep  ->  features  ->  decision-tree label  ->  "should we publish?"
 * Why separate:  it runs unchanged on a PC (where we test it against the Python version) and on the
 *                RA6E2 (where only the thin hardware layer around it changes).
 *
 * Status: tested on a PC against simulated sweeps only. NOT yet run on the RA6E2.
 * VERIFY on the chip: float performance (the RA6E2 FPU question) and stack/RAM use (see IV_WS_BYTES).
 */
#ifndef IV_CORE_H
#define IV_CORE_H

#include <stdint.h>

#define IV_MAX_POINTS 256u

typedef float iv_real;

typedef enum {
    IV_HEALTHY = 0,
    IV_SOILING = 1,
    IV_SHADING = 2,
    IV_SERIES_R = 3,
    IV_UNDETERMINED = 4      /* "low output, cause undetermined" (no usable reference cell) */
} iv_label_t;

/* Calibration constants. Start with the design values, then replace with the MEASURED ones. */
typedef struct {
    iv_real lsb_v;           /* ADC step in volts = Vref / 4096 */
    iv_real div_ratio;       /* voltage-divider ratio, e.g. 10/66 */
    iv_real shunt_ohm;       /* measured shunt resistance */
    iv_real amp_gain;        /* measured amplifier gain */
    iv_real i_offset_codes;  /* ADC code read with zero current (offset), subtract it */
    iv_real ref_burden_ohm;  /* burden resistor on the reference cell */
} iv_cal_t;

/* Commissioning baseline: recorded once on the clean, healthy string, kept in data flash. */
typedef struct {
    iv_real isc_ratio, FF, slope_end, knee_pos;
    uint8_t valid;
} iv_baseline_t;

typedef struct {
    iv_real Voc, Isc, Pmax, Vmp, Imp;
    iv_real FF;              /* fill factor = Pmax / (Voc * Isc) */
    iv_real knee_pos;        /* Vmp / Voc */
    iv_real slope_end;       /* |dI/dV| near open circuit, normalised */
    iv_real slope_plateau;   /* |dI/dV| near short circuit, normalised */
    iv_real isc_ratio;       /* Isc / reference-cell current (sunlight-normalised) */
    iv_real isc_rel, ff_rel, slope_rel, knee_rel;   /* the above, relative to the baseline (what the tree uses) */
    uint8_t n_knees;         /* steep falls: 1 normal, 2 = step (shading) */
    uint8_t rel_ok;          /* 1 = the *_rel values are valid (a baseline and a reference cell were available) */
    uint8_t ok;              /* 0 = sweep unusable (too few points / zero Voc or Isc) */
} iv_features_t;

/* Scratch memory the feature code needs (4 arrays of 256 floats = 4096 bytes). */
typedef struct {
    iv_real v[IV_MAX_POINTS], i[IV_MAX_POINTS];
    iv_real vs[IV_MAX_POINTS], is[IV_MAX_POINTS];
} iv_workspace_t;
#define IV_WS_BYTES (sizeof(iv_workspace_t))

iv_real iv_ref_current_A(uint16_t ref_code, const iv_cal_t *cal);

/* codes[0] must be the OPEN-CIRCUIT end and codes[n-1] the SHORT-CIRCUIT end of the sweep. */
void iv_extract(const uint16_t *vcode, const uint16_t *icode, uint16_t n,
                iv_real ref_current_A, const iv_cal_t *cal, const iv_baseline_t *base,
                iv_workspace_t *ws, iv_features_t *out);

/* ---- commissioning: average a few healthy sweeps into a baseline ------------------- */
typedef struct { iv_real isc, ff, slope, knee; uint8_t n; } iv_commission_t;
void    iv_commission_init(iv_commission_t *c);
void    iv_commission_add(iv_commission_t *c, const iv_features_t *f);   /* call once per healthy sweep */
uint8_t iv_commission_finish(const iv_commission_t *c, iv_baseline_t *out);  /* needs >= 3 sweeps; 1 = ok */

/* ---- what goes into data flash (baseline + gate table), protected by a checksum -------- */
#define IV_PERSIST_MAGIC 0x49563031u      /* "IV01" */
typedef struct {
    uint32_t magic;
    iv_baseline_t baseline;
    uint16_t gate_table[IV_MAX_POINTS];   /* DAC code for each sweep point */
    uint16_t crc16;
} iv_persist_t;
uint16_t iv_crc16(const uint8_t *data, uint32_t len);
void     iv_persist_make(iv_persist_t *p, const iv_baseline_t *b, const uint16_t *gate_table);
uint8_t  iv_persist_check(const iv_persist_t *p);   /* 1 = magic and checksum are good */

/* Decision tree generated from the Python training script (see iv_tree.h). */
iv_label_t iv_classify(const iv_features_t *f, uint8_t ref_valid);

const char *iv_label_name(iv_label_t l);

/* ---- report-by-exception filter -------------------------------------------------- */
typedef enum { IV_PUB_NONE = 0, IV_PUB_CHANGE = 1, IV_PUB_HEARTBEAT = 2 } iv_pub_t;

typedef struct {
    iv_label_t reported;     /* the label the outside world last heard */
    iv_label_t candidate;    /* a new label we are still confirming */
    uint8_t    count;        /* how many sweeps in a row showed the candidate */
    uint8_t    have_reported;
    uint32_t   last_pub_ms;
} iv_filter_t;

void     iv_filter_init(iv_filter_t *f);
/* debounce_n: identical sweeps required before a change is believed (avoids flicker).
 * heartbeat_ms: send a "still alive" message if nothing was sent for this long. */
iv_pub_t iv_filter_update(iv_filter_t *f, iv_label_t label, uint32_t now_ms,
                          uint8_t debounce_n, uint32_t heartbeat_ms);

#endif
