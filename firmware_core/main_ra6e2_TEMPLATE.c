/*
 * main_ra6e2_TEMPLATE.c - what goes in the FSP project's entry function (src/hal_entry.c). VERIFY the entry name.
 *
 * Copy into the project's src folder: iv_core.c/.h, iv_tree.h, iv_app.c/.h, hal.h and hal_ra6e2.c (the filled template).
 * Fill the calibration from the MEASURED hardware values (hardware plan, Stage H2/H3), not from the design values.
 */
#include "iv_app.h"
/* #include "hal_data.h" */

static iv_app_t app;                   /* about 5.7 KB: keep it static, not on the stack */

void hal_entry(void)                   /* VERIFY: FSP projects normally start here */
{
    const iv_cal_t cal = {
        3.3f / 4096.0f,                /* lsb_v: ADC reference / 4096 (VERIFY the real reference) */
        10.0f / 66.0f,                 /* div_ratio: MEASURED 10k / (56k + 10k) */
        0.47f,                         /* shunt_ohm: MEASURED */
        11.0f,                         /* amp_gain: MEASURED (1 + Rf/Rg) */
        0.0f,                          /* i_offset_codes: ADC code with Q1 off and no current, MEASURED */
        2.2f                           /* ref_burden_ohm: MEASURED */
    };
    /* ... FSP: open and configure UART, ADC, DAC (or GPT PWM), flash, timers here ... */
    iv_app_init(&app, &cal);
    for (;;) {
        iv_app_step(&app);
    }
}
