#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>
int main(void) {
  int fd = open("qaplet/app.qjb", O_RDONLY);
  if (fd < 0) { perror("open"); return 2; }
  char buf[64] = {0};
  ssize_t n = read(fd, buf, sizeof(buf)-1);
  close(fd);
  if (n < 0) { perror("read"); return 3; }
  printf("probe2:%.*s\n", (int)n, buf);
  return 0;
}
