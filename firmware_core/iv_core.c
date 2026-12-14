#include "iv_core.h"
#include "iv_tree.h"
#include <math.h>
#include <stddef.h>
#include <string.h>

static iv_real fabs_r(iv_real x) { return x < 0 ? -x : x; }

iv_real iv_ref_current_A(uint16_t ref_code, const iv_cal_t *cal)
{
    return ((iv_real)ref_code * cal->lsb_v) / cal->ref_burden_ohm;
}

/* Moving average of window w with the end values repeated (same as numpy pad mode="edge"). */
static void smooth(const iv_real *x, iv_real *y, uint16_t n, uint16_t w)
{
    int half = (int)(w / 2u);
    for (int k = 0; k < (int)n; ++k) {
        iv_real acc = 0;
        for (int j = -half; j <= half; ++j) {
            int idx = k + j;
            if (idx < 0) idx = 0;
            if (idx > (int)n - 1) idx = (int)n - 1;
            acc += x[idx];
        }
        y[k] = acc / (iv_real)w;
    }
}

/* Least-squares slope of y against x over points where sel(x) holds. Returns 0 if < 4 points. */
static iv_real fit_slope(const iv_real *x, const iv_real *y, uint16_t n, int high_end)
{
    double sx = 0, sy = 0, sxx = 0, sxy = 0;
    int cnt = 0;
    for (uint16_t k = 0; k < n; ++k) {
        int selected = high_end ? (x[k] > 0.85f) : (x[k] < 0.30f);
        if (!selected) continue;
        sx += x[k]; sy += y[k]; sxx += (double)x[k] * x[k]; sxy += (double)x[k] * y[k];
        ++cnt;
    }
    if (cnt <= 3) return 0;
    double den = cnt * sxx - sx * sx;
    if (den == 0) return 0;
    return (iv_real)fabs((cnt * sxy - sx * sy) / den);
}

/* Count steep falls: hysteresis (0.6 on / 0.4 off), merge pieces closer than 10 points,
 * ignore pieces shorter than 8 points. Mirrors features.py count_knees(). */
static uint8_t count_knees(const iv_real *vs, const iv_real *is, uint16_t n, iv_real voc, iv_real isc)
{
    enum { MAXRUNS = 16 };
    int rs[MAXRUNS], re[MAXRUNS], nr = 0;
    int on = 0, start = 0;
    for (int k = 0; k + 1 < (int)n; ++k) {
        iv_real dv = -(vs[k + 1] / voc - vs[k] / voc);
        iv_real di = is[k + 1] / isc - is[k] / isc;
        iv_real frac = di / (di + fabs_r(dv) + 1e-12f);
        if (!on && frac > 0.6f) { on = 1; start = k; }
        else if (on && frac < 0.4f) {
            on = 0;
            if (nr < MAXRUNS) { rs[nr] = start; re[nr] = k - 1; ++nr; }
        }
    }
    if (on && nr < MAXRUNS) { rs[nr] = start; re[nr] = (int)n - 2; ++nr; }

    int ms[MAXRUNS], me[MAXRUNS], nm = 0;
    for (int r = 0; r < nr; ++r) {
        if (nm > 0 && rs[r] - me[nm - 1] <= 10) me[nm - 1] = re[r];
        else { ms[nm] = rs[r]; me[nm] = re[r]; ++nm; }
    }
    uint8_t count = 0;
    for (int m = 0; m < nm; ++m) if (me[m] - ms[m] + 1 >= 8) ++count;
    return count;
}

void iv_extract(const uint16_t *vcode, const uint16_t *icode, uint16_t n,
                iv_real ref_current_A, const iv_cal_t *cal, const iv_baseline_t *base,
                iv_workspace_t *ws, iv_features_t *out)
{
    out->ok = 0; out->rel_ok = 0;
    out->isc_rel = out->ff_rel = out->slope_rel = out->knee_rel = 0;
    if (n < 16u || n > IV_MAX_POINTS) return;

    for (uint16_t k = 0; k < n; ++k) {
        ws->v[k] = (iv_real)vcode[k] * cal->lsb_v / cal->div_ratio;
        ws->i[k] = ((iv_real)icode[k] - cal->i_offset_codes) * cal->lsb_v / (cal->amp_gain * cal->shunt_ohm);
    }
    iv_real voc = (ws->v[0] + ws->v[1] + ws->v[2]) / 3.0f;
    iv_real isc = (ws->i[n - 1] + ws->i[n - 2] + ws->i[n - 3]) / 3.0f;
    if (voc <= 0 || isc <= 0) return;

    uint16_t kmax = 0;
    iv_real pmax = ws->v[0] * ws->i[0];
    for (uint16_t k = 1; k < n; ++k) {
        iv_real p = ws->v[k] * ws->i[k];
        if (p > pmax) { pmax = p; kmax = k; }
    }
    out->Voc = voc; out->Isc = isc; out->Pmax = pmax;
    out->Vmp = ws->v[kmax]; out->Imp = ws->i[kmax];
    out->FF = pmax / (voc * isc);
    out->knee_pos = out->Vmp / voc;

    /* normalised copies, reusing vs/is as scratch for the slope fits, then smoothing */
    for (uint16_t k = 0; k < n; ++k) { ws->vs[k] = ws->v[k] / voc; ws->is[k] = ws->i[k] / isc; }
    out->slope_end = fit_slope(ws->vs, ws->is, n, 1);
    out->slope_plateau = fit_slope(ws->vs, ws->is, n, 0);

    smooth(ws->v, ws->vs, n, 9);
    smooth(ws->i, ws->is, n, 9);
    out->n_knees = count_knees(ws->vs, ws->is, n, voc, isc);

    out->isc_ratio = (ref_current_A > 0) ? isc / ref_current_A : 0;
    out->ok = 1;
    if (base && base->valid && ref_current_A > 0 &&
        base->isc_ratio > 0 && base->FF > 0 && base->slope_end > 0 && base->knee_pos > 0) {
        out->isc_rel = out->isc_ratio / base->isc_ratio;
        out->ff_rel = out->FF / base->FF;
        out->slope_rel = out->slope_end / base->slope_end;
        out->knee_rel = out->knee_pos / base->knee_pos;
        out->rel_ok = 1;
    }
}

void iv_commission_init(iv_commission_t *c) { c->isc = c->ff = c->slope = c->knee = 0; c->n = 0; }

void iv_commission_add(iv_commission_t *c, const iv_features_t *f)
{
    if (!f->ok || c->n == 255 || f->isc_ratio <= 0) return;
    c->isc += f->isc_ratio; c->ff += f->FF; c->slope += f->slope_end; c->knee += f->knee_pos;
    ++c->n;
}

uint8_t iv_commission_finish(const iv_commission_t *c, iv_baseline_t *out)
{
    out->valid = 0;
    if (c->n < 3) return 0;
    iv_real k = 1.0f / (iv_real)c->n;
    out->isc_ratio = c->isc * k; out->FF = c->ff * k; out->slope_end = c->slope * k; out->knee_pos = c->knee * k;
    out->valid = 1;
    return 1;
}

/* CRC-16/CCITT (polynomial 0x1021, start 0xFFFF). Detects a half-written or corrupted flash block. */
uint16_t iv_crc16(const uint8_t *data, uint32_t len)
{
    uint16_t crc = 0xFFFFu;
    for (uint32_t k = 0; k < len; ++k) {
        crc ^= (uint16_t)((uint16_t)data[k] << 8);
        for (int b = 0; b < 8; ++b) crc = (crc & 0x8000u) ? (uint16_t)((crc << 1) ^ 0x1021u) : (uint16_t)(crc << 1);
    }
    return crc;
}

static uint16_t persist_crc(const iv_persist_t *p)
{
    return iv_crc16((const uint8_t *)p, (uint32_t)offsetof(iv_persist_t, crc16));
}

void iv_persist_make(iv_persist_t *p, const iv_baseline_t *b, const uint16_t *gate_table)
{
    memset(p, 0, sizeof *p);                    /* zero padding bytes so the checksum is repeatable */
    p->magic = IV_PERSIST_MAGIC;
    p->baseline = *b;
    memcpy(p->gate_table, gate_table, sizeof p->gate_table);
    p->crc16 = persist_crc(p);
}

uint8_t iv_persist_check(const iv_persist_t *p)
{
    return (uint8_t)(p->magic == IV_PERSIST_MAGIC && p->crc16 == persist_crc(p));
}

iv_label_t iv_classify(const iv_features_t *f, uint8_t ref_valid)
{
    if (!f->ok) return IV_UNDETERMINED;
    /* A step in the curve is recognisable from its SHAPE alone: no reference cell or baseline needed. */
    if (f->n_knees >= 2) return IV_SHADING;
    /* Everything else compares with the baseline and the clean reference cell. Without them,
     * soiling cannot be told from low light, so we say so instead of guessing. */
    if (!ref_valid || !f->rel_ok) return IV_UNDETERMINED;
    return iv_tree_predict(f);
}

const char *iv_label_name(iv_label_t l)
{
    switch (l) {
    case IV_HEALTHY: return "healthy";
    case IV_SOILING: return "soiling";
    case IV_SHADING: return "shading";
    case IV_SERIES_R: return "series_r";
    default: return "undetermined";
    }
}

/* ---- report-by-exception filter ------------------------------------------------------ */
void iv_filter_init(iv_filter_t *f)
{
    f->reported = IV_UNDETERMINED; f->candidate = IV_UNDETERMINED;
    f->count = 0; f->have_reported = 0; f->last_pub_ms = 0;
}

iv_pub_t iv_filter_update(iv_filter_t *f, iv_label_t label, uint32_t now_ms,
                          uint8_t debounce_n, uint32_t heartbeat_ms)
{
    if (!f->have_reported || label != f->reported) {
        if (label == f->candidate && f->count > 0) { if (f->count < 255) ++f->count; }
        else { f->candidate = label; f->count = 1; }
        if (f->count >= debounce_n) {
            f->reported = f->candidate; f->have_reported = 1; f->count = 0;
            f->last_pub_ms = now_ms;
            return IV_PUB_CHANGE;
        }
        return IV_PUB_NONE;
    }
    f->count = 0; f->candidate = f->reported;          /* label agrees with what we reported */
    if ((uint32_t)(now_ms - f->last_pub_ms) >= heartbeat_ms) {   /* wrap-safe subtraction */
        f->last_pub_ms = now_ms;
        return IV_PUB_HEARTBEAT;
    }
    return IV_PUB_NONE;
}
