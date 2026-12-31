/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_INSTALLER_H
#define QAPLET_INSTALLER_H
#include "runtime_internal.h"
enum { INSTALL_TREE_LIMIT = 12000 };
#ifdef QAPLET_LARGE_ARCHIVES
enum { INSTALL_ARCHIVE_HARD_ENTRIES = 32768 };
#else
enum { INSTALL_ARCHIVE_HARD_ENTRIES = INSTALL_TREE_LIMIT };
#endif
char *install_local_path(JSContext *, JSValueConst, int, size_t);
int installer_index(const char *);
qaplet_code installer_register(qaplet_runtime *);
qaplet_code installer_init(qaplet_runtime *);
void installer_release(qaplet_runtime *);
JSModuleDef *installer_load(qaplet_runtime *, const char *);
qaplet_code install_fs_init(qaplet_runtime *);
qaplet_code install_codec_init(qaplet_runtime *);
void install_fs_shutdown(qaplet_runtime *);
typedef struct install_decoder install_decoder;
typedef struct {
  enum { INSTALL_CODEC_OK, INSTALL_CODEC_INPUT, INSTALL_CODEC_OUTPUT, INSTALL_CODEC_XZ, INSTALL_CODEC_ALLOCATION } kind;
  uint64_t memory;
} install_codec_limit;
install_decoder *install_decoder_open(qaplet_runtime *, int, size_t, size_t, size_t, install_codec_limit *);
const char *install_decoder_step(install_decoder *, const uint8_t *, size_t, int,
                                 size_t *, const uint8_t **, size_t *, int *, install_codec_limit *);
void install_decoder_close(install_decoder *);
#endif
