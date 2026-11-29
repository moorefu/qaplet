/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_CLI_CONSOLE_H
#define QAPLET_CLI_CONSOLE_H

#include <stdbool.h>

/* The pinned x86-64 APE linker resolves the PE entry through WinMain. Capture
 * the inherited Console before Cosmopolitan can change its modes or code
 * pages. At this point the PE imports are ready, but the CRT and TLS are not. */
extern __attribute__((ms_abi)) int __real_WinMain(void);
extern __attribute__((ms_abi)) intptr_t (*__imp_GetStdHandle)(uint32_t);
extern __attribute__((ms_abi)) bool32 (*__imp_GetConsoleMode)(int64_t, uint32_t *);
extern __attribute__((ms_abi)) uint32_t (*__imp_GetConsoleCP)(void);
extern __attribute__((ms_abi)) uint32_t (*__imp_GetConsoleOutputCP)(void);
extern __attribute__((ms_abi)) uint32_t (*__imp_GetLastError)(void);
extern __attribute__((ms_abi)) void (*__imp_SetLastError)(uint32_t);

static struct {
  struct {
    int64_t handle;
    uint32_t mode;
    bool32 valid;
  } streams[3];
  uint32_t input_cp;
  uint32_t output_cp;
} console_bootstrap;

__attribute__((ms_abi)) int __wrap_WinMain(void) {
  uint32_t last_error = __imp_GetLastError();
  for (unsigned i = 0; i < 3; ++i) {
    int64_t handle = __imp_GetStdHandle(-10u - i);
    console_bootstrap.streams[i].handle = handle;
    if (handle && handle != -1)
      console_bootstrap.streams[i].valid = __imp_GetConsoleMode(handle, &console_bootstrap.streams[i].mode);
  }
  console_bootstrap.input_cp = __imp_GetConsoleCP();
  console_bootstrap.output_cp = __imp_GetConsoleOutputCP();
  __imp_SetLastError(last_error);
  return __real_WinMain();
}

static bool restore_console_bootstrap(void) {
  bool restored = true;
  for (unsigned i = 0; i < 3; ++i) {
    if (!console_bootstrap.streams[i].valid) continue;
    int64_t handle = console_bootstrap.streams[i].handle;
    uint32_t saved = console_bootstrap.streams[i].mode;
    uint32_t mode;
    if (GetConsoleMode(handle, &mode) && mode == saved) continue;
    if (!SetConsoleMode(handle, saved) || !GetConsoleMode(handle, &mode) || mode != saved)
      restored = false;
  }
  uint32_t input_cp = console_bootstrap.input_cp;
  uint32_t output_cp = console_bootstrap.output_cp;
  if (input_cp && GetConsoleCP() != input_cp &&
      (!SetConsoleCP(input_cp) || GetConsoleCP() != input_cp))
    restored = false;
  if (output_cp && GetConsoleOutputCP() != output_cp &&
      (!SetConsoleOutputCP(output_cp) || GetConsoleOutputCP() != output_cp))
    restored = false;
  return restored;
}

#endif
