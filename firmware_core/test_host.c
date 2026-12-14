/* test_host.c - checks the C core against the Python results. Runs on a PC, no hardware needed.
 * Build:  gcc -std=c99 -Wall -Wextra -O2 iv_core.c test_host.c -lm -o test_host
 * Run:    ./test_host            (test_host.exe on Windows)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "iv_core.h"
#include "iv_tree.h"

static int failures = 0;
#define CHECK(cond, msg) do { if (!(cond)) { printf("FAIL: %s\n", msg); ++failures; } } while (0)

static iv_label_t label_from_name(const char *s)
{
    if (!strcmp(s, "healthy")) return IV_HEALTHY;
    if (!strcmp(s, "soiling")) return IV_SOILING;
    if (!strcmp(s, "shading")) return IV_SHADING;
    if (!strcmp(s, "series_r")) return IV_SERIES_R;
    return IV_UNDETERMINED;
}

static int close_enough(double a, double b, double rel) { return fabs(a - b) <= rel * fmax(1.0, fabs(b)); }

static void test_vectors(const char *path)
{
    static char line[32768];
    static uint16_t v[IV_MAX_POINTS], i[IV_MAX_POINTS];
    static iv_workspace_t ws;
    const iv_cal_t cal = { 3.3f / 4096.0f, 10.0f / 66.0f, 0.47f, 11.0f, 0.0f, 1.0f };
    const iv_baseline_t base = { IV_TEST_BASE_ISC, IV_TEST_BASE_FF, IV_TEST_BASE_SLOPE, IV_TEST_BASE_KNEE, 1 };
    FILE *fh = fopen(path, "r");
    if (!fh) { printf("FAIL: cannot open %s\n", path); ++failures; return; }

    int rows = 0, label_diff = 0, knee_diff = 0, feat_diff = 0, true_ok = 0;
    double worst = 0;
    while (fgets(line, sizeof line, fh)) {
        iv_label_t truth = label_from_name(strtok(line, ","));
        iv_label_t py_pred = label_from_name(strtok(NULL, ","));
        double ref = atof(strtok(NULL, ","));
        double e_isc = atof(strtok(NULL, ",")), e_ff = atof(strtok(NULL, ","));
        int e_knees = atoi(strtok(NULL, ","));
        double e_slope = atof(strtok(NULL, ",")), e_kpos = atof(strtok(NULL, ","));
        for (int k = 0; k < 256; ++k) v[k] = (uint16_t)atoi(strtok(NULL, ","));
        for (int k = 0; k < 256; ++k) i[k] = (uint16_t)atoi(strtok(NULL, ","));

        iv_features_t f;
        iv_extract(v, i, 256, (iv_real)ref, &cal, &base, &ws, &f);
        iv_label_t c_pred = iv_classify(&f, 1);
        if (c_pred != py_pred) ++label_diff;
        if (c_pred == truth) ++true_ok;
        if (f.n_knees != e_knees) ++knee_diff;
        double r[4] = { fabs(f.isc_rel - e_isc) / fmax(1.0, fabs(e_isc)), fabs(f.ff_rel - e_ff) / fmax(1.0, fabs(e_ff)),
                        fabs(f.slope_rel - e_slope) / fmax(1.0, fabs(e_slope)), fabs(f.knee_rel - e_kpos) / fmax(1.0, fabs(e_kpos)) };
        for (int q = 0; q < 4; ++q) if (r[q] > worst) worst = r[q];
        if (!(close_enough(f.isc_rel, e_isc, 1e-3) && close_enough(f.ff_rel, e_ff, 1e-3) &&
              close_enough(f.slope_rel, e_slope, 2e-3) && close_enough(f.knee_rel, e_kpos, 1e-3))) ++feat_diff;
        ++rows;
    }
    fclose(fh);
    printf("vectors: %d sweeps | label differs from Python: %d | knee count differs: %d | feature out of tolerance: %d\n",
           rows, label_diff, knee_diff, feat_diff);
    printf("         worst relative feature error: %.2e | C label equals TRUE class: %d/%d (simulated data)\n", worst, true_ok, rows);
    CHECK(rows == 400, "expected 400 vectors");
    CHECK(label_diff == 0, "C labels must equal Python labels");
    CHECK(knee_diff == 0, "knee counts must match");
    CHECK(feat_diff == 0, "features must match within tolerance");
}

static void test_filter(void)
{
    iv_filter_t f; iv_filter_init(&f);
    const uint8_t DEB = 3; const uint32_t HB = 1000;
    CHECK(iv_filter_update(&f, IV_HEALTHY, 0, DEB, HB) == IV_PUB_NONE, "1st healthy not yet published");
    CHECK(iv_filter_update(&f, IV_HEALTHY, 10, DEB, HB) == IV_PUB_NONE, "2nd healthy not yet published");
    CHECK(iv_filter_update(&f, IV_HEALTHY, 20, DEB, HB) == IV_PUB_CHANGE, "3rd healthy publishes");
    CHECK(iv_filter_update(&f, IV_HEALTHY, 500, DEB, HB) == IV_PUB_NONE, "steady: no message");
    CHECK(iv_filter_update(&f, IV_HEALTHY, 1019, DEB, HB) == IV_PUB_NONE, "just before heartbeat: none");
    CHECK(iv_filter_update(&f, IV_HEALTHY, 1020, DEB, HB) == IV_PUB_HEARTBEAT, "heartbeat after 1000 ms");
    CHECK(iv_filter_update(&f, IV_SHADING, 1100, DEB, HB) == IV_PUB_NONE, "glitch 1");
    CHECK(iv_filter_update(&f, IV_HEALTHY, 1200, DEB, HB) == IV_PUB_NONE, "glitch ends, back to healthy");
    CHECK(iv_filter_update(&f, IV_SOILING, 1300, DEB, HB) == IV_PUB_NONE, "soiling 1");
    CHECK(iv_filter_update(&f, IV_SOILING, 1400, DEB, HB) == IV_PUB_NONE, "soiling 2");
    CHECK(iv_filter_update(&f, IV_SOILING, 1500, DEB, HB) == IV_PUB_CHANGE, "soiling 3 publishes");
    CHECK(iv_filter_update(&f, IV_SOILING, 1600, DEB, HB) == IV_PUB_NONE, "no repeat message");
    iv_filter_t g; iv_filter_init(&g);
    (void)iv_filter_update(&g, IV_HEALTHY, 4294967000u, 1, HB);
    CHECK(iv_filter_update(&g, IV_HEALTHY, 4294967200u, 1, HB) == IV_PUB_NONE, "wrap: before heartbeat");
    CHECK(iv_filter_update(&g, IV_HEALTHY, 800u, 1, HB) == IV_PUB_HEARTBEAT, "wrap: heartbeat after rollover");
    printf("filter tests done\n");
}

static void test_classify_fallbacks(void)
{
    iv_features_t f; memset(&f, 0, sizeof f);
    f.ok = 1; f.rel_ok = 1; f.n_knees = 1; f.isc_rel = 0.5f; f.slope_rel = 1.0f;
    CHECK(iv_classify(&f, 0) == IV_UNDETERMINED, "no reference cell: low output is NOT guessed");
    f.rel_ok = 0;
    CHECK(iv_classify(&f, 1) == IV_UNDETERMINED, "no baseline: undetermined");
    f.n_knees = 2;
    CHECK(iv_classify(&f, 0) == IV_SHADING, "a step is recognised even without reference or baseline");
    f.ok = 0;
    CHECK(iv_classify(&f, 1) == IV_UNDETERMINED, "unusable sweep: undetermined");
    printf("fallback tests done\n");
}

static void test_commission_and_persist(void)
{
    iv_commission_t c; iv_commission_init(&c);
    iv_features_t f; memset(&f, 0, sizeof f);
    f.ok = 1; f.isc_ratio = 1.0f; f.FF = 0.75f; f.slope_end = 6.0f; f.knee_pos = 0.8f;
    iv_baseline_t b;
    iv_commission_add(&c, &f); iv_commission_add(&c, &f);
    CHECK(iv_commission_finish(&c, &b) == 0 && b.valid == 0, "2 sweeps are not enough to commission");
    f.isc_ratio = 1.1f; iv_commission_add(&c, &f);
    CHECK(iv_commission_finish(&c, &b) == 1 && b.valid == 1, "3 sweeps commission");
    CHECK(fabsf(b.isc_ratio - 1.0333333f) < 1e-5f, "baseline is the average");

    uint16_t table[IV_MAX_POINTS];
    for (int k = 0; k < (int)IV_MAX_POINTS; ++k) table[k] = (uint16_t)(1000 + 5 * k);
    iv_persist_t p; iv_persist_make(&p, &b, table);
    CHECK(iv_persist_check(&p) == 1, "fresh block passes the checksum");
    iv_persist_t q = p; ((uint8_t *)&q)[100] ^= 0x01u;           /* one flipped bit = a half-written block */
    CHECK(iv_persist_check(&q) == 0, "a single flipped bit is detected");
    q = p; q.magic = 0;
    CHECK(iv_persist_check(&q) == 0, "erased/blank flash is rejected");
    CHECK(iv_crc16((const uint8_t *)"123456789", 9) == 0x29B1u, "CRC-16/CCITT-FALSE check value");
    printf("commission and persistence tests done (flash block = %u bytes)\n", (unsigned)sizeof(iv_persist_t));
}

int main(void)
{
    printf("workspace RAM: %u bytes (analytics budget 8192)\n", (unsigned)IV_WS_BYTES);
    test_vectors("vectors.csv");
    test_filter();
    test_classify_fallbacks();
    test_commission_and_persist();
    printf(failures ? "\n%d FAILURE(S)\n" : "\nALL TESTS PASSED\n", failures);
    return failures ? 1 : 0;
}
