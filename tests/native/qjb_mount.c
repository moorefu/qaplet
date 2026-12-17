/* SPDX-License-Identifier: MIT */
#include "qjb_mount.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); goto cleanup; } } while (0)
#define ROOT "qjb://0000000000000001/app"

static int relative_urls(const qjb_mount *m, const char *base) {
  size_t n = strlen(base);
  char url[QJB_URL_CAPACITY];
  const char target[] = "../dir/./sub/../a%20b%2B%40.json";
  CHECK(!qjb_mount_relative(m, base, n, target, sizeof(target) - 1, url));
  CHECK(!strcmp(url, ROOT "/dir/a%20b%2B%40.json"));
  CHECK(!qjb_mount_relative(m, base, n, "./data", 6, url));
  CHECK(!strcmp(url, base));
  CHECK(qjb_mount_write(m, url, strlen(url)) == EROFS);

  qjb_info info;
  unsigned char byte = 0x51;
  CHECK(!qjb_mount_relative(m, base, n, "../absent", 9, url));
  CHECK(!strcmp(url, ROOT "/absent"));
  CHECK(qjb_mount_stat(m, url, strlen(url), &info) == ENOENT);
  CHECK(qjb_mount_read(m, url, strlen(url), &byte, 1) == ENOENT && byte == 0x51);

  CHECK(!qjb_mount_relative(m, base, n, "././..", 6, url));
  CHECK(!strcmp(url, ROOT));
  CHECK(qjb_mount_relative(m, ROOT, strlen(ROOT), "./x", 3, url) == EISDIR);
  CHECK(qjb_mount_relative(m, ROOT "/dir", strlen(ROOT "/dir"), "./x", 3, url) == EISDIR);
  CHECK(qjb_mount_relative(m, ROOT "/absent", strlen(ROOT "/absent"), "./x", 3, url) == ENOENT);
  const char alias[] = ROOT "/assets/%64ata";
  CHECK(qjb_mount_relative(m, alias, sizeof(alias) - 1, "./x", 3, url) == EINVAL);
  CHECK(qjb_mount_relative(m, base, n + 1, "./x", 3, url) == EINVAL);
  CHECK(qjb_mount_relative(m, NULL, n, "./x", 3, url) == EINVAL);
  CHECK(qjb_mount_relative(m, base, n, NULL, 3, url) == EINVAL);
  CHECK(qjb_mount_relative(m, base, n, "./x", 3, NULL) == EINVAL);
  CHECK(qjb_mount_relative(m, base, SIZE_MAX, "./x", 3, url) == EINVAL);
  CHECK(qjb_mount_relative(m, base, n, "./x", SIZE_MAX, url) == EINVAL);
  CHECK(qjb_mount_relative(m, base, n, "./x\0y", 5, url) == EINVAL);
  const char *reject[] = {
    "", ".", "..", "./", "../", "data", "pkg/sub", "/app/data", "//host/x", "file:///x",
    ROOT "/assets/data", "qjb://0000000000000002/app/x", "./qjb://0000000000000002/app/x",
    "C:/x", "./C:/x", "./C%3Ax", ".\\data", "./a\\b", "./%5C", "./a//b", "..//a", "./a/",
    "../../app/main.mjs", "./a/../../..", ".././../.qaplet/app.json", "./a/../../../app/x",
    "./a?b", "./a#b", "./a b", "./a+b", "./%", "./%2", "./%GG", "./%2b", "./%2F", "./%00",
    "./%2E/x", "./.%2E/x", "./%2e%2e/x", "./%252E", "./%64ata", "./%7F", "./%FF", "./\xc3\xa9",
    "./bad./../data", "./bad%20/../data", "./NUL.txt/../data", "../ASSETS/../x", "./x%00/../data"
  };
  for (size_t i = 0; i < sizeof(reject)/sizeof(*reject); ++i) {
    CHECK(qjb_mount_relative(m, base, n, reject[i], strlen(reject[i]), url) == EINVAL);
    CHECK(!strcmp(url, ROOT));
  }
  return 0;
cleanup:
  return 2;
}

static int relative_limits(const qjb_mount *m, const char *base) {
  size_t n = strlen(base);
  char url[QJB_URL_CAPACITY], ref[QJB_URL_CAPACITY] = "../";
  /* 508 bytes of filename fit below app/, even with percent expansion. */
  size_t used = 3;
  for (int i = 0; i < QJB_MAX_PATH - 5; ++i) {
    memcpy(ref + used, "%20", 3);
    used += 3;
  }
  memcpy(ref + used, "xy", 2);
  CHECK(!qjb_mount_relative(m, base, n, ref, used + 1, url));
  CHECK(strlen(url) == strlen(ROOT "/") + used - 3 + 1);
  CHECK(qjb_mount_relative(m, base, n, ref, used + 2, url) == EINVAL);

  /* Bound the input even when the long component is removed. */
  memset(ref + 3, 'a', QJB_MAX_PATH - 8);
  memcpy(ref + QJB_MAX_PATH - 5, "/../xy", 6);
  CHECK(!qjb_mount_relative(m, base, n, ref, QJB_MAX_PATH, url));
  CHECK(!strcmp(url, ROOT "/x"));
  CHECK(qjb_mount_relative(m, base, n, ref, QJB_MAX_PATH + 1, url) == EINVAL);

  /* An in-budget reference can still exceed 512 on the way to app/assets/data. */
  memcpy(ref, "./", 2);
  memset(ref + 2, 'a', 502);
  memcpy(ref + 504, "/../data", 8);
  CHECK(qjb_mount_relative(m, base, n, ref, 512, url) == EINVAL);

  /* 31 or 32 copies of "./" followed by x. Count dots even if discarded. */
  char dots[32 * 2 + 1];
  for (int i = 0; i < 32; ++i) memcpy(dots + 2 * i, "./", 2);
  dots[sizeof(dots) - 1] = 'x';
  CHECK(!qjb_mount_relative(m, base, n, dots + 2, sizeof(dots) - 2, url));
  CHECK(qjb_mount_relative(m, base, n, dots, sizeof(dots), url) == EINVAL);

  /* app/assets leaves room for 30 more segments. */
  char deep[2 + 30 * 2 + 1] = "./";
  for (int i = 0; i < 30; ++i) memcpy(deep + 2 + 2 * i, "x/", 2);
  deep[sizeof(deep) - 1] = 'x';
  CHECK(!qjb_mount_relative(m, base, n, deep, sizeof(deep) - 2, url));
  CHECK(qjb_mount_relative(m, base, n, deep, sizeof(deep), url) == EINVAL);
  return 0;
cleanup:
  return 2;
}

/* Drop ownership even if close reports an error. The descriptor number
 * may already have been reused by the time the error path runs. */
static int close_fd(int *fd) {
  int owned = *fd;
  *fd = -1;
  return owned < 0 ? 0 : close(owned);
}

static int isolated(const char *first, const char *second) {
  qjb_mount a = {0}, b = {0};
  int left = open(first, O_RDONLY), right = open(second, O_RDONLY);
  CHECK(left >= 0 && right >= 0);
  int slot = fcntl(left, F_DUPFD_CLOEXEC, 0);
  int sibling = fcntl(left, F_DUPFD_CLOEXEC, 0);
  /* Keep the numbers for the EBADF probes, but release both before checking. */
  int sibling_closed = sibling >= 0 && !close(sibling);
  int slot_closed = slot >= 0 && !close(slot);
  CHECK(sibling_closed && slot_closed);
  for (int i = 0; i < 16; ++i) {
    uint64_t id = UINT64_C(0xabcdef0123456789) + 2 * i;
    CHECK(!qjb_mount_open(&a, left, id, 64));
    CHECK(!qjb_mount_open(&b, right, id + 1, 64));
    char one[QJB_URL_CAPACITY], two[QJB_URL_CAPACITY];
    CHECK(!qjb_mount_url(&a, "app/main.mjs", 12, one));
    CHECK(!qjb_mount_url(&b, "app/main.mjs", 12, two));
    if (!i) CHECK(!strcmp(one, "qjb://abcdef0123456789/app/main.mjs"));
    char data[64] = {0};
    CHECK(qjb_mount_read(&a, two, strlen(two), data, sizeof(data)) == EINVAL);
    CHECK(qjb_mount_read(&b, one, strlen(one), data, sizeof(data)) == EINVAL);
    CHECK(!data[0]);
    char resolved[QJB_URL_CAPACITY];
    CHECK(qjb_mount_relative(&a, two, strlen(two), "./x", 3, resolved) == EINVAL);
    CHECK(qjb_mount_relative(&a, one, strlen(one), two, strlen(two), resolved) == EINVAL);
    CHECK(qjb_mount_relative(&a, one, strlen(one), "../app/x", 8, resolved) == EINVAL);
    CHECK(!qjb_mount_relative(&a, one, strlen(one), "./main.mjs", 10, resolved));
    CHECK(!strcmp(resolved, one));
    CHECK(!qjb_mount_read(&a, one, strlen(one), data, sizeof(data)));
    CHECK(!memcmp(data, "export default 42;\n", 19));
    CHECK(!qjb_mount_read(&b, two, strlen(two), data, sizeof(data)));
    CHECK(!memcmp(data, "export default 43;\n", 19));
    one[6] = 'A';
    CHECK(qjb_mount_relative(&a, one, strlen(one), "./x", 3, resolved) == EINVAL);
    CHECK(qjb_mount_read(&a, one, strlen(one), data, sizeof(data)) == EINVAL);
    qjb_mount_close(&b);
    qjb_mount_close(&a);
    CHECK(fcntl(slot, F_GETFD) == -1 && errno == EBADF);
    CHECK(fcntl(sibling, F_GETFD) == -1 && errno == EBADF);
  }
  CHECK(!close_fd(&left) && !close_fd(&right));
  return 0;

cleanup:
  qjb_mount_close(&b);
  qjb_mount_close(&a);
  close_fd(&right);
  close_fd(&left);
  return 2;
}

static int ranges(const char *package, const char *name, const char *position, const char *size) {
  int result = 2;
  int fd = open(package, O_RDONLY);
  qjb_mount mount = {0}, limited = {0};
  char url[QJB_URL_CAPACITY], other[QJB_URL_CAPACITY];
  unsigned char data[8194];
  memset(data, 0x51, sizeof(data));
  uint64_t offset = strtoull(position, NULL, 10);
  uint64_t count = strtoull(size, NULL, 10);
  CHECK(fd >= 0 && count <= sizeof(data) - 2 && lseek(fd, 7, SEEK_SET) == 7);
  CHECK(!qjb_mount_open(&mount, fd, 1, 16 << 20));
  CHECK(!qjb_mount_open(&limited, fd, 2, 1));
  CHECK(!qjb_mount_url(&mount, name, strlen(name), url));
  CHECK(!qjb_mount_url(&limited, name, strlen(name), other));
  size_t n = strlen(url);
  qjb_info info;
  CHECK(!qjb_mount_stat(&mount, url, n, &info) && !info.directory);
  CHECK(qjb_mount_read_range(&mount, other, n, 0, data, 0) == EINVAL);
  CHECK(qjb_mount_read_range(&mount, ROOT, strlen(ROOT), 0, data, 0) == EISDIR);
  CHECK(qjb_mount_read_range(&mount, ROOT "/missing", strlen(ROOT "/missing"), 0, data, 0) == ENOENT);
  CHECK(qjb_mount_read_range(&mount, url, n, 0, NULL, 0) == EINVAL);
  CHECK(qjb_mount_read_range(&mount, url, n, UINT64_MAX, data, 0) == ERANGE);
  CHECK(qjb_mount_read_range(&mount, url, n, info.length, data, SIZE_MAX) == ERANGE);
  if (info.length > 1)
    CHECK(qjb_mount_read_range(&limited, other, n, 0, data, 1) == EFBIG);
  int rc = qjb_mount_read_range(&mount, url, n, offset, data + 1, count);
  CHECK(data[0] == 0x51 && data[count + 1] == 0x51);
  CHECK(lseek(fd, 0, SEEK_CUR) == 7);
  qjb_mount_close(&mount);
  CHECK(qjb_mount_read_range(&mount, url, n, 0, data, 0) == EBADF);
  if (offset > info.length || count > info.length - offset) {
    CHECK(rc == ERANGE);
    for (size_t i = 1; i <= count; ++i) CHECK(data[i] == 0x51);
    result = 3;
  } else if (rc == EIO) {
    for (size_t i = 1; i <= count; ++i) CHECK(!data[i]);
    result = 4;
  } else {
    CHECK(!rc && fwrite(data + 1, 1, count, stdout) == count);
    CHECK(fflush(stdout) == 0);
    result = 0;
  }
cleanup:
  qjb_mount_close(&limited);
  qjb_mount_close(&mount);
  if (close_fd(&fd)) return 2;
  return result;
}

int main(int argc, char **argv) {
  if (argc == 6 && !strcmp(argv[1], "--range")) return ranges(argv[2], argv[3], argv[4], argv[5]);
  if (argc == 4 && !strcmp(argv[1], "--isolated")) return isolated(argv[2], argv[3]);
  qjb_mount mount = {0}, other = {0};
  unsigned char *buffer = NULL;
  int fd = -1, status = 2;
  CHECK(argc == 3);
  fd = open(argv[1], O_RDONLY);
  CHECK(fd >= 0 && lseek(fd, 7, SEEK_SET) == 7);
  CHECK(qjb_mount_open(&mount, fd, 0, 32) == EINVAL);
  CHECK(qjb_mount_open(&mount, fd, 1, 16 << 20) == 0);
  CHECK(qjb_mount_open(&mount, fd, 1, 1) == EBUSY);
  CHECK(qjb_mount_open(&other, fd, 2, 1) == 0);
  char url[QJB_URL_CAPACITY], second[QJB_URL_CAPACITY];
  CHECK(!qjb_mount_url(&mount, argv[2], strlen(argv[2]), url));
  CHECK(!qjb_mount_url(&other, argv[2], strlen(argv[2]), second));
  CHECK(strcmp(url, second));
  qjb_info info;
  CHECK(qjb_mount_stat(&other, url, strlen(url), &info) == EINVAL);
  CHECK(qjb_mount_stat(&mount, second, strlen(second), &info) == EINVAL);
  CHECK(!qjb_mount_stat(&mount, ROOT, strlen(ROOT), &info) && info.directory);
  if (!strcmp(argv[2], "app/assets/data")) {
    if (relative_urls(&mount, url) || relative_limits(&mount, url)) goto cleanup;
    CHECK(!qjb_mount_stat(&mount, ROOT "/assets", strlen(ROOT "/assets"), &info) && info.directory);
    CHECK(!qjb_mount_stat(&mount, ROOT "/dir", strlen(ROOT "/dir"), &info) && info.directory);
    CHECK(qjb_mount_stat(&mount, ROOT "/di", strlen(ROOT "/di"), &info) == ENOENT);
  }
  char edge[513];
  memcpy(edge, "app/", 4);
  memset(edge + 4, ' ', 508);
  edge[511] = 'a';
  CHECK(!qjb_mount_url(&mount, edge, 512, second));
  CHECK(qjb_mount_stat(&mount, second, strlen(second), &info) == ENOENT);
  CHECK(qjb_mount_url(&mount, edge, 513, second) == EINVAL);
  CHECK(!qjb_mount_url(&other, argv[2], strlen(argv[2]), second));
  unsigned char byte = 0x51;
  CHECK(qjb_mount_read(&mount, ROOT, strlen(ROOT), &byte, 1) == EISDIR);
  CHECK(qjb_mount_read(&other, second, strlen(second), &byte, 1) == EFBIG && byte == 0x51);
  CHECK(qjb_mount_write(&mount, url, strlen(url)) == EROFS);
  CHECK(qjb_mount_write(&mount, ROOT "/absent", strlen(ROOT "/absent")) == EROFS);
  CHECK(qjb_mount_stat(&mount, ROOT "/absent", strlen(ROOT "/absent"), &info) == ENOENT);
  const char *reject[] = {
    "file:///app/main.mjs", "C:\\app\\main.mjs", "qjb://1/app/main.mjs", "qjb://0000000000000001/.qaplet/app.json",
    ROOT "/", ROOT "/.", ROOT "/../file", ROOT "/dir/..", ROOT "//main.mjs", ROOT "/x\\y",
    ROOT "/a?b", ROOT "/a#b", ROOT "/%00", ROOT "/%2e%2e/x", ROOT "/%2F", ROOT "/%6Dain.mjs",
    ROOT "/a%2fb", ROOT "/a b", ROOT "/a%25b", ROOT "/CON", ROOT "/x%3Ay", ROOT "/missing."
  };
  for (size_t i = 0; i < sizeof(reject)/sizeof(*reject); ++i)
    CHECK(qjb_mount_stat(&mount, reject[i], strlen(reject[i]), &info) == EINVAL);
  CHECK(qjb_mount_stat(&mount, ROOT "\0file", sizeof(ROOT "\0file") - 1, &info) == EINVAL);
  CHECK(qjb_mount_url(&mount, "app/x\0hidden", 12, second) == EINVAL);
  CHECK(qjb_mount_url(&mount, ".qaplet/app.json", 16, second) == EINVAL);
  CHECK(!qjb_mount_stat(&mount, url, strlen(url), &info) && !info.directory && info.length > 1);
  /* Resolve the actual operand, including encoded names and damaged payloads. */
  char ref[QJB_URL_CAPACITY];
  int len = snprintf(ref, sizeof(ref), "./%s", strrchr(url, '/') + 1);
  CHECK(len > 0 && (size_t)len < sizeof(ref));
  CHECK(!qjb_mount_relative(&mount, url, strlen(url), ref, len, second));
  CHECK(!strcmp(second, url));
  CHECK(qjb_mount_read(&mount, url, strlen(url), &byte, 1) == ENOBUFS && byte == 0x51);
  buffer = malloc(info.length);
  CHECK(buffer);
  int error = qjb_mount_read(&mount, url, strlen(url), buffer, info.length);
  CHECK(lseek(fd, 0, SEEK_CUR) == 7);
  CHECK(!close_fd(&fd));
  if (error) {
    CHECK(error == EIO);
    for (size_t i = 0; i < info.length; ++i) CHECK(!buffer[i]);
  } else {
    CHECK(!qjb_mount_read(&mount, second, strlen(second), buffer, info.length));
    CHECK(printf("%s\n", url) > 0);
    CHECK(fwrite(buffer, 1, info.length, stdout) == info.length);
    CHECK(fflush(stdout) == 0);
  }
  qjb_mount_close(&mount);
  CHECK(qjb_mount_stat(&mount, url, strlen(url), &info) == EBADF);
  CHECK(qjb_mount_read(&mount, url, strlen(url), &byte, 1) == EBADF);
  CHECK(qjb_mount_write(&mount, url, strlen(url)) == EBADF);
  CHECK(qjb_mount_relative(&mount, url, strlen(url), "./x", 3, second) == EBADF);
  status = error ? 1 : 0;

cleanup:
  free(buffer);
  qjb_mount_close(&mount);
  qjb_mount_close(&other);
  close_fd(&fd);
  return status;
}
