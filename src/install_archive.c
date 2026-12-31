/* SPDX-License-Identifier: MIT */
#include "installer.h"
#include "node_files.h"
#include <stdbool.h>
#include "crypto_sha256.h"
#include <archive.h>
#include <archive_entry.h>
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>
#include "libc/dce.h"
#include "install_output.inc"
#include "install_memory.inc"

enum { BLOCK = 32768, MAX_NAME = 768, MAX_LINK_COMPONENTS = 32 };
enum { INPUT, DECODED, FILE_BYTES, ENTRIES, DEPTH, XZ_MEMORY, NODES, NUM_LIMITS };
static const char *const keys[NUM_LIMITS] = {
  "maxInputBytes", "maxDecodedBytes", "maxFileBytes", "maxEntries",
  "maxDepth", "maxXzMemoryBytes", "maxNodes"
};
static const size_t defaults[NUM_LIMITS] = {
  128u << 20, 256u << 20, 64u << 20, INSTALL_TREE_LIMIT, 32, 16u << 20, INSTALL_TREE_LIMIT
};
#ifdef QAPLET_LARGE_ARCHIVES
static const size_t ceiling[NUM_LIMITS] = {
  1u << 30, 3u << 30, 640u << 20, INSTALL_ARCHIVE_HARD_ENTRIES, 48, 32u << 20,
  INSTALL_ARCHIVE_HARD_ENTRIES
};
#else
#define ceiling defaults
#endif

JSValue install_archive_budget(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  if (argc != 1 || !JS_IsBool(argv[0])) return JS_ThrowTypeError(c,"Expected archive profile");
  const size_t *limits = JS_ToBool(c,argv[0]) ? ceiling : defaults;
  JSValue result = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(result)) return result;
  for (int i = 0; i < NODES; i++) {
    if (JS_DefinePropertyValueStr(c, result, keys[i], JS_NewUint32(c, limits[i]), JS_PROP_C_W_E) < 0) {
      JS_FreeValue(c, result);
      return JS_EXCEPTION;
    }
  }
  return result;
}

/* The root descriptor stays open while the JS policy checks the entire graph.
 * Charge deferred names and targets to the existing archive memory budget. */
typedef struct pending_link {
  struct pending_link *next;
  char *target;
  unsigned index;
  char path[];
} pending_link;

typedef struct {
  pending_link *links;
  size_t limits[NUM_LIMITS];
  JSValueConst source, signal;
  qaplet_runtime *runtime;
  qaplet_sha256 digest;
  install_decoder *decoder;
  int input, done, zip, target, sensitive;
  const char *code, *format;
  struct {
    const char *reason, *name, *measurement;
    uint64_t maximum, actual;
  } limit;
  unsigned index;
  char entry[MAX_NAME+1];
  size_t offset, length, read, expected, expanded, zero_tail;
  unsigned entries, zip_count;
  uint64_t total;
  unsigned char raw[BLOCK], data[BLOCK];
} reader;

static const char *reject(reader *s, const char *code, const char *message) {
  s->code = code;
  return message;
}

/* Preserve the first failure across parser shutdown. UINT64_MAX represents
 * missing data, never a valid measurement (sizes originate in signed off_t). */
static void exceeded(reader *s, const char *reason, const char *name,
                     uint64_t maximum, uint64_t actual, const char *measurement) {
  if (s->limit.reason) return;
  s->code = "ERR_ARCHIVE_LIMIT";
  s->limit.reason = reason;
  s->limit.name = name;
  s->limit.maximum = maximum;
  s->limit.actual = actual;
  s->limit.measurement = measurement;
}

static const char *descriptor_limit(reader *s) {
  exceeded(s, "DESCRIPTOR_LIMIT", NULL, UINT64_MAX, UINT64_MAX, NULL);
  return "Archive descriptor limit";
}

static void remember(reader *s, const char *path) {
  size_t n = path ? strnlen(path, MAX_NAME) : 0;
  if (n) memcpy(s->entry, path, n);
  s->entry[n] = 0;
}

static int error_field(JSContext *c, JSValueConst e, const char *key, const char *text) {
  JSValue value = text ? JS_NewString(c, text) : JS_NULL;
  if (JS_IsException(value)) return -1;
  return JS_DefinePropertyValueStr(c, e, key, value, JS_PROP_C_W_E);
}

/* Do not round a large declared size through a JS double. Decimal strings
 * keep error reports serializable even for values above MAX_SAFE_INTEGER. */
static int number_field(JSContext *c, JSValueConst e, const char *key, uint64_t n) {
  if (n == UINT64_MAX) return error_field(c, e, key, NULL);
  if (n > 9007199254740991ull) {
    char text[21];
    snprintf(text, sizeof text, "%llu", (unsigned long long)n);
    return error_field(c, e, key, text);
  }
  return JS_DefinePropertyValueStr(c, e, key, JS_NewInt64(c, n), JS_PROP_C_W_E);
}

static int limit_fields(JSContext *c, JSValueConst e, const reader *s) {
  if (!s || !s->limit.reason) return 0;
  return error_field(c, e, "reason", s->limit.reason) < 0 ||
         error_field(c, e, "limitName", s->limit.name) < 0 ||
         error_field(c, e, "measurement", s->limit.measurement) < 0 ||
         error_field(c, e, "format", s->format) < 0 ||
         number_field(c, e, "entryIndex", s->index ? s->index : UINT64_MAX) < 0 ||
         number_field(c, e, "limit", s->limit.maximum) < 0 ||
         number_field(c, e, "actual", s->limit.actual) < 0;
}

/* Preserve the offending name across parser cleanup. Never replace an
 * exception supplied by the JS policy or the application's callback. */
static void archive_error(JSContext *c, reader *s, const char *message) {
  JSValue e = JS_NewError(c);
  if (JS_IsException(e)) return;
  const char *code = s && s->code ? s->code : "ERR_ARCHIVE_FORMAT";
  if (error_field(c, e, "message", message) < 0 ||
      error_field(c, e, "code", code) < 0 ||
      error_field(c, e, "entry", s && *s->entry ? s->entry : NULL) < 0 ||
      limit_fields(c, e, s)) {
    JS_FreeValue(c, e);
    return;
  }
  JS_Throw(c, e);
}

/* No JS call may jump through a libarchive memory recovery frame. Neither
 * callback nor its return value survives this synchronous operation. */
static JSValue callback(reader *s, JSValueConst fn, int argc, JSValueConst *args) {
  int guarded = install_memory.guarded;
  install_memory.guarded = 0;
  JSValue result = JS_Call(s->runtime->context, fn, JS_UNDEFINED, argc, args);
  install_memory.guarded = guarded;
  return result;
}

static int interrupted(reader *s) {
  JSContext *c = s->runtime->context;
  if (qaplet_execution_check(s->runtime) || JS_HasException(c)) return 1;
  if (JS_IsNull(s->signal)) return 0;
  JSValue entry = *s->entry ? JS_NewString(c, s->entry) : JS_NULL;
  if (JS_IsException(entry)) return 1;
  JSValue result = callback(s, s->signal, 1, &entry);
  JS_FreeValue(c, entry);
  int failed = JS_IsException(result);
  JS_FreeValue(c, result);
  return failed;
}

static ssize_t read_at(reader *s, void *dest, size_t length, size_t pos) {
  if (length > BLOCK || pos > s->expected || length > s->expected - pos) return -1;
  if (s->input >= 0) return pread(s->input, dest, length, pos);
  JSContext *c = s->runtime->context;
  JSValue args[] = {JS_NewInt64(c, pos), JS_NewInt64(c, length)};
  JSValue buffer = callback(s, s->source, 2, args);
  if (JS_IsException(buffer)) return -1;
  size_t n;
  uint8_t *data = JS_GetArrayBuffer(c, &n, buffer);
  int ok = data && n == length;
  if (ok) memcpy(dest, data, n);
  JS_FreeValue(c, buffer);
  return ok ? (ssize_t)length : -1;
}

/* Hash the same bounded blocks consumed by the format parser. No reopen
 * between authentication and extraction. Never publish a partial tree. */
static int refill(reader *s) {
  if (s->length != s->offset) return 0;
  size_t length = s->expected - s->read;
  if (!length) {
    struct stat st;
    if (s->input >= 0 && (fstat(s->input, &st) || st.st_size != (off_t)s->expected)) return -1;
    return 0;
  }
  ssize_t n = read_at(s, s->raw, length < BLOCK ? length : BLOCK, s->read);
  if (n <= 0 || (size_t)n > length ||
      qaplet_sha256_update(&s->digest, s->raw, n)) return -1;
  s->read += n;
  s->length = n;
  s->offset = 0;
  return 0;
}

static la_ssize_t pump(struct archive *a, void *opaque, const void **span) {
  reader *s = opaque;
  for (;;) {
    if (interrupted(s) || refill(s)) return -1;
    size_t n = s->length - s->offset;
    if (s->done) return n ? -1 : 0;
    const unsigned char *out = s->raw + s->offset;
    size_t used = n;
    if (s->decoder) {
      install_codec_limit limit;
      if (install_decoder_step(s->decoder, out, n, !n, &used, &out, &n, &s->done, &limit)) {
        if (limit.kind == INSTALL_CODEC_ALLOCATION)
          exceeded(s, "ALLOCATION_FAILED", NULL, UINT64_MAX, UINT64_MAX, NULL);
        else if (limit.kind == INSTALL_CODEC_XZ)
          exceeded(s, "MAX_XZ_MEMORY", keys[XZ_MEMORY], s->limits[XZ_MEMORY],
                   limit.memory ? limit.memory : UINT64_MAX, "xzMemoryBytes");
        else if (limit.kind == INSTALL_CODEC_OUTPUT)
          /* The decoder probes exactly one extra byte at the boundary. */
          exceeded(s, "MAX_DECODED_BYTES", keys[DECODED], s->limits[DECODED],
                   s->limits[DECODED] + 1, "decodedBytes");
        else if (limit.kind == INSTALL_CODEC_INPUT)
          exceeded(s, "MAX_INPUT_BYTES", keys[INPUT], s->limits[INPUT], s->read, "inputBytes");
        return -1;
      }
    } else if (!n) s->done = 1;
    s->offset += used;
    if (!n) {
      if (!used && !s->done) return -1;
      continue;
    }
    if (!s->zip && n > s->limits[DECODED] - s->expanded) {
      exceeded(s, "MAX_DECODED_BYTES", keys[DECODED], s->limits[DECODED],
               s->expanded + n, "decodedBytes");
      return -1;
    }
    s->expanded += n;
    size_t i = n;
    while (i && !out[i-1]) --i;
    s->zero_tail = i ? n-i : s->zero_tail+n;
    *span = out;
    return n;
  }
}

static unsigned short u16(const unsigned char *p) {
  return p[0] | (unsigned)p[1] << 8;
}
static uint32_t u32(const unsigned char *p) {
  return u16(p) | (uint32_t)u16(p+2) << 16;
}

static int safe_component(const char *p, size_t n) {
  if (!n || n > 255 || p[n-1] == ' ' || p[n-1] == '.') return 0;
  size_t stem = 0;
  for (size_t i = 0; i < n; ++i) {
    if (p[i] < 32 || p[i] >= 127 || strchr("/\\:\"<>|?*", p[i])) return 0;
    if (stem == i && p[i] != '.') stem++;
  }
  while (stem && p[stem-1] == ' ') stem--;
  if (stem == 3 && (!strncasecmp(p,"con",3) || !strncasecmp(p,"nul",3) ||
                    !strncasecmp(p,"prn",3) || !strncasecmp(p,"aux",3))) return 0;
  if (stem == 4 && isdigit(p[3]) && (!strncasecmp(p,"com",3) || !strncasecmp(p,"lpt",3))) return 0;
  return 1;
}

static int safe_name(reader *s, const char *name, int relative) {
  const char *p = name;
  size_t limit = s->limits[DEPTH];
  if (relative && limit > MAX_LINK_COMPONENTS) limit = MAX_LINK_COMPONENTS;
  for (unsigned depth = 0; depth < limit; ++depth) {
    const char *end = strchr(p, '/');
    size_t n = end ? (size_t)(end-p) : strlen(p);
    int dot = relative && (n == 1 || (n == 2 && p[1] == '.')) && p[0] == '.';
    if (!dot && !safe_component(p, n)) return 0;
    if (!end) return 1;
    p = end+1;
  }
  size_t actual = limit + 1;
  for (; *p; ++p) if (*p == '/') ++actual;
  if (relative && limit == MAX_LINK_COMPONENTS)
    exceeded(s, "MAX_SYMLINK_COMPONENTS", "maxSymlinkComponents", limit, actual, "symlinkComponents");
  else
    exceeded(s, "MAX_DEPTH", keys[DEPTH], limit, actual, relative ? "symlinkComponents" : "depth");
  return 0;
}

/* The STORE container may use ZIP64. The archive inside it remains
 * ZIP32 only, including local headers forced to ZIP64 for small files. */
static int zip_extra(reader *s, size_t pos, size_t remaining) {
  unsigned char header[4];
  while (remaining) {
    if (remaining < sizeof header || interrupted(s) ||
        read_at(s, header, sizeof header, pos) != sizeof header ||
        u16(header) == 1) return -1;
    size_t field = sizeof header + u16(header + 2);
    if (field > remaining) return -1;
    remaining -= field;
    pos += field;
  }
  return 0;
}

/* ZIP streaming cannot infer UNIX symlinks from local headers. Restrict
 * the profile to single-disk STORE/Deflate without descriptors or ZIP64.
 * Bind central names and sizes to the physical sequence of local records. */
static int zip_directory(reader *s) {
  unsigned char end[22], central[46], local[30];
  if (s->expected < sizeof end ||
      read_at(s,end,sizeof end,s->expected-sizeof end) != sizeof end ||
      u32(end) != 0x06054b50 || u32(end+4) || u16(end+8) != u16(end+10) || u16(end+20))
    return -1;
  s->zip_count = u16(end+10);
  uint64_t cursor = u32(end+16), limit = s->expected-sizeof end, pos = 0;
  /* Check the instance record ceiling here. A narrower node quota
   * is evaluated in entry order by the path visitor before creation. */
  if (s->zip_count > s->limits[ENTRIES]) {
    exceeded(s, "MAX_ENTRIES", keys[ENTRIES], s->limits[ENTRIES], s->zip_count, "entries");
    return -1;
  }
  if (cursor+u32(end+12) != limit) return -1;
  for (unsigned i=0; i<s->zip_count; ++i) {
    if (interrupted(s) || cursor+sizeof central > limit ||
        read_at(s,central,sizeof central,cursor) != sizeof central ||
        u32(central) != 0x02014b50 || u32(central+42) != pos || u16(central+34) ||
        (u16(central+8) & ~0x806) || (u16(central+10) && u16(central+10)!=8) ||
        pos+sizeof local > limit ||
        read_at(s,local,sizeof local,pos) != sizeof local ||
        u32(local) != 0x04034b50 || memcmp(central+8,local+6,20)) return -1;
    unsigned mode = u16(central+40) & 0170000;
    if (mode && mode != 0100000 && mode != 0040000) return -1;
    unsigned n = u16(central+28);
    char first[MAX_NAME+1], second[MAX_NAME+1];
    s->index = i + 1;
    if (n > MAX_NAME) {
      if (read_at(s, first, MAX_NAME, cursor+46) == MAX_NAME) remember(s, first);
      exceeded(s, "MAX_PATH_BYTES", "maxPathBytes", MAX_NAME, n, "pathBytes");
      return -1;
    }
    if (!n || n != u16(local+26) ||
        read_at(s,first,n,cursor+46) != n || read_at(s,second,n,pos+30) != n ||
        memcmp(first,second,n) || memchr(first,0,n) ||
        zip_extra(s, cursor + 46 + n, u16(central+30)) ||
        zip_extra(s, pos + 30 + n, u16(local+28))) return -1;
    first[n - (first[n-1]=='/')] = 0;
    if (!safe_name(s, first, 0) || u32(central+24) > s->limits[FILE_BYTES]) {
      remember(s, first);
      if (u32(central+24) > s->limits[FILE_BYTES])
        exceeded(s, "MAX_FILE_BYTES", keys[FILE_BYTES], s->limits[FILE_BYTES],
                 u32(central+24), "declaredBytes");
      else if (!s->code) s->code = "ERR_ARCHIVE_PATH";
      return -1;
    }
    s->index = 0;
    pos += 30 + n + u16(local+28) + (uint64_t)u32(local+18);
    cursor += 46 + n + u16(central+30) + u16(central+32);
  }
  return cursor == limit && pos == u32(end+16) ? 0 : -1;
}

static const char *finish_digest(reader *s, char hash[65]) {
  unsigned char bytes[32];
  if (qaplet_sha256_finish(&s->digest,bytes)) return "Digest failed";
  const char *alphabet="0123456789abcdef";
  for (int i=0;i<32;i++) {
    hash[i*2]=alphabet[bytes[i]>>4];
    hash[i*2+1]=alphabet[bytes[i]&15];
  }
  hash[64]=0;
  return NULL;
}

/* Check the pinned input on the same descriptor before invoking a decoder or
 * application callback. Keep hashing the consumed stream to detect changes. */
static int check_input(reader *s, const char *expected) {
  char actual[65];
  if (qaplet_sha256_init(&s->digest)) return -1;
  for (size_t pos=0; pos<s->expected;) {
    if (interrupted(s)) return -1;
    size_t n = s->expected - pos;
    ssize_t got = read_at(s,s->raw,n < BLOCK ? n : BLOCK,pos);
    if (got <= 0 || qaplet_sha256_update(&s->digest,s->raw,got)) return -1;
    pos += got;
  }
  if (finish_digest(s,actual)) return -1;
  return strcmp(actual,expected) ? -2 : 0;
}

static const char *input_error(void) {
  if (errno == EACCES || errno == EPERM) return "Archive input permission denied";
  if (errno == ENOENT) return "Archive input not found";
  return "Archive input I/O failed";
}

static const char *prepare(reader *s, struct archive *a, const char *input, const char *expected) {
  if (input) {
    struct stat st;
    if (lstat(input,&st)) return input_error();
    if (!S_ISREG(st.st_mode)) return "Unsupported archive input type";
    if (!temporary_file_reserve(s->runtime)) return descriptor_limit(s);
    s->input = open(input, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    const char *failure = s->input < 0 ? input_error() : NULL;
    temporary_file_open_complete(s->runtime, s->input != -1);
    if (failure) return failure;
    if (fstat(s->input,&st)) return input_error();
    if (!S_ISREG(st.st_mode)) return "Unsupported archive input type";
    if (st.st_size < 0) return "Invalid archive size";
    s->expected = st.st_size;
  }
  if (s->expected > s->limits[INPUT]) {
    exceeded(s, "MAX_INPUT_BYTES", keys[INPUT], s->limits[INPUT], s->expected, "inputBytes");
    return "Archive input size limit";
  }
  if (s->expected < 6) return "Truncated archive";
  if (expected) {
    int status = check_input(s,expected);
    if (status) return status == -2 ? reject(s, "ERR_ARCHIVE_DIGEST", "Archive SHA-256 mismatch") : "Archive digest read interrupted or failed";
  }
  if (qaplet_sha256_init(&s->digest) || refill(s) || s->length < 6) return "Archive header read failed";
  s->zip = !memcmp(s->raw, "PK\003\004", 4);
  if (s->zip) {
    s->format = "zip";
    if (zip_directory(s) || archive_read_support_format_zip_streamable(a) != ARCHIVE_OK) return "Invalid or unsupported ZIP directory";
  } else {
    int xz = !memcmp(s->raw,"\3757zXZ\0",6);
    int gzip = !memcmp(s->raw,"\037\213",2);
    s->format = xz ? "tar.xz" : gzip ? "tar.gz" : "tar";
    if (xz || gzip) {
      install_codec_limit limit;
      s->decoder = install_decoder_open(s->runtime, xz, s->limits[DECODED],
                                       s->limits[INPUT], s->limits[XZ_MEMORY], &limit);
      if (!s->decoder) {
        if (limit.kind == INSTALL_CODEC_ALLOCATION)
          exceeded(s, "ALLOCATION_FAILED", NULL, UINT64_MAX, UINT64_MAX, NULL);
        return "Archive decoder initialization failed";
      }
    }
    if (archive_read_support_format_tar(a) != ARCHIVE_OK) return "Archive TAR reader unavailable";
  }
  return archive_read_open(a, s, NULL, pump, NULL) == ARCHIVE_OK ? NULL : "Invalid or unsupported archive header";
}

static int announce(JSContext *c, JSValueConst visit, const char *name,
                    const char *kind, uint64_t size, const char *target, unsigned mode, int sensitive, const char *format) {
  JSValue args[] = { JS_NewString(c,name), JS_NewString(c,kind), JS_NewInt64(c,size),
                     target ? JS_NewString(c,target) : JS_NULL, JS_NewUint32(c,mode),
                     JS_NewBool(c,sensitive), format ? JS_NewString(c,format) : JS_UNDEFINED };
  int failed = 0;
  for (int i=0; i<7; i++) failed |= JS_IsException(args[i]);
  if (!failed) {
    JSValue result = JS_Call(c,visit,JS_UNDEFINED,7,args);
    failed = JS_IsException(result);
    JS_FreeValue(c,result);
  }
  for (int i=0; i<7; i++) JS_FreeValue(c,args[i]);
  return failed;
}

static const char *walk(reader *s, struct archive *a, output_handle root, int links,
                        JSValueConst visit, JSValueConst validate, const char *expected, char hash[65]) {
  struct archive_entry *entry;
  int status;
  unsigned remaining = s->limits[NODES];
  while ((status = archive_read_next_header(a, &entry)) == ARCHIVE_OK) {
    const char *path = archive_entry_pathname(entry);
    remember(s, path);
    size_t n = path ? strnlen(path,MAX_NAME+1) : 0;
    int kind = archive_entry_filetype(entry);
    int dir = kind == AE_IFDIR;
    const char *link = archive_entry_symlink(entry);
    int64_t size = archive_entry_size(entry);
    s->index = ++s->entries;
    if (s->entries > s->limits[ENTRIES])
      exceeded(s, "MAX_ENTRIES", keys[ENTRIES], s->limits[ENTRIES], s->entries, "entries");
    else if (n > MAX_NAME)
      exceeded(s, "MAX_PATH_BYTES", "maxPathBytes", MAX_NAME, strlen(path), "pathBytes");
    else if (size > (int64_t)s->limits[FILE_BYTES])
      exceeded(s, "MAX_FILE_BYTES", keys[FILE_BYTES], s->limits[FILE_BYTES], size, "declaredBytes");
    else if (size >= 0 && (uint64_t)size > s->limits[DECODED] - s->total)
      exceeded(s, "MAX_DECODED_BYTES", keys[DECODED], s->limits[DECODED],
               s->total + (uint64_t)size, "declaredTotal");
    if (s->limit.reason) return "Archive entry limit exceeded";
    if (!n || archive_entry_hardlink(entry) || archive_entry_is_encrypted(entry) ||
        archive_entry_sparse_count(entry) || (kind != AE_IFREG && !dir && kind != AE_IFLNK) ||
        (kind == AE_IFLNK) != !!link || size < 0 || ((link || dir) && size))
      return reject(s, "ERR_ARCHIVE_ENTRY", "Unsupported archive entry");
    if (link && (!links || (s->target && !IsLinux()) || (root != -1 && IsWindows())))
      return reject(s, "ERR_ARCHIVE_LINK_POLICY", "Archive links disabled for this destination");
    if (link && !s->target && !safe_component(link, strlen(link)))
      return reject(s, "ERR_ARCHIVE_LINK_POLICY", "Portable links require a single safe component");
    if (link && s->target && (strnlen(link, MAX_NAME+1) > MAX_NAME || !safe_name(s, link, 1)))
      return reject(s, s->code ? s->code : "ERR_ARCHIVE_LINK_TARGET", "Unsafe relative archive link");
    char name[MAX_NAME+1];
    if (dir && path[n-1]=='/') n--;
    memcpy(name,path,n);
    name[n]=0;
    if (!safe_name(s, name, 0)) return reject(s, s->code ? s->code : "ERR_ARCHIVE_PATH", "Unsafe archive path");
    unsigned mode = archive_entry_perm(entry) & 0777;
    if (announce(s->runtime->context,visit,name,dir ? "dir" : link ? "symlink" : "file",
                 size,link,mode,s->sensitive,s->entries == 1 ? s->format : NULL)) return "Entry callback failed";
    output_handle file = -1;
    if (root != -1 && link) {
      size_t len = strlen(link) + 1;
      pending_link *p = qaplet_archive_malloc(sizeof(*p) + n + 1 + len);
      if (!p) {
        exceeded(s, "ALLOCATION_FAILED", NULL, UINT64_MAX, UINT64_MAX, NULL);
        return "Archive link memory limit";
      }
      memcpy(p->path, name, n+1);
      p->target = memcpy(p->path+n+1, link, len);
      p->index = s->index;
      p->next = s->links;
      s->links = p;
    } else if (root != -1) {
      int result = materialize(s->runtime,root,name,dir,mode & 0111,NULL,&file,&remaining);
      if (result == OUTPUT_DESCRIPTOR_LIMIT) return descriptor_limit(s);
      if (result) return reject(s, "ERR_ARCHIVE_OUTPUT", "Cannot create archive entry");
    }
    int64_t actual=0;
    const char *error=NULL;
    for (;;) {
      if (interrupted(s)) { error="Archive interrupted"; break; }
      la_ssize_t count = archive_read_data(a,s->data,BLOCK);
      if (count < 0 || count > size-actual) { error="Invalid archive data"; break; }
      if (!count) break;
      actual += count;
      if (file != -1 && write_output(file,s->data,count)) { error="Archive write failed"; break; }
    }
    if (file != -1 && close_output(s->runtime, file)) return "Archive file close failed";
    if (error) return error;
    if (actual != size) return "Incomplete archive entry";
    s->total += actual;
    s->index = 0;
    s->entry[0] = 0;
  }
  if (status != ARCHIVE_EOF || !s->entries || (s->zip && s->entries != s->zip_count))
    return "Invalid archive directory";
  /* The TAR end marker can precede the codec footer. Consume and verify both. */
  const void *rest;
  while ((status=pump(a,s,&rest)) > 0) {}
  if (status || s->read != s->expected || (!s->zip && (s->expanded % 512 || s->zero_tail < 1024)))
    return "Incomplete archive or codec trailer";
  if (!s->zip) {
    /* libarchive records the logical header position before reading EOF.
     * The pump counts all decoded bytes including any read-ahead. */
    int64_t end = archive_read_header_position(a);
    if (end < 0 || end % 512 || (uint64_t)end > s->expanded-1024 ||
        s->zero_tail < s->expanded-(size_t)end) return "Invalid TAR padding";
  }
  const char *error = finish_digest(s,hash);
  if (error) return error;
  if (expected && strcmp(expected,hash)) return reject(s, "ERR_ARCHIVE_DIGEST", "Archive SHA-256 mismatch");
  JSContext *c = s->runtime->context;
  JSValue result = JS_Call(c,validate,JS_UNDEFINED,0,NULL);
  if (JS_IsException(result)) return "Archive link validation failed";
  JS_FreeValue(c,result);
  for (pending_link *p=s->links; p; p=p->next) {
    output_handle file = -1;
    remember(s, p->path);
    s->index = p->index;
    if (interrupted(s)) return "Archive interrupted";
    int status = materialize(s->runtime,root,p->path,0,0,p->target,&file,&remaining);
    if (status == OUTPUT_DESCRIPTOR_LIMIT) return descriptor_limit(s);
    if (status) return reject(s, "ERR_ARCHIVE_OUTPUT", "Cannot create archive link");
    s->entry[0] = 0;
    s->index = 0;
  }
  return NULL;
}

/* Only the Linux writer supports the extended policy. Probe two exclusive
 * creations on the very directory handle used for output. EEXIST keeps
 * folding enabled. Other failures cannot establish a usable destination. */
static int probe_case(qaplet_runtime *r, output_handle root) {
  const char *names[] = {".qaplet-case", ".QAPLET-case"};
  struct stat st[2];
  int created = 0, result = -1;
  for (int i = 0; i < 2; i++) {
    if (!temporary_file_reserve(r)) {
      result = OUTPUT_DESCRIPTOR_LIMIT;
      break;
    }
    int fd = openat(root, names[i], O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW | O_CLOEXEC, 0600);
    int error = errno;
    temporary_file_open_complete(r, fd != -1);
    if (fd == -1) {
      if (i && error == EEXIST) result = 0;
      break;
    }
    ++created;
    int failed = fstat(fd, &st[i]);
    if (close_output(r, fd) || failed) break;
    if (i && st[0].st_dev == st[1].st_dev && st[0].st_ino != st[1].st_ino) result = 1;
  }
  while (created) if (unlinkat(root, names[--created], 0)) result = -1;
  return result;
}

/* The synchronous reader and writer have no persistent native handles.
 * Charge input, root, parent and child separately as they become live. */
JSValue install_archive_walk(JSContext *c, JSValueConst self, int argc, JSValueConst *argv) {
  qaplet_runtime *r = JS_GetContextOpaque(c);
  if (argc != 11 || (!JS_IsString(argv[0]) && !JS_IsFunction(c, argv[0])) || (!JS_IsNull(argv[1]) && !JS_IsFunction(c,argv[1])) ||
      !JS_IsBool(argv[2]) || !JS_IsFunction(c,argv[3]) ||
      (!JS_IsUndefined(argv[4]) && !JS_IsString(argv[4])) || !JS_IsFunction(c,argv[5]) ||
      !JS_IsBool(argv[6]) || !JS_IsBool(argv[7]) || !JS_IsNumber(argv[8]) ||
      !JS_IsObject(argv[9]) || (!JS_IsNull(argv[10]) && !JS_IsFunction(c,argv[10])))
    return JS_ThrowTypeError(c,"Invalid archive request");
  int target = JS_ToBool(c, argv[6]), inspect = JS_ToBool(c, argv[7]);
  int destination = !JS_IsNull(argv[1]);
  if (destination != (!inspect || target) || (destination && !JS_IsString(argv[4])))
    return JS_ThrowTypeError(c,"Invalid archive destination or digest");
  int managed = !JS_IsString(argv[0]);
  uint64_t size;
  if ((managed && !JS_IsString(argv[4])) || JS_ToIndex(c, &size, argv[8]))
    return JS_ThrowTypeError(c, "Invalid resource archive");
  size_t limits[NUM_LIMITS];
  for (int i = 0; i < NUM_LIMITS; ++i) {
    JSValue value = JS_GetPropertyStr(c, argv[9], keys[i]);
    if (JS_IsException(value)) return JS_EXCEPTION;
    uint64_t n;
    int ok = JS_IsNumber(value) && !JS_ToIndex(c, &n, value) && n <= ceiling[i];
    JS_FreeValue(c, value);
    if (!ok) return JS_ThrowTypeError(c, "Invalid archive budget");
    limits[i] = n;
  }
  char *input = managed ? NULL : install_local_path(c,argv[0],0,0);
  if (!managed && !input) return JS_EXCEPTION;
  char *dest = NULL;
  int room = !r->archive_busy && install_memory_enter(r) == 0;
  if (room) r->archive_busy = 1;
  JSValue result=JS_EXCEPTION;
  if (!room) JS_ThrowInternalError(c,"Archive reader busy");
  else {
    char hash[65];
    output_handle root=-1;
    reader *s = js_mallocz(c,sizeof(*s));
    struct archive *a = archive_read_new();
    const char *error = "Cannot open archive";
    if (s) {
      s->runtime=r;
      s->source=argv[0];
      s->signal=argv[10];
      s->expected=size;
      memcpy(s->limits, limits, sizeof limits);
      s->target=target;
      s->input=-1;
      int pinned = !JS_IsUndefined(argv[4]);
      const char *expected = pinned ? JS_ToCString(c,argv[4]) : NULL;
      if (a && (!pinned || expected)) error = prepare(s,a,input,expected);
      if (!error && destination && IsWindows()) {
        /* Canonicalization needs a temporary handle before the staging
         * directory can be claimed. Reject known exhaustion before mkdir. */
        if (!temporary_file_reserve(r)) error = descriptor_limit(s);
        else temporary_file_open_complete(r, 0);
      }
      if (!error && destination) {
        JSValue windows = JS_NewBool(c, IsWindows());
        JSValue directory = JS_Call(c, argv[1], JS_UNDEFINED, 1, &windows);
        if (!JS_IsException(directory)) dest = install_local_path(c, directory, 0, 0);
        JS_FreeValue(c, directory);
        if (!dest) error = "Cannot prepare extraction directory";
        else if (!temporary_file_reserve(r)) error = descriptor_limit(s);
        else if ((root = opened(r,open_root(dest),1)) == -1)
          error = reject(s, "ERR_ARCHIVE_OUTPUT", "Cannot open extraction directory");
      }
      if (!error && target && IsLinux()) {
        s->sensitive = probe_case(r, root);
        if (s->sensitive == OUTPUT_DESCRIPTOR_LIMIT) error = descriptor_limit(s);
        else if (s->sensitive < 0)
          error = reject(s, "ERR_ARCHIVE_PROBE", "Cannot probe destination case sensitivity");
      }
      if (!error) error = walk(s,a,inspect ? -1 : root,JS_ToBool(c,argv[2]),argv[3],argv[5],expected,hash);
      if (expected) JS_FreeCString(c,expected);
      while (s->links) {
        pending_link *next = s->links->next;
        qaplet_archive_free(s->links);
        s->links = next;
      }
    }
    if (a && archive_read_free(a) != ARCHIVE_OK) error="Archive close failed";
    if (install_memory_leave() && s && !s->limit.reason) {
      exceeded(s, "ALLOCATION_FAILED", NULL, UINT64_MAX, UINT64_MAX, NULL);
      error = "Archive memory limit or allocation failure";
    }
    if (root!=-1 && close_output(r, root)) error="Directory close failed";
    if (s) {
      if (s->input!=-1) {
        int err = close(s->input) ? (errno ? errno : EIO) : 0;
        temporary_file_close_complete(r, err, QAPLET_ERROR_DOMAIN_ERRNO);
        if (err) error="Input close failed";
      }
      if (s->decoder) install_decoder_close(s->decoder);
      qaplet_sha256_clear(&s->digest);
    }
    r->archive_busy=0;
    if (!error) result=JS_NewString(c,hash);
    else if (!JS_HasException(c)) archive_error(c,s,error);
    js_free(c,s);
  }
  js_free(c,input);
  if (dest) js_free(c,dest);
  return result;
}
