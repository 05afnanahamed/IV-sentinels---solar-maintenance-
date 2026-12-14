#ifndef HAL_SIM_H
#define HAL_SIM_H
#include <stdint.h>
int  sim_load(const char *path, double burden_ohm);
void sim_seek(int index);
const char *sim_truth(int index);
void sim_push_line(const char *s);
void sim_inject_light_drift(void);
void sim_set_dark_reference(int on);
uint32_t sim_now(void);
extern int sim_publish_count, sim_publish_fail;
extern char sim_last_payload[256];
#endif
