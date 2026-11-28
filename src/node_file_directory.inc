/* SPDX-License-Identifier: MIT */
typedef struct directory_entry {
  struct directory_entry *next;
  uint32_t mode, length;
  char name[];
} directory_entry;

static qaplet_code file_data_allocate(qaplet_runtime *runtime, size_t bytes, void **out) {
  pthread_mutex_lock(&runtime->mutex);
  qaplet_code code = bytes <= runtime->snapshot.limits.native_storage_bytes - runtime->snapshot.native_current_bytes
    ? qaplet_operation_data_reserve_locked(runtime, bytes) : QAPLET_RESOURCE_LIMIT;
  *out = code ? NULL : qaplet_native_alloc_locked(runtime, bytes);
  if (!code && !*out) {
    qaplet_operation_data_retire_locked(runtime, bytes);
    code = QAPLET_MEMORY_LIMIT;
  }
  pthread_mutex_unlock(&runtime->mutex);
  return code;
}

static void file_data_free(qaplet_runtime *runtime, void *data, size_t bytes) {
  if (!data) return;
  qaplet_native_free(runtime, data, bytes);
  pthread_mutex_lock(&runtime->mutex);
  qaplet_operation_data_retire_locked(runtime, bytes);
  pthread_mutex_unlock(&runtime->mutex);
}

static int temporary_file_reserve(qaplet_runtime *runtime) {
  pthread_mutex_lock(&runtime->mutex);
  int room = runtime->node_files_current < runtime->node_resource_limits.file_descriptors &&
             qaplet_native_handles_room_locked(runtime, 1);
  if (room) {
    ++runtime->native_reserved_handles;
    ++runtime->node_files_current;
  }
  pthread_mutex_unlock(&runtime->mutex);
  return room;
}

static void temporary_file_open_complete(qaplet_runtime *runtime, int opened) {
  pthread_mutex_lock(&runtime->mutex);
  --runtime->native_reserved_handles;
  if (opened) {
    ++runtime->native_handles;
    if (runtime->native_handles > runtime->native_handles_peak) runtime->native_handles_peak = runtime->native_handles;
    if (runtime->node_files_current > runtime->node_files_peak) runtime->node_files_peak = runtime->node_files_current;
  } else --runtime->node_files_current;
  pthread_mutex_unlock(&runtime->mutex);
}

static void temporary_file_close_complete(qaplet_runtime *runtime, int error, uint32_t domain) {
  pthread_mutex_lock(&runtime->mutex);
  --runtime->native_handles;
  if (error) {
    ++runtime->native_uncertain_handles;
    if (!runtime->cleanup_reason) {
      runtime->cleanup_reason = QAPLET_IO_ERROR;
      runtime->cleanup_error = error;
      runtime->process_cleanup_error_domain = domain;
    }
  } else --runtime->node_files_current;
  pthread_mutex_unlock(&runtime->mutex);
}

static qaplet_code directory_open(qaplet_runtime *runtime, const char *path, DIR **out, int *error, int *origin) {
  if (!temporary_file_reserve(runtime)) return QAPLET_RESOURCE_LIMIT;
  *out = opendir(path);
  if (!*out) {
    *error = errno;
    *origin = windows_error_source(*error, FILE_ERROR_NATIVE);
  }
  temporary_file_open_complete(runtime, *out != NULL);
  return QAPLET_OK;
}

static int directory_close(qaplet_runtime *runtime, DIR *directory, int *origin) {
  int error = closedir(directory) ? (errno ? errno : EIO) : 0;
  if (error) *origin = windows_error_source(error, FILE_ERROR_NATIVE);
  temporary_file_close_complete(runtime, error, QAPLET_ERROR_DOMAIN_ERRNO);
  return error;
}

static uint32_t directory_mode(unsigned type) {
  switch (type) {
    case DT_REG: return S_IFREG;
    case DT_DIR: return S_IFDIR;
    case DT_BLK: return S_IFBLK;
    case DT_CHR: return S_IFCHR;
    case DT_LNK: return S_IFLNK;
    case DT_FIFO: return S_IFIFO;
    case DT_SOCK: return S_IFSOCK;
    default: return 0;
  }
}

static int compare_directory_entries(const void *first, const void *second) {
  const directory_entry *const *left = first;
  const directory_entry *const *right = second;
  return strcmp((*left)->name, (*right)->name);
}

static JSValue directory_fields(JSContext *context, const directory_entry *entry) {
  JSValue value = JS_NewArray(context);
  if (JS_IsException(value)) return value;
  if (JS_DefinePropertyValueUint32(context, value, 0,
      JS_NewArrayBufferCopy(context, (const uint8_t *)entry->name, entry->length), JS_PROP_C_W_E) < 0 ||
      JS_DefinePropertyValueUint32(context, value, 1, JS_NewUint32(context, entry->mode), JS_PROP_C_W_E) < 0) {
    JS_FreeValue(context, value);
    return JS_EXCEPTION;
  }
  return value;
}

typedef struct {
  directory_entry *entries, **index;
  size_t items;
  qaplet_code code;
  int error, origin;
  const char *syscall;
} directory_listing;

static void read_directory(qaplet_runtime *runtime, qaplet_work_context *work, const char *path,
                           int with_types, directory_listing *listing) {
  DIR *directory = NULL;
  int error = 0, origin = FILE_ERROR_NATIVE;
  const char *syscall = "scandir";
  qaplet_code code = directory_open(runtime, path, &directory, &error, &origin);
  directory_entry *entries = NULL;
  size_t items = 0, name_bytes = 0;
  while (directory && !code && !error && file_work_running(runtime, work)) {
    errno = 0;
    struct dirent *raw = readdir(directory);
    if (!raw) {
      error = errno;
      if (error) origin = windows_error_source(error, FILE_ERROR_NATIVE);
      break;
    }
    if (!strcmp(raw->d_name, ".") || !strcmp(raw->d_name, "..")) continue;
    size_t length = strlen(raw->d_name);
    if (items >= runtime->node_resource_limits.directory_items ||
        length > runtime->node_resource_limits.directory_name_bytes - name_bytes) {
      code = QAPLET_RESOURCE_LIMIT;
      break;
    }
    uint32_t mode = directory_mode(raw->d_type);
    if (with_types && !mode) {
      struct stat status;
      if (fstatat(dirfd(directory), raw->d_name, &status, AT_SYMLINK_NOFOLLOW)) {
        error = errno;
        origin = windows_error_source(error, FILE_ERROR_NATIVE);
        syscall = "lstat";
        break;
      }
      mode = status.st_mode;
    }
    void *memory;
    code = file_data_allocate(runtime, sizeof(directory_entry) + length + 1, &memory);
    if (code) break;
    directory_entry *entry = memory;
    *entry = (directory_entry){ .next = entries, .mode = mode, .length = length };
    memcpy(entry->name, raw->d_name, length + 1);
    entries = entry;
    ++items;
    name_bytes += length;
  }
  if (directory) {
    int close_origin;
    int close_error = directory_close(runtime, directory, &close_origin);
    if (!code && !error && close_error) {
      error = close_error;
      origin = close_origin;
    }
  }

  size_t index_bytes = items * sizeof(directory_entry *);
  void *memory = NULL;
  if (!code && !error && file_work_running(runtime, work) && items) {
    code = file_data_allocate(runtime, index_bytes, &memory);
  }
  if (memory) {
    directory_entry **index = memory;
    size_t i = 0;
    for (directory_entry *entry = entries; entry; entry = entry->next) index[i++] = entry;
    if (items > 1) qsort(index, items, sizeof(*index), compare_directory_entries);
  }
  *listing = (directory_listing){.entries = entries, .index = memory, .items = items, .code = code,
    .error = error, .origin = origin, .syscall = syscall};
}

static void release_directory_listing(qaplet_runtime *runtime, directory_listing listing) {
  file_data_free(runtime, listing.index, listing.items * sizeof(directory_entry *));
  directory_entry *entries = listing.entries;
  while (entries) {
    directory_entry *next = entries->next;
    file_data_free(runtime, entries, sizeof(*entries) + entries->length + 1);
    entries = next;
  }
}

static JSValue directory_listing_value(JSContext *context, const directory_listing *listing, JSValueConst display) {
  if (listing->code) return listing->code == QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(context) : JS_ThrowOutOfMemory(context);
  if (listing->error) return os_error(context, listing->error, listing->syscall, display, listing->origin);
  if (listing->items && !listing->index) return JS_ThrowInternalError(context, "Directory work was cancelled");
  JSValue result = JS_NewArray(context);
  for (size_t i = 0; !JS_IsException(result) && i < listing->items; ++i) {
    JSValue fields = directory_fields(context, listing->index[i]);
    if (JS_IsException(fields) || JS_DefinePropertyValueUint32(context, result, i, fields, JS_PROP_C_W_E) < 0) {
      JS_FreeValue(context, result);
      return JS_EXCEPTION;
    }
  }
  return result;
}

static JSValue file_readdir(JSContext *context, qaplet_runtime *runtime, JSValueConst physical,
                            JSValueConst display, int with_types) {
  if (!active(runtime)) return JS_EXCEPTION;
  file_paths paths;
  if (copy_file_paths(context, runtime, physical, JS_UNDEFINED, &paths)) return JS_EXCEPTION;
  directory_listing listing = {0};
  if (active(runtime)) read_directory(runtime, NULL, paths.path, with_types, &listing);
  JSValue result = active(runtime) ? directory_listing_value(context, &listing, display) : JS_EXCEPTION;
  release_directory_listing(runtime, listing);
  release_file_paths(runtime, paths);
  return result;
}
