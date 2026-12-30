/* SPDX-License-Identifier: MIT */
/* Private to the opt-in Windows Desktop host. The worker's existing wait
 * owns the child. Hold a counted duplicate during this one Shell request,
 * never the runtime lock. No JS values or window handles escape this call. */
#include "libc/nt/dll.h"

typedef struct {
  uint32_t pid;
  int64_t hwnd;
  uint32_t (__msabi *owner)(int64_t, uint32_t *);
  int (__msabi *visible)(int64_t);
  int64_t (__msabi *window)(int64_t, unsigned);
  int (__msabi *class_name)(int64_t, char16_t *, int);
} desktop_search;

static int __msabi desktop_candidate(int64_t hwnd, desktop_search *query) {
  uint32_t pid = 0;
  char16_t name[32];
  static const char16_t chromium[] = u"Chrome_WidgetWin_1";
  if (query->owner(hwnd, &pid) && pid == query->pid && query->visible(hwnd) &&
      !query->window(hwnd, 4 /* GW_OWNER */) &&
      query->class_name(hwnd, name, 32) == sizeof(chromium)/2 - 1 &&
      !memcmp(name, chromium, sizeof(chromium))) {
    if (query->hwnd) return 0; /* Ambiguous top-level window. */
    query->hwnd = hwnd;
  }
  return 1;
}

/* Read only the producer's bounded UTF-16 RT_RCDATA resource. Unbranded
 * GUI and CLI images have no such resource and keep the browser default. */
static const char16_t *desktop_id(void) {
  int64_t kernel = GetModuleHandleW(u"kernel32.dll");
  if (!kernel) return NULL;
  int64_t (__msabi *find)(int64_t, uintptr_t, uintptr_t) = GetProcAddress(kernel, "FindResourceW");
  uint32_t (__msabi *size)(int64_t, int64_t) = GetProcAddress(kernel, "SizeofResource");
  int64_t (__msabi *load)(int64_t, int64_t) = GetProcAddress(kernel, "LoadResource");
  const char16_t *(__msabi *lock)(int64_t) = GetProcAddress(kernel, "LockResource");
  if (!find || !size || !load || !lock) return NULL;
  int64_t item = find(0, 1, 10);
  unsigned bytes = item ? size(0, item) : 0;
  if (bytes < 4 || bytes > 258 || bytes % 2) return NULL;
  int64_t data = load(0, item);
  const char16_t *id = data ? lock(data) : NULL;
  if (!id || id[bytes/2-1]) return NULL;
  for (unsigned i = 0; i < bytes/2-1; ++i) {
    unsigned ch = id[i];
    if (!(ch >= 'A' && ch <= 'Z') && !(ch >= 'a' && ch <= 'z') &&
        !(ch >= '0' && ch <= '9') && ch != '.') return NULL;
  }
  return id;
}

typedef struct {
  void *query, *addref;
  uint32_t (__msabi *release)(void *);
  void *count, *at, *get;
  int32_t (__msabi *set)(void *, const void *, const void *);
  int32_t (__msabi *commit)(void *);
} desktop_store;

static void desktop_apply(int64_t child, uint32_t pid, const char16_t *id) {
  int64_t user = GetModuleHandleW(u"user32.dll");
  int64_t shell = GetModuleHandleW(u"shell32.dll");
  if (!user || !shell) return;
  desktop_search q = {pid, 0, GetProcAddress(user, "GetWindowThreadProcessId"),
                      GetProcAddress(user, "IsWindowVisible"), GetProcAddress(user, "GetWindow"),
                      GetProcAddress(user, "GetClassNameW")};
  int (__msabi *enumerate)(int (__msabi *)(int64_t, desktop_search *), desktop_search *) =
      GetProcAddress(user, "EnumWindows");
  int32_t (__msabi *properties)(int64_t, const void *, desktop_store ***) =
      GetProcAddress(shell, "SHGetPropertyStoreForWindow");
  if (!q.owner || !q.visible || !q.window || !q.class_name || !enumerate || !properties ||
      WaitForSingleObject(child, 0) != 258 || !enumerate(desktop_candidate, &q) || !q.hwnd) return;
  /* IID_IPropertyStore and PKEY_AppUserModel_ID, x64 PROPVARIANT VT_LPWSTR.
   * The value borrows immutable memory from our own loaded image. */
  static const uint32_t iid[] = {0x886d8eeb, 0x44468cf2, 0xbacd028d, 0x99cfbd1d};
  static const uint32_t key[] = {0x9f4c2855, 0x4b399f79, 0xd4e1d0a8, 0xf3d5e12d, 5};
  struct { uint64_t type; const char16_t *text; uint64_t pad; } value = {31, id, 0};
  desktop_store **store = NULL;
  if (properties(q.hwnd, iid, &store) < 0 || !store) return;
  uint32_t owner = 0;
  if (q.owner(q.hwnd, &owner) && owner == pid && WaitForSingleObject(child, 0) == 258 &&
      (*store)->set(store, key, &value) >= 0) (*store)->commit(store);
  (*store)->release(store);
}

void qaplet_desktop_window(qaplet_runtime *r, const qaplet_process *token) {
  const char16_t *id = desktop_id();
  if (!id) return;
  int64_t child = 0;
  uint32_t pid = 0;
  pthread_mutex_lock(&r->mutex);
  process_slot *s = lookup_locked(r, token);
  if (s && s->node && s->pid && s->handle && !s->finished && !s->terminating &&
      r->snapshot.lifecycle == QAPLET_OPEN && qaplet_native_handles_room_locked(r, 1) &&
      DuplicateHandle(-1, s->handle, -1, &child, 0x100000 /* SYNCHRONIZE */, false, 0)) {
    ++r->native_handles;
    peak(r->native_handles, &r->native_handles_peak);
    pid = s->pid;
  }
  pthread_mutex_unlock(&r->mutex);
  if (!pid) return;
  desktop_apply(child, pid, id);
  pthread_mutex_lock(&r->mutex);
  closed_handle_locked(r, &child);
  pthread_mutex_unlock(&r->mutex);
}
