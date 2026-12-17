/* SPDX-License-Identifier: MIT */
#include "qjb_verify.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static int stop_after_chunk(void *context, const unsigned char *chunk, size_t size) {
  size_t *seen = context;
  (void)chunk;
  *seen += size;
  return -1;
}

static int check_stream(const qjb_index *idx) {
  const qjb_member *app = qjb_index_at(idx, 0);
  qjb_member copy = *app;
  unsigned char buffer[7];
  size_t seen = 0;
  if (!qjb_index_stream(idx, &copy, buffer, sizeof(buffer), stop_after_chunk, &seen) ||
      !qjb_index_stream(idx, app, buffer, 0, stop_after_chunk, &seen) || seen) return -1;
  if (!qjb_index_stream(idx, app, buffer, sizeof(buffer), stop_after_chunk, &seen) ||
      seen != sizeof(buffer)) return -1;
  return 0;
}

/* Only a NULL result from qjb_verify is a content rejection. */
enum { CONTENT_REJECTED = 1, MISSING_INPUT = 2, INDEX_REJECTED = 3, FIXTURE_ERROR = 4 };

int main(int argc, char **argv) {
  if (argc != 2) return FIXTURE_ERROR;
  int fd = open(argv[1], O_RDONLY);
  if (fd < 0) return errno == ENOENT ? MISSING_INPUT : FIXTURE_ERROR;
  int slot = fcntl(fd, F_DUPFD_CLOEXEC, 0);
  if (slot < 0 || close(slot) || lseek(fd, 7, SEEK_SET) != 7) {
    close(fd);
    return FIXTURE_ERROR;
  }

  char name[QJB_MAX_PATH + 1];
  int status = FIXTURE_ERROR;
  qjb_index *idx = qjb_index_open(fd);
  int unchanged = lseek(fd, 0, SEEK_CUR) == 7;
  if (close(fd) || !unchanged) goto done;
  if (!idx) {
    status = INDEX_REJECTED;
    goto done;
  }
  if (fcntl(slot, F_GETFD) != FD_CLOEXEC) goto done;
  const qjb_member *entry = qjb_verify(idx);
  if (lseek(slot, 0, SEEK_CUR) != 7) goto done;
  if (!entry) {
    status = CONTENT_REJECTED;
    goto done;
  }
  if (qjb_index_find(idx, entry->name) != entry || check_stream(idx)) goto done;
  memcpy(name, entry->name, sizeof(name));
  status = 0;
done:
  qjb_index_close(idx);
  if (fcntl(slot, F_GETFD) != -1 || errno != EBADF) return FIXTURE_ERROR;
  if (status) return status;
  return puts(name) == EOF || fflush(stdout) ? FIXTURE_ERROR : 0;
}
