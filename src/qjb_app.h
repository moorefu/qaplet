/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_QJB_APP_H
#define QAPLET_QJB_APP_H
#include "qaplet.h"

typedef struct qjb_app qjb_app;
/* Private trusted-app CLI only. One indexed read-only mount per invocation.
 * Bind before entry and keep alive until the runtime is destroyed. */
qaplet_code qjb_app_open(const char *, int embedded, qjb_app **, const char **);
const char *qjb_app_bind(qjb_app *, qaplet_runtime *);
typedef int (*qjb_print)(const char *);
int qjb_app_describe(const qjb_app *, int inspect, int json, qjb_print);
void qjb_app_close(qjb_app *);

#endif
