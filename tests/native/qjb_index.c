/* SPDX-License-Identifier: MIT */
#include "qjb_index.h"
#include <errno.h>
#include <fcntl.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(int argc, char **argv) {
  if (argc < 2 || argc > 3) return 2;
  int fd = open(argv[1], O_RDONLY);
  if (fd < 0) return 2;
  if (lseek(fd, 7, SEEK_SET) != 7) return 2;
  if (argc == 3 && !strcmp(argv[2], "--lifetime")) {
    /* The lowest unused fd is the index's duplicate slot. Check it again
     * after every successful close and every rejected directory. */
    int hole = fcntl(fd, F_DUPFD_CLOEXEC, 0);
    if (hole < 0 || close(hole)) return 2;
    int valid = -1;
    for (int i = 0; i < 64; ++i) {
      qjb_index *tmp = qjb_index_open(fd);
      if (!i) valid = !!tmp;
      if (valid != !!tmp || lseek(fd, 0, SEEK_CUR) != 7) return 2;
      if (tmp && fcntl(hole, F_GETFD) != FD_CLOEXEC) return 2;
      qjb_index_close(tmp);
      if (fcntl(hole, F_GETFD) != -1 || errno != EBADF) return 2;
    }
    if (close(fd)) return 2;
    return !valid;
  }
  qjb_index *index = qjb_index_open(fd);
  if (!index) {
    close(fd);
    return 1;
  }
  if (lseek(fd, 0, SEEK_CUR) != 7 || close(fd)) return 2;
  int status = 0;
  if (argc == 3) {
    const qjb_member *m = qjb_index_find(index, argv[2]);
    if (!m) status = 1;
    else {
      unsigned char *p = malloc(m->length + 1);
      if (!p) return 2;
      if (m->length && !qjb_index_read(index, m, p, m->length - 1)) return 2;
      qjb_member copy = *m;
      if (!qjb_index_read(index, &copy, p, m->length)) return 2;
      if (qjb_index_read(index, m, p, m->length)) {
        for (size_t i = 0; i < m->length; ++i) if (p[i]) return 2;
        status = 1;
      }
      else if (fwrite(p, 1, m->length, stdout) != m->length) status = 2;
      free(p);
    }
  } else {
    for (size_t i = 0; i < qjb_index_count(index); ++i) {
      const qjb_member *m = qjb_index_at(index, i);
      if (!m || qjb_index_find(index, m->name) != m) return 2;
      printf("%s\t%u\t%u\t%u\n", m->name, m->offset, m->length, m->crc);
    }
    if (qjb_index_at(index, qjb_index_count(index))) return 2;
  }
  qjb_index_close(index);
  return status;
}
