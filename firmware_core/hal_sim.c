/* hal_sim.c - a pretend board for the PC. Feeds the application recorded SIMULATED sweeps from vectors.csv
 * and prints everything the real board would send. For testing the application logic only. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "hal.h"
#include "hal_sim.h"

#define MAXV 400
static uint16_t V[MAXV][256], I[MAXV][256], REF[MAXV];
static char     TRUTH[MAXV][12];
static int      nvec = 0, cur = 0, just_swept = 0;
static uint32_t now_ms = 0;
static iv_persist_t flash_block; static int flash_written = 0;
static char     queue[8][1900]; static int qn = 0;
static int      drift_next = 0, dark_ref = 0;
int             sim_publish_count = 0, sim_publish_fail = 0;
char            sim_last_payload[256];

int  sim_load(const char *path, double burden_ohm)
{
    static char line[32768]; FILE *fh = fopen(path, "r"); if (!fh) return 0;
    while (nvec < MAXV && fgets(line, sizeof line, fh)) {
        char *t = strtok(line, ","); strncpy(TRUTH[nvec], t, 11); strtok(NULL, ",");
        double ref_A = atof(strtok(NULL, ",")); for (int k = 0; k < 5; ++k) strtok(NULL, ",");
        REF[nvec] = (uint16_t)lround(ref_A * burden_ohm / (3.3 / 4096.0));
        for (int k = 0; k < 256; ++k) V[nvec][k] = (uint16_t)atoi(strtok(NULL, ","));
        for (int k = 0; k < 256; ++k) I[nvec][k] = (uint16_t)atoi(strtok(NULL, ","));
        ++nvec;
    }
    fclose(fh); return nvec;
}
void sim_seek(int index) { cur = index; just_swept = 0; }
const char *sim_truth(int index) { return TRUTH[index]; }
void sim_push_line(const char *s) { strncpy(queue[qn++], s, 1899); }
void sim_inject_light_drift(void) { drift_next = 1; }
void sim_set_dark_reference(int on) { dark_ref = on; }
uint32_t sim_now(void) { return now_ms; }

uint32_t hal_millis(void) { return now_ms; }
void     hal_sleep_ms(uint32_t ms) { now_ms += ms; }
uint8_t  hal_sweep(const uint16_t *g, uint16_t n, uint16_t *v, uint16_t *i)
{
    if (cur >= nvec || n != 256) return 0;
    if (g[0] > g[n - 1]) {                       /* a backward sweep delivers the data in reverse order */
        for (int k = 0; k < 256; ++k) { v[k] = V[cur][255 - k]; i[k] = I[cur][255 - k]; }
    } else { memcpy(v, V[cur], 512); memcpy(i, I[cur], 512); }
    just_swept = 1; return 1;
}
void     hal_gate_off(void) {}
uint16_t hal_read_ref_code(void)
{
    uint16_t r = REF[cur < nvec ? cur : nvec - 1];
    if (dark_ref) r = 5;
    if (just_swept) { just_swept = 0; ++cur; if (drift_next) { r = (uint16_t)(r * 1.2); drift_next = 0; } }
    return r;
}
uint16_t hal_read_ntc_code(void) { return 1500; }
uint8_t  hal_store_read(iv_persist_t *p) { if (!flash_written) return 0; *p = flash_block; return 1; }
uint8_t  hal_store_write(const iv_persist_t *p) { flash_block = *p; flash_written = 1; return 1; }
void     hal_uart_write(const char *s) { fputs(s, stdout); }
uint16_t hal_uart_readline(char *buf, uint16_t size)
{
    if (!qn) return 0;
    strncpy(buf, queue[0], size - 1); buf[size - 1] = 0;
    memmove(queue[0], queue[1], (size_t)(qn - 1) * sizeof queue[0]); --qn;
    return (uint16_t)strlen(buf);
}
uint8_t  hal_wifi_publish(const char *topic, const char *payload, uint8_t retained)
{
    (void)retained; ++sim_publish_count; strncpy(sim_last_payload, payload, 255);
    printf("MQTT> %s %s\n", topic, payload); return 1;
}
