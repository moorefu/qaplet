/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_FILES_H
#define QAPLET_NODE_FILES_H
#include "runtime_internal.h"
qaplet_code qaplet_node_files_init(qaplet_runtime *);
void qaplet_node_files_shutdown(qaplet_runtime *);
void qaplet_node_files_issue_closes(qaplet_runtime *);
int qaplet_node_files_waiting_closes(qaplet_runtime *);
void qaplet_node_files_release(qaplet_runtime *);
JSValue qaplet_node_files_value(qaplet_runtime *,const char *);
JSModuleDef *qaplet_node_files_load(qaplet_runtime *,const char *);
#endif
