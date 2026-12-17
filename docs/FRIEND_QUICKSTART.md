# FRIEND_QUICKSTART: from an empty FSP project to the first sweep

You are the hardware owner. The software owner wrote the application and tested it on a PC. Your job here is the thin
layer between that application and the RA6E2. Do the steps in order and test each one. Do not skip ahead.

## What you receive
`firmware_core/` contains: `iv_core.c/.h`, `iv_tree.h` (generated, do not edit), `iv_app.c/.h`, `hal.h`,
`hal_ra6e2_TEMPLATE.c`, `main_ra6e2_TEMPLATE.c`. None of it contains Renesas code except the two templates.

## Rules
* Never invent a function name. If a call in the template does not exist, find the right one in the FSP-generated `hal_data.h` or the FSP docs.
* Test after every step. Write what you saw in the logbook.
* Q1 gets hot in the middle of a sweep. Heatsink on. Keep Phase 1 sweeps short and spaced out.
* Do not connect the panel string to the kit until steps 1 to 4 pass with a bench pot or the 3.3 V pin as the input.

## Steps
1. **Project builds.** Create the RA6E2 project with the toolchain the kit manual names. Build. Blink an LED.
2. **Serial.** Configure the UART. Print "hello". Confirm the baud rate matches what the PC uses (default in the logger: 115200).
3. **Add the application.** Copy the `firmware_core` files into the project's `src` folder (except the two TEMPLATE files, which you rename and fill in). Make `hal_entry()` look like `main_ra6e2_TEMPLATE.c`. Stub every function in `hal.h` to return 0. Build.
4. **First proof.** Implement `hal_uart_write` and `hal_uart_readline`, plus `hal_millis` and `hal_sleep_ms`. Flash. In a terminal type `?` + Enter. You must see a line starting `STATUS,flash_ok=0,baseline=0,sweeps=0`. At this point the whole application is running on the chip.
5. **Analog inputs.** Implement `hal_read_ref_code` and `hal_read_ntc_code` (polled ADC). Put a pot on an input and see the number move.
6. **Gate output.** Implement the gate output and `hal_gate_off`. Write codes and measure the pin with the multimeter. Make a table of code versus voltage. Decide DAC12 or PWM + RC and write it down.
7. **Sweep, Phase 1.** Implement `hal_sweep` as a CPU loop (see the template). With the real string connected and a heatsink on Q1, type `S`. You must see an `SW,...` line and an `FT,...` line. Save the line. Check that index 0 of the V data is the HIGH voltage.
8. **Calibrate.** Measure resistors, gain and offset (hardware plan). Update the `iv_cal_t` values in `hal_entry()`. Find the gate window (lowest code where current starts, highest where it stops rising). Run the gate-table tool on the PC with the logged sweep (software owner does this).
9. **Commission.** With the string clean and unshaded, type `C`. You should see `OK,baseline stored in flash`. Power-cycle: the boot message must say the flash block is OK.
10. **Diagnose.** Shade a panel and watch the `FT` label change. Then apply the other faults.
10b. **Backward sweep.** Type `B`: a sweep with the gate going high to low. The data come back in the standard order, so you compare it with a forward `S` sweep to see whether the sweep is too fast.
11. **Wi-Fi.** Implement `hal_wifi_publish`. The software owner runs the broker; a message must appear in the listener.
12. **Phase 2.** Only now replace the CPU loop with the hardware chain (GPT, ELC, ADC, DTC, DAC) and measure CPU load and sweep time.

## What to send back after each step
A screenshot or the text you saw, and one sentence on anything surprising.
