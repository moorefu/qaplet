/* SPDX-License-Identifier: MIT */
/* POSIX CLI retirement regression. Link only into the controlled test APE. */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include <errno.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

extern int __real_pthread_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
extern int __real_pthread_tryjoin_np(pthread_t, void **);
extern qaplet_code __real_qaplet_destroy(qaplet_runtime *, qaplet_diagnostic *);

static pthread_t relay;
static void *(*relay_entry)(void *);
static pthread_mutex_t gate = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t released = PTHREAD_COND_INITIALIZER;
static int allow_return, hold, joined;

static void *delay_return(void *arg) {
  void *result = relay_entry(arg);
  /* The real entry has broadcast completion. Keep the pthread alive until
     the actual owner observes EBUSY, or through the entire cleanup budget. */
  pthread_mutex_lock(&gate);
  while (!allow_return) pthread_cond_wait(&released, &gate);
  pthread_mutex_unlock(&gate);
  return result;
}

int __wrap_pthread_create(pthread_t *id, const pthread_attr_t *attr,
                          void *(*entry)(void *), void *arg) {
  if (relay_entry) return __real_pthread_create(id, attr, entry, arg);
  relay_entry = entry;
  const char *mode = getenv("QAPLET_TEST_RELAY");
  hold = mode && !strcmp(mode, "hold");
  int error = __real_pthread_create(id, attr, delay_return, arg);
  if (!error) relay = *id;
  return error;
}

int __wrap_pthread_tryjoin_np(pthread_t id, void **result) {
  int tracked = !joined && pthread_equal(id, relay);
  int error = __real_pthread_tryjoin_np(id, result);
  if (tracked && error == EBUSY) {
    write(2, "busy\n", 5);
    if (!hold) {
      pthread_mutex_lock(&gate);
      allow_return = 1;
      pthread_cond_signal(&released);
      pthread_mutex_unlock(&gate);
    }
  } else if (tracked && !error) {
    joined = 1;
    write(2, "joined\n", 7);
  }
  return error;
}

qaplet_code __wrap_qaplet_destroy(qaplet_runtime *runtime, qaplet_diagnostic *diagnostic) {
  if (!joined) _Exit(90);
  write(2, "destroy\n", 8);
  return __real_qaplet_destroy(runtime, diagnostic);
}
