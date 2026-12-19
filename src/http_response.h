/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_HTTP_RESPONSE_H
#define QAPLET_HTTP_RESPONSE_H
#include <stddef.h>

/* Private GET subset. Input is one complete authenticated response, including
 * the body. Return a borrowed view only for an exact, unencoded 200 response.
 * A caller must check the transfer's integrity separately before caching. */
__attribute__((visibility("hidden")))
int qaplet_http_body(const unsigned char *data, size_t size,
                     const unsigned char **body, size_t *length);
#endif
