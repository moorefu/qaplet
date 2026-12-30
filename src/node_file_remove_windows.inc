/* SPDX-License-Identifier: MIT */
#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
#include "libc/nt/enum/fileinformationclass.h"
#include "libc/nt/errors.h"
#include "libc/nt/struct/filedirectoryinformation.h"

/* Win32 entries are opened relative to their actual parent handles with
 * FILE_OPEN_REPARSE_POINT. Directory replacements and junctions cannot cause
 * an enumerated child handle to traverse a reparse point. */
static int windows_remove_close(qaplet_runtime *runtime, int64_t handle, file_error_origin *origin) {
  int closed = CloseHandle(handle);
  uint32_t native = closed ? 0 : GetLastError();
  int error = closed ? 0 : windows_error(origin);
  temporary_file_close_complete(runtime, closed ? 0 : native ? native : kNtErrorInvalidHandle,
                                QAPLET_ERROR_DOMAIN_WIN32);
  return !closed && !error ? EIO : error;
}

static qaplet_code windows_remove_open(qaplet_runtime *runtime, remove_directory *parent, const char *text,
                                      struct NtUnicodeString *name, unsigned directory_hint,
                                      remove_directory **out, int *error, file_error_origin *origin) {
  enum { synchronous_nonalert = 0x20 };
  size_t prefix = parent ? parent->length + 1 : 0;
  size_t length = prefix + strlen(text);
  size_t depth = parent ? parent->depth + 1 : 1;
  if (length > runtime->node.limits.path_bytes || (directory_hint && depth > runtime->node_resource_limits.recursive_depth))
    return QAPLET_RESOURCE_LIMIT;
  size_t bytes = sizeof(remove_directory) + length + 1;
  void *memory;
  qaplet_code code = file_data_allocate(runtime, bytes, &memory);
  if (code) return code;
  remove_directory *frame = memory;
  *frame = (remove_directory){.parent = parent, .bytes = bytes, .length = length, .depth = depth,
    .basename = prefix, .windows_handle = -1};
  if (parent) {
    memcpy(frame->path, parent->path, prefix - 1);
    frame->path[prefix - 1] = '/';
  }
  memcpy(frame->path + prefix, text, length - prefix + 1);

  if (!temporary_file_reserve(runtime)) {
    file_data_free(runtime, frame, bytes);
    return QAPLET_RESOURCE_LIMIT;
  }
  uint32_t access = kNtDelete | kNtSynchronize | kNtFileReadAttributes;
  if (directory_hint) access |= kNtFileListDirectory;
  uint32_t share = kNtFileShareRead | kNtFileShareWrite | kNtFileShareDelete;
  if (parent) {
    struct NtObjectAttributes attributes = {.Length = sizeof(attributes),
      .RootDirectory = parent->windows_handle, .ObjectName = name};
    struct NtIoStatusBlock io;
    NtStatus native = NtOpenFile(&frame->windows_handle, access, &attributes, &io, share,
                                synchronous_nonalert | kNtFileFlagOpenReparsePoint);
    if (native) *error = windows_status_error(native, origin);
  } else {
    char16_t wide[PATH_MAX];
    if (__mkntpathat(AT_FDCWD, text, wide) < 0) *error = errno;
    else {
      frame->windows_handle = CreateFile(wide, access, share, NULL, kNtOpenExisting,
          kNtFileFlagBackupSemantics | kNtFileFlagOpenReparsePoint, 0);
      if (frame->windows_handle == -1) *error = windows_error(origin);
    }
  }
  int opened = !*error && frame->windows_handle != -1;
  temporary_file_open_complete(runtime, opened);
  if (!opened && !*error) *error = EIO;
  if (opened) {
    struct NtByHandleFileInformation status;
    if (GetFileInformationByHandle(frame->windows_handle, &status)) frame->windows_attributes = status.dwFileAttributes;
    else {
      *error = windows_error(origin);
      file_error_origin cleanup_origin;
      windows_remove_close(runtime, frame->windows_handle, &cleanup_origin);
    }
  }
  if (*error) file_data_free(runtime, frame, bytes); else *out = frame;
  return QAPLET_OK;
}

static int windows_remove_entry_name(const struct NtFileDirectoryInformation *entry, size_t capacity,
                                     char16_t *wide, size_t max_units, char *text, size_t max_bytes) {
  if (entry->FileNameLength > capacity || entry->FileNameLength % 2 || !entry->FileNameLength ||
      entry->FileNameLength / 2 >= max_units) return 0;
  size_t units = entry->FileNameLength / 2;
  for (size_t i = 0; i < units; ++i) {
    char16_t ch = entry->FileName[i];
    if (!ch || ch == '/' || ch == '\\') return 0;
    if (ch < 0xd800 || ch > 0xdfff) continue;
    if (ch > 0xdbff || i + 1 == units || entry->FileName[i + 1] < 0xdc00 || entry->FileName[i + 1] > 0xdfff)
      return 0;
    ++i;
  }
  memcpy(wide, entry->FileName, entry->FileNameLength);
  wide[units] = 0;
  tprecode16to8(text, max_bytes, wide);
  return 1;
}

static int windows_remove_mark(int64_t handle, file_error_origin *origin) {
  struct NtIoStatusBlock io;
  uint8_t remove = 1;
  NtStatus native = NtSetInformationFile(handle, &io, &remove, sizeof(remove), kNtFileDispositionInformation);
  return native ? windows_status_error(native, origin) : 0;
}

static void windows_remove_tree(qaplet_runtime *runtime, qaplet_work_context *work, const char *path,
                                file_remove_result *result) {
  remove_directory *current = NULL;
  uint64_t visited = 1;
  const char *syscall = "scandir";
  int error = 0;
  file_error_origin origin = FILE_ERROR_NATIVE;
  qaplet_code code = windows_remove_open(runtime, NULL, path, NULL, 1, &current, &error, &origin);
  union { uint64_t alignment; unsigned char bytes[sizeof(struct NtFileDirectoryInformation) + 512]; } buffer;
  struct NtFileDirectoryInformation *entry = (void *)buffer.bytes;
  char16_t wide[256];
  char text[768];
  int child_failure = 0;
  if (current && result->archive) {
    struct NtByHandleFileInformation st;
    if (!GetFileInformationByHandle(current->windows_handle, &st)) error = windows_error(&origin);
    else if ((st.dwFileAttributes & (kNtFileAttributeDirectory | kNtFileAttributeReparsePoint)) !=
                 kNtFileAttributeDirectory || st.dwVolumeSerialNumber != result->archive->device ||
             ((uint64_t)st.nFileIndexHigh << 32 | st.nFileIndexLow) != result->archive->inode)
      error = EIO;
  }
  while (current && !code && !error && remove_running(runtime, work, result)) {
    unsigned attributes = current->windows_attributes;
    int directory = !!(attributes & kNtFileAttributeDirectory);
    int read_children = directory && !(attributes & kNtFileAttributeReparsePoint);
    if (read_children && current->depth > runtime->node_resource_limits.recursive_depth) {
      code = QAPLET_RESOURCE_LIMIT;
      break;
    }
    if (read_children && (!result->archive || result->archive->items > 1)) {
      struct NtIoStatusBlock io;
      syscall = "scandir";
      NtStatus native = NtQueryDirectoryFile(current->windows_handle, NULL, NULL, NULL, &io,
          entry, sizeof(buffer.bytes), kNtFileDirectoryInformation, 1, NULL, 0);
      if (!native) {
        if (!windows_remove_entry_name(entry, sizeof(buffer.bytes) - offsetof(struct NtFileDirectoryInformation, FileName),
                                       wide, sizeof(wide) / sizeof(*wide), text, sizeof(text))) {
          code = QAPLET_INVALID_UTF8;
          break;
        }
        if (!strcmp(text, ".") || !strcmp(text, "..")) continue;
        if (visited >= (result->archive ? result->archive->items : runtime->node_resource_limits.recursive_items)) { code = QAPLET_RESOURCE_LIMIT; break; }
        ++visited;
        struct NtUnicodeString name = {.Length = entry->FileNameLength,
          .MaxLength = entry->FileNameLength + sizeof(char16_t), .Data = wide};
        remove_directory *descendant = NULL;
        unsigned child_directory = (entry->FileAttributes & kNtFileAttributeDirectory) &&
          !(entry->FileAttributes & kNtFileAttributeReparsePoint);
        code = windows_remove_open(runtime, current, text, &name, child_directory, &descendant, &error, &origin);
        if (error == ENOENT) error = 0;
        if (error) child_failure = 1;
        if (descendant) current = descendant;
        continue;
      }
      if (RtlNtStatusToDosError(native) != kNtErrorNoMoreFiles) {
        error = windows_status_error(native, &origin);
        break;
      }
    }
    if (!remove_running(runtime, work, result)) break;
    syscall = directory ? "rmdir" : "unlink";
    error = windows_remove_mark(current->windows_handle, &origin);
    if (error) break;
    error = windows_remove_close(runtime, current->windows_handle, &origin);
    current->windows_handle = -1;
    if (error) break;
    remove_directory *parent = current->parent;
    file_data_free(runtime, current, current->bytes);
    current = parent;
  }
  result->code = code;
  result->error = error;
  result->origin = origin;
  result->syscall = syscall;
  if (error && current) {
    result->failed_directory = current;
    if (child_failure) memcpy(result->failed_name, text, strlen(text) + 1);
  }
  while (current) {
    remove_directory *parent = current->parent;
    if (current->windows_handle != -1) {
      file_error_origin cleanup_origin;
      windows_remove_close(runtime, current->windows_handle, &cleanup_origin);
    }
    if (current != result->failed_directory) file_data_free(runtime, current, current->bytes);
    current = parent;
  }
}
#else
static void windows_remove_tree(qaplet_runtime *runtime, qaplet_work_context *work, const char *path,
                                file_remove_result *result) {
  (void)runtime; (void)work; (void)path;
  result->code = QAPLET_UNSUPPORTED;
}
#endif

static JSValue windows_remove_error(JSContext *context, const file_remove_result *result, const char *name) {
  qaplet_runtime *runtime = JS_GetContextOpaque(context);
  const remove_directory *directory = result->failed_directory;
  size_t name_length = name ? strlen(name) : 0;
  char *path = js_malloc(context, directory->length + name_length + 2);
  if (!path) return JS_EXCEPTION;
  memcpy(path, directory->path, directory->length);
  size_t length = directory->length;
  if (name) { path[length++] = '/'; memcpy(path + length, name, name_length); length += name_length; }
  path[length] = 0;
  JSValue display = qaplet_node_filename(runtime, path);
  js_free(context, path);
  if (JS_IsException(display)) return display;
  JSValue failure = os_error(context, result->error, result->syscall, display, result->origin);
  JS_FreeValue(context, display);
  return failure;
}
