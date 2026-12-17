/* SPDX-License-Identifier: MIT */
/* Probe the ZipOS fd contract, not manifest integrity or execution. */
#include "qjb_index.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

/* Keep the wire values stable for the cross-platform replay. */
enum probe_status {
  PROBE_OK = 0,
  FIXTURE_ERROR = 2,
  ZIP_OPEN_FAILED = 3,
  PREAD_FAILED = 4,
  DUP_FAILED = 5,
  CLOEXEC_FAILED = 6,
  INDEX_REJECTED = 7,
  MEMBER_MISSING = 8,
  READ_FAILED = 9,
  ENV_REJECTED = 10,
};

static enum probe_status probe_fd(int fd) {
  unsigned char byte;
  if (pread(fd, &byte, 1, 1) != 1) {
    perror("pread");
    return PREAD_FAILED;
  }
  int copy = fcntl(fd, F_DUPFD_CLOEXEC, 0);
  if (copy < 0) {
    perror("F_DUPFD_CLOEXEC");
    return DUP_FAILED;
  }
  int flags = fcntl(copy, F_GETFD);
  if (close(copy) || flags < 0 || !(flags & FD_CLOEXEC)) return CLOEXEC_FAILED;
  return PROBE_OK;
}

static enum probe_status read_member(qjb_index *index, const char *name) {
  const qjb_member *member = qjb_index_find(index, name);
  if (!member) return MEMBER_MISSING;
  /* Withhold all output until the requested member's CRC passes. */
  unsigned char *data = malloc(member->length + 1);
  if (!data) return FIXTURE_ERROR;
  enum probe_status rc = PROBE_OK;
  if (qjb_index_read(index, member, data, member->length)) rc = READ_FAILED;
  else if (fwrite(data, 1, member->length, stdout) != member->length || fflush(stdout)) rc = FIXTURE_ERROR;
  free(data);
  return rc;
}

int main(int argc, char **argv) {
  if (argc != 2) return FIXTURE_ERROR;
  /* Cosmo can otherwise source /zip from a relative path in the cwd. */
  if (getenv("COSMOPOLITAN_INIT_ZIPOS") || getenv("COSMOPOLITAN_DISABLE_ZIPOS")) return ENV_REJECTED;
  int fd = open("/zip/qaplet/app.qjb", O_RDONLY);
  if (fd < 0) return ZIP_OPEN_FAILED;
  enum probe_status rc = probe_fd(fd);
  qjb_index *index = qjb_index_open(fd);
  if (close(fd)) rc = FIXTURE_ERROR;
  if (!rc) rc = index ? read_member(index, argv[1]) : INDEX_REJECTED;
  qjb_index_close(index);
  return rc;
}
