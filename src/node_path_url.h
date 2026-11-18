/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_PATH_URL_H
#define QAPLET_NODE_PATH_URL_H
#include "runtime_internal.h"
qaplet_code qaplet_node_path_url_init(qaplet_runtime *);
void qaplet_node_path_url_release(qaplet_runtime *);
JSValue qaplet_node_path_url_value(qaplet_runtime *,const char *);
JSModuleDef *qaplet_node_path_url_load(qaplet_runtime *,const char *);
#endif
