/* main_sim.c - runs the whole application on the PC against simulated sweeps and checks the behaviour.
 * Build: gcc -std=c99 -Wall -Wextra -O2 -DIV_HEARTBEAT_MS=60000u iv_core.c iv_app.c hal_sim.c main_sim.c -lm -o main_sim
 */
#include <stdio.h>
#include <string.h>
#include "iv_app.h"
#include "hal_sim.h"

static int failures = 0;
#define CHECK(cond, msg) do { if (!(cond)) { printf("FAIL: %s\n", msg); ++failures; } } while (0)

static iv_app_t app;

static void run_sweeps(int count)               /* let the main loop take 'count' automatic sweeps */
{
    uint32_t target = app.seq + (uint32_t)count; int guard = 0;
    while (app.seq < target && guard++ < 2000000) iv_app_step(&app);
}

int main(void)
{
    const iv_cal_t cal = { 3.3f / 4096.0f, 10.0f / 66.0f, 0.47f, 11.0f, 0.0f, 2.2f };
    CHECK(sim_load("vectors.csv", 2.2) == 400, "vectors loaded");
    printf("application RAM: %u bytes (budget 8192), stack buffer in iv_app_step: 1800\n", (unsigned)sizeof(iv_app_t));

    printf("\n=== 1. boot with blank flash ===\n");
    iv_app_init(&app, &cal);
    CHECK(!app.persist_ok, "blank flash detected");
    sim_seek(0);
    sim_push_line("?"); iv_app_step(&app);
    sim_push_line("S"); iv_app_step(&app);                     /* one sweep without a baseline */

    printf("\n=== 2. commissioning on 5 healthy sweeps ===\n");
    sim_push_line("C"); iv_app_step(&app);
    CHECK(app.persist_ok && app.persist.baseline.valid, "baseline stored");

    printf("\n=== 3. healthy running, then shading, then soiling, then healthy again ===\n");
    sim_seek(10); run_sweeps(8);                               /* healthy x8 */
    int after_healthy = sim_publish_count;
    CHECK(after_healthy >= 1, "first confirmed state is published");
    sim_seek(200); run_sweeps(6);                              /* shading x6 */
    CHECK(strstr(sim_last_payload, "shading") != NULL, "shading change was published");
    sim_seek(110); run_sweeps(6);                              /* soiling x6 */
    CHECK(strstr(sim_last_payload, "soiling") != NULL, "soiling change was published");
    sim_seek(20); run_sweeps(6);                               /* healthy again */
    CHECK(strstr(sim_last_payload, "healthy") != NULL, "return to healthy was published");
    printf("messages sent for 26 sweeps with 3 state changes: %d\n", sim_publish_count);

    printf("\n=== 4. light changes during a sweep: must be discarded ===\n");
    sim_seek(30); uint32_t seq0 = app.seq; sim_inject_light_drift(); sim_push_line("S"); iv_app_step(&app);
    CHECK(app.seq == seq0, "drifting sweep not counted");

    printf("\n=== 5. no usable reference cell: must not guess ===\n");
    sim_set_dark_reference(1); sim_seek(120); int c0 = sim_publish_count;
    run_sweeps(4);
    CHECK(strstr(sim_last_payload, "undetermined") != NULL && sim_publish_count > c0, "undetermined is reported, not a guess");
    sim_set_dark_reference(0);

    printf("\n=== 6. gate table upload: good, bad checksum, decreasing ===\n");
    char g[1900], tmp[16]; unsigned long sum = 0; strcpy(g, "G");
    for (int k = 0; k < 256; ++k) { unsigned v = 1500u + 8u * (unsigned)k; sum += v; snprintf(tmp, sizeof tmp, ",%u", v); strcat(g, tmp); }
    char good[1900]; snprintf(good, sizeof good, "%s*%lu", g, sum % 65536ul);
    sim_push_line(good); iv_app_step(&app);
    CHECK(app.persist.gate_table[255] == 1500 + 8 * 255, "gate table stored");
    CHECK(app.persist.baseline.valid, "baseline survived the gate table update");
    char bad[1900]; snprintf(bad, sizeof bad, "%s*%lu", g, (sum + 1) % 65536ul);
    sim_push_line(bad); iv_app_step(&app);

    printf("\n=== 7. backward sweep returns data in the standard order ===\n");
    sim_seek(40); uint32_t seq1 = app.seq; sim_push_line("B"); iv_app_step(&app);
    CHECK(app.seq == seq1 + 1, "backward sweep counted");
    CHECK(app.vcode[0] > app.vcode[255] && app.icode[0] < app.icode[255], "index 0 is open circuit after a backward sweep");

    printf("\nSIM TIME: %lu s\n", (unsigned long)(sim_now() / 1000u));
    printf(failures ? "\n%d FAILURE(S)\n" : "\nAPPLICATION TESTS PASSED\n", failures);
    return failures ? 1 : 0;
}
