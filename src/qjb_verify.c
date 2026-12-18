/* SPDX-License-Identifier: MIT */
#include "qjb_verify.h"
#include <stdio.h>
#include <string.h>
#include "crypto_sha256.h"

enum { APP = 0, BUILD = 1, RESOURCES = 2, BLOCK = QJB_FRAGMENT };

const char qjb_build_info[] =
    "{\"compiler\":null,\"nodeOracle\":null,\"schema\":\"qaplet.build-info.v1\","
    "\"timestamp\":\"1980-01-01T00:00:00Z\",\"tool\":\"qjb.py\"}\n";

static const char app_prefix[] =
    "{\"assets\":{\"root\":\"app/assets\"},\"engine\":\"quickjs\",\"entry\":\"";

/* The index excludes quotes, backslashes and non-printable bytes. Neither
 * the exact entry nor any resource path needs JSON escaping in this subset. */
int qjb_format_manifest(char *canonical, size_t capacity, const char *name, const char *kind) {
  return snprintf(canonical, capacity,
                   "%s%s\",\"integrity\":{\"digestAlgorithm\":\"sha256\",\"manifestVersion\":1},"
                   "\"moduleType\":\"%s\",\"name\":\"app\",\"nodeCompatibility\":\"node24-subset\","
                   "\"requirements\":{\"capabilities\":[],\"platforms\":[]},"
                   "\"schema\":\"qaplet.app.v1\",\"version\":\"0.0.0\"}\n",
                   app_prefix, name, kind);
}

static int matches_app(const unsigned char *data, size_t size, const char *name, const char *kind) {
  char canonical[QJB_MAX_PATH + 384];
  int n = qjb_format_manifest(canonical, sizeof(canonical), name, kind);
  return n >= 0 && (size_t)n < sizeof(canonical) && (size_t)n == size &&
         !memcmp(data, canonical, size);
}

enum { ALLOW_MODULE = 1, ALLOW_COMMONJS = 2 };

static int module_types(const char *ext) {
  if (!ext) return 0;
  if (!strcmp(ext, ".js")) return ALLOW_MODULE | ALLOW_COMMONJS;
  if (!strcmp(ext, ".mjs")) return ALLOW_MODULE;
  if (!strcmp(ext, ".cjs")) return ALLOW_COMMONJS;
  return 0;
}

static const qjb_member *app_entry(const qjb_index *idx, const unsigned char *data, size_t size) {
  size_t prefix = sizeof(app_prefix) - 1;
  if (size <= prefix || memcmp(data, app_prefix, prefix)) return NULL;
  const unsigned char *start = data + prefix;
  const unsigned char *end = memchr(start, '"', size - prefix);
  if (!end || end - start > QJB_MAX_PATH) return NULL;
  size_t length = end - start;
  char name[QJB_MAX_PATH + 1];
  memcpy(name, start, length);
  name[length] = 0;
  if (!qjb_index_app_path(name, length)) return NULL;
  const qjb_member *entry = qjb_index_find(idx, name);
  if (!entry) return NULL;
  int types = module_types(strrchr(name, '.'));
  if ((types & ALLOW_MODULE) && matches_app(data, size, name, "module")) return entry;
  if ((types & ALLOW_COMMONJS) && matches_app(data, size, name, "commonjs")) return entry;
  return NULL;
}

static const char *purpose(const char *path) {
  if (path[0] == '.') return "metadata";
  const char *base = strrchr(path, '/') + 1;
  const char *ext = strrchr(base, '.');
  if (module_types(ext)) return "module";
  if (ext && !strcmp(ext, ".json")) return "json";
  char stem[8];
  size_t n = strcspn(base, ".");
  if (n >= sizeof(stem)) return "asset";
  for (size_t i = 0; i < n; ++i) {
    char c = base[i];
    stem[i] = c >= 'A' && c <= 'Z' ? c + 'a' - 'A' : c;
  }
  stem[n] = 0;
  if (!strcmp(stem, "license") || !strcmp(stem, "licence") ||
      !strcmp(stem, "copying") || !strcmp(stem, "notice")) return "license";
  return "asset";
}

struct member_hash {
  qaplet_sha256 hash;
  qjb_digest *next;
};

static int update_hash(void *context, const unsigned char *data, size_t size) {
  struct member_hash *h = context;
  if (h->next && qjb_hash_bytes(data, size, h->next++)) return -1;
  return qaplet_sha256_update(&h->hash, data, size);
}

static int hash_member(const qjb_index *idx, const qjb_member *member,
                       unsigned char buffer[BLOCK], unsigned char digest[32], qjb_digest *blocks) {
  struct member_hash h = {.next = blocks};
  int failed = qaplet_sha256_init(&h.hash) ||
               qjb_index_stream(idx, member, buffer, BLOCK, update_hash, &h) ||
               qaplet_sha256_finish(&h.hash, digest);
  qaplet_sha256_clear(&h.hash);
  return failed;
}

struct resources {
  qaplet_sha256 hash;
  size_t remaining;
};

static int emit(struct resources *out, const char *text, size_t length) {
  if (length > out->remaining) return -1;
  out->remaining -= length;
  return qaplet_sha256_update(&out->hash, text, length);
}

int qjb_format_row(char *row, size_t capacity, const qjb_member *member,
                   const unsigned char digest[32], int first) {
  static const char hex[] = "0123456789abcdef";
  char sha[65];
  for (size_t i = 0; i < 32; ++i) {
    sha[2 * i] = hex[digest[i] >> 4];
    sha[2 * i + 1] = hex[digest[i] & 15];
  }
  sha[64] = 0;
  return snprintf(row, capacity,
                   "%s{\"compression\":\"STORE\",\"path\":\"%s\",\"purpose\":\"%s\","
                   "\"sha256\":\"%s\",\"size\":%u}",
                   first ? "" : ",", member->name, purpose(member->name), sha, (unsigned)member->length);
}

static int emit_member(struct resources *out, const qjb_member *member,
                       const unsigned char digest[32], int first) {
  char row[QJB_MAX_PATH + 192];
  int n = qjb_format_row(row, sizeof(row), member, digest, first);
  if (n < 0 || (size_t)n >= sizeof(row)) return -1;
  return emit(out, row, n);
}

const qjb_member *qjb_verify(const qjb_index *idx) {
  return qjb_verify_record(idx, NULL, 0);
}

int qjb_hash_bytes(const void *data, size_t size, qjb_digest *out) {
  qaplet_sha256 hash;
  if (qaplet_sha256_init(&hash)) return -1;
  int failed = qaplet_sha256_update(&hash, data, size) || qaplet_sha256_finish(&hash, out->bytes);
  qaplet_sha256_clear(&hash);
  return failed ? -1 : 0;
}

int qjb_digest_matches(const qjb_digest *expected, const void *data, size_t size) {
  qjb_digest digest;
  return !qjb_hash_bytes(data, size, &digest) && !memcmp(digest.bytes, expected->bytes, 32);
}

const char qjb_resources_prefix[] = "{\"members\":[";
const char qjb_resources_suffix[] = "],\"schema\":\"qaplet.resources.v1\"}\n";

const qjb_member *qjb_verify_record(const qjb_index *idx, qjb_digest *table, size_t count) {
  return qjb_verify_blocks(idx, table, count, NULL);
}

const qjb_member *qjb_verify_blocks(const qjb_index *idx, qjb_digest *table, size_t count,
                                    qjb_digest **blocks) {
  if (!idx || ((table || blocks) && count != qjb_index_count(idx))) return NULL;
  const qjb_member *app = qjb_index_at(idx, APP);
  const qjb_member *build = qjb_index_at(idx, BUILD);
  const qjb_member *resources = qjb_index_at(idx, RESOURCES);
  /* Every supported app and build fits in one chunk. Compare that chunk
   * before the next member reuses the buffer. */
  unsigned char buffer[BLOCK], digest[32], expected[32];
  if (app->length > sizeof(buffer) || build->length != sizeof(qjb_build_info) - 1) return NULL;

  const qjb_member *entry = NULL, *result = NULL;
  struct resources out;
  out.remaining = resources->length;
  if (qaplet_sha256_init(&out.hash) || emit(&out, qjb_resources_prefix, sizeof(qjb_resources_prefix) - 1)) goto done;
  for (size_t i = 0; i < qjb_index_count(idx); ++i) {
    const qjb_member *member = qjb_index_at(idx, i);
    if (member == resources) continue;
    if (hash_member(idx, member, buffer, digest, blocks ? blocks[i] : NULL)) goto done;
    if (table) memcpy(table[i].bytes, digest, sizeof(digest));
    if (member == app) {
      entry = app_entry(idx, buffer, member->length);
      if (!entry) goto done;
    }
    if (member == build && memcmp(buffer, qjb_build_info, member->length)) goto done;
    if (emit_member(&out, member, digest, i == 0)) goto done;
  }
  if (emit(&out, qjb_resources_suffix, sizeof(qjb_resources_suffix) - 1) || out.remaining ||
      qaplet_sha256_finish(&out.hash, expected) ||
      hash_member(idx, resources, buffer, digest, NULL) || memcmp(digest, expected, sizeof(digest))) goto done;
  if (table) memcpy(table[RESOURCES].bytes, digest, sizeof(digest));
  result = entry;
done:
  qaplet_sha256_clear(&out.hash);
  return result;
}
