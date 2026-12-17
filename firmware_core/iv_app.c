#include "iv_app.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MQTT_TOPIC "ivsentinel/status"

static void say(const char *s) { hal_uart_write(s); }

static int32_t x1000(iv_real v) { return (int32_t)(v * 1000.0f + (v >= 0 ? 0.5f : -0.5f)); }

static void default_gate_table(uint16_t *t)
{
    for (uint16_t k = 0; k < IV_MAX_POINTS; ++k)           /* straight ramp: NOT calibrated, only a start */
        t[k] = (uint16_t)(IV_GATE_LO_DEFAULT + ((uint32_t)(IV_GATE_HI_DEFAULT - IV_GATE_LO_DEFAULT) * k) / (IV_MAX_POINTS - 1u));
}

void iv_app_init(iv_app_t *a, const iv_cal_t *cal)
{
    memset(a, 0, sizeof *a);
    a->cal = *cal;
    a->ref_valid_min_code = 20;
    iv_filter_init(&a->filter);
    if (hal_store_read(&a->persist) && iv_persist_check(&a->persist)) {
        a->persist_ok = 1;
        say("boot: flash block OK (baseline + gate table loaded)\n");
    } else {
        memset(&a->persist, 0, sizeof a->persist);
        default_gate_table(a->persist.gate_table);
        a->persist.baseline.valid = 0;
        a->persist_ok = 0;
        say("boot: flash empty or corrupt -> default gate ramp, NO baseline (labels will be 'undetermined')\n");
    }
    a->next_sweep_ms = hal_millis();
}

static void print_sw(const iv_app_t *a, uint16_t ref_code, uint16_t ntc_code)
{
    char b[24];
    uint32_t sum = 0;
    say("SW,");
    uint32_t head[4] = { a->seq, ref_code, ntc_code, IV_MAX_POINTS };
    for (int k = 0; k < 4; ++k) { snprintf(b, sizeof b, "%lu,", (unsigned long)head[k]); say(b); sum += head[k]; }
    for (uint16_t k = 0; k < IV_MAX_POINTS; ++k) { snprintf(b, sizeof b, "%u,", (unsigned)a->vcode[k]); say(b); sum += a->vcode[k]; }
    for (uint16_t k = 0; k < IV_MAX_POINTS; ++k) {
        snprintf(b, sizeof b, k + 1u < IV_MAX_POINTS ? "%u," : "%u", (unsigned)a->icode[k]); say(b); sum += a->icode[k];
    }
    snprintf(b, sizeof b, "*%lu\n", (unsigned long)(sum % 65536u)); say(b);
}

static void print_ft(const iv_app_t *a, const iv_features_t *f, iv_label_t label)
{
    char b[160];
    snprintf(b, sizeof b, "FT,%lu,%s,%ld,%ld,%ld,%ld,%u,%ld\n", (unsigned long)a->seq, iv_label_name(label),
             (long)x1000(f->Voc), (long)x1000(f->Isc * 1000.0f), (long)x1000(f->Pmax * 1000.0f),
             (long)x1000(f->FF), (unsigned)f->n_knees, (long)x1000(f->isc_ratio));
    say(b);
}

/* One complete measurement. reverse = 1 steps the gate from high to low (a BACKWARD sweep); the data are then
 * put back into the standard order (index 0 = open circuit) so everything downstream is unchanged.
 * Returns 1 if a usable sweep was taken. */
static uint8_t do_sweep(iv_app_t *a, uint8_t reverse, iv_features_t *f, iv_label_t *label, uint16_t *ref_out)
{
    uint16_t table[IV_MAX_POINTS];
    const uint16_t *use = a->persist.gate_table;
    if (reverse) {
        for (uint16_t k = 0; k < IV_MAX_POINTS; ++k) table[k] = a->persist.gate_table[IV_MAX_POINTS - 1u - k];
        use = table;
    }
    uint16_t ref_before = hal_read_ref_code();
    if (!hal_sweep(use, IV_MAX_POINTS, a->vcode, a->icode)) { hal_gate_off(); say("ERR,sweep failed\n"); return 0; }
    hal_gate_off();                                          /* never leave Q1 conducting */
    uint16_t ref_after = hal_read_ref_code();
    *ref_out = ref_after;
    if (reverse) {                                           /* restore: index 0 = open circuit */
        for (uint16_t k = 0; k < IV_MAX_POINTS / 2u; ++k) {
            uint16_t j = IV_MAX_POINTS - 1u - k, t;
            t = a->vcode[k]; a->vcode[k] = a->vcode[j]; a->vcode[j] = t;
            t = a->icode[k]; a->icode[k] = a->icode[j]; a->icode[j] = t;
        }
    }

    /* sunlight changed during the sweep -> the curve is distorted -> discard it */
    uint32_t hi = ref_before > ref_after ? ref_before : ref_after, lo = ref_before > ref_after ? ref_after : ref_before;
    if (hi > 0 && (hi - lo) * 100u > hi * IV_REF_DRIFT_MAX_PCT) { say("WARN,light changed during sweep, discarded\n"); return 0; }

    uint8_t ref_valid = (ref_after >= a->ref_valid_min_code) ? 1 : 0;
    iv_real ref_A = ref_valid ? iv_ref_current_A((uint16_t)((ref_before + ref_after) / 2u), &a->cal) : 0.0f;   /* 0 = no usable reference */
    iv_extract(a->vcode, a->icode, IV_MAX_POINTS, ref_A, &a->cal, &a->persist.baseline, &a->ws, f);
    *label = iv_classify(f, ref_valid);
    ++a->seq;
    return 1;
}

uint8_t iv_app_do_sweep(iv_app_t *a, iv_features_t *f, iv_label_t *label, uint16_t *ref_out)
{
    return do_sweep(a, 0, f, label, ref_out);
}

static void commission(iv_app_t *a)
{
    iv_commission_t c; iv_commission_init(&c);
    say("commissioning: keep the string CLEAN, UNSHADED and the reference cell clean\n");
    for (uint8_t k = 0; k < IV_COMMISSION_SWEEPS; ++k) {
        iv_features_t f; iv_label_t l; uint16_t r;
        if (iv_app_do_sweep(a, &f, &l, &r)) iv_commission_add(&c, &f);
        hal_sleep_ms(200);
    }
    iv_baseline_t b;
    if (!iv_commission_finish(&c, &b)) { say("ERR,commissioning failed (need 3 good sweeps)\n"); return; }
    iv_persist_t p; iv_persist_make(&p, &b, a->persist.gate_table);
    if (hal_store_write(&p)) { a->persist = p; a->persist_ok = 1; iv_filter_init(&a->filter); say("OK,baseline stored in flash\n"); }
    else say("ERR,flash write failed\n");
}

static void store_gate_table(iv_app_t *a, const char *line)
{
    uint16_t t[IV_MAX_POINTS]; uint32_t sum = 0; const char *p = line + 1;
    for (uint16_t k = 0; k < IV_MAX_POINTS; ++k) {
        if (*p != ',') { say("ERR,gate table: too few values\n"); return; }
        char *end; long v = strtol(p + 1, &end, 10);
        if (end == p + 1 || v < 0 || v > 4095) { say("ERR,gate table: bad value\n"); return; }
        t[k] = (uint16_t)v; sum += (uint32_t)v; p = end;
    }
    if (*p != '*' || (uint32_t)atol(p + 1) != sum % 65536u) { say("ERR,gate table: checksum mismatch\n"); return; }
    for (uint16_t k = 1; k < IV_MAX_POINTS; ++k) if (t[k] < t[k - 1]) { say("ERR,gate table must not decrease\n"); return; }
    iv_persist_t q; iv_persist_make(&q, &a->persist.baseline, t);   /* keeps the baseline (valid or not) */
    if (hal_store_write(&q)) { a->persist = q; a->persist_ok = 1; say("OK,gate table stored\n"); }
    else say("ERR,flash write failed\n");
}

void iv_app_handle_line(iv_app_t *a, const char *line)
{
    iv_features_t f; iv_label_t l; uint16_t r; char b[96];
    switch (line[0]) {
    case 'C': commission(a); break;
    case 'S':
        if (iv_app_do_sweep(a, &f, &l, &r)) { print_sw(a, r, hal_read_ntc_code()); print_ft(a, &f, l); }
        break;
    case 'B':                                    /* backward sweep, for the forward-vs-backward (hysteresis) test */
        if (do_sweep(a, 1, &f, &l, &r)) { print_sw(a, r, hal_read_ntc_code()); print_ft(a, &f, l); }
        break;
    case 'G': store_gate_table(a, line); break;
    case 'V': a->verbose_sw = (line[1] == '1'); say("OK\n"); break;
    case '?':
        snprintf(b, sizeof b, "STATUS,flash_ok=%u,baseline=%u,sweeps=%lu\n", a->persist_ok, a->persist.baseline.valid, (unsigned long)a->seq);
        say(b); break;
    default: say("ERR,unknown command (C S B G V ?)\n");
    }
}

void iv_app_step(iv_app_t *a)
{
    char line[1800];
    if (hal_uart_readline(line, sizeof line)) iv_app_handle_line(a, line);

    uint32_t now = hal_millis();
    if ((int32_t)(now - a->next_sweep_ms) < 0) { hal_sleep_ms(20); return; }
    a->next_sweep_ms = now + IV_SWEEP_PERIOD_MS;

    iv_features_t f; iv_label_t label; uint16_t ref;
    if (!iv_app_do_sweep(a, &f, &label, &ref)) return;
    if (a->verbose_sw) print_sw(a, ref, hal_read_ntc_code());
    print_ft(a, &f, label);

    iv_pub_t pub = iv_filter_update(&a->filter, label, now, IV_DEBOUNCE_SWEEPS, IV_HEARTBEAT_MS);
    if (pub != IV_PUB_NONE) {
        char payload[200];
        snprintf(payload, sizeof payload,
                 "{\"state\":\"%s\",\"kind\":\"%s\",\"seq\":%lu,\"isc_rel_x1000\":%ld,\"ff_rel_x1000\":%ld,\"knees\":%u}",
                 iv_label_name(a->filter.reported), pub == IV_PUB_CHANGE ? "change" : "heartbeat",
                 (unsigned long)a->seq, (long)x1000(f.isc_rel), (long)x1000(f.ff_rel), (unsigned)f.n_knees);
        uint8_t ok = hal_wifi_publish(MQTT_TOPIC, payload, 1);
        say(ok ? "PUB,ok," : "PUB,FAILED,"); say(payload); say("\n");
    }
}
