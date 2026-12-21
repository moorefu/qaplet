# SPDX-License-Identifier: MIT
"""Single-process IPv4 loopback fixture shared by both clients."""
import asyncio
import base64
import hashlib
import ssl

TLS_LAYERS = ("tls", "https", "https-file", "slow", "reuse")


def payload(size):
    return (bytes(range(256)) * ((size + 255) // 256))[:size]


def response(data, mime, connection=b"close"):
    return (b"HTTP/1.1 200 OK\r\nConnection: " + connection + b"\r\nContent-Type: " + mime +
            b"\r\nContent-Length: %d\r\n\r\n" % len(data) + data)


async def websocket(reader, writer, headers, frames):
    key = next(line.split(b":", 1)[1].strip() for line in headers.splitlines()
               if line.lower().startswith(b"sec-websocket-key:"))
    accept = hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest()
    writer.write(b"HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\n"
                 b"Upgrade: websocket\r\nSec-WebSocket-Accept: " +
                 base64.b64encode(accept) + b"\r\n\r\n" + frames)
    await writer.drain()
    # Only the masked normal-close frame with reason "ok" is expected.
    if await reader.readexactly(2) != b"\x88\x84":
        raise ValueError("Unexpected close header")
    mask = await reader.readexactly(4)
    data = await reader.readexactly(4)
    if bytes(x ^ y for x, y in zip(data, mask)) != b"\x03\xe8ok":
        raise ValueError("Unexpected close payload")
    writer.write(b"\x88\x04\x03\xe8ok")


class Fixture:
    def __init__(self, layer, size, work):
        self.layer = layer
        self.body = payload(size)
        self.ssl = None
        if layer in TLS_LAYERS:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
            ctx.set_alpn_protocols(["http/1.1"])
            ctx.load_cert_chain(work / "leaf.pem", work / "leaf.key")
            self.ssl = ctx
        if layer == "reuse":
            self.first = response(self.body, b"application/octet-stream", b"keep-alive")
        if layer in ("http", "fetch", "file", "https", "https-file", "slow", "reuse"):
            self.body = response(self.body, b"application/octet-stream")
        if layer in ("ws", "sse"):
            items = [str(i).encode() * size for i in range(4)]
            if layer == "sse":
                self.body = response(b"".join(b"data: " + s + b"\n\n" for s in items),
                                     b"text/event-stream")
            else:
                length = bytes([size]) if size < 126 else b"\x7e" + size.to_bytes(2, "big")
                self.body = b"".join(b"\x81" + length + s for s in items)
        self.errors = []
        self.requests_per_connection = []
        self._handlers = set()

    async def start(self):
        return await asyncio.start_server(self._accept, "127.0.0.1", 0, backlog=512, ssl=self.ssl)

    def _accept(self, reader, writer):
        # Register synchronously, before the handler gets its first turn.
        task = asyncio.create_task(self.serve(reader, writer))
        self._handlers.add(task)
        task.add_done_callback(self._finished)

    def _finished(self, task):
        self._handlers.discard(task)
        if task.cancelled():
            self.errors.append("handler cancelled")
        elif task.exception() is not None:
            self.errors.append(repr(task.exception()))

    async def settle(self, server, timeout=5):
        """Stop accepting and record failures before callers inspect counters."""
        server.close()

        async def drained():
            # Older asyncio versions do not wait for clients in wait_closed.
            await server.wait_closed()
            while self._handlers:
                await asyncio.wait(self._handlers)

        try:
            await asyncio.wait_for(drained(), timeout)
        except asyncio.TimeoutError:
            self.errors.append("fixture settlement timeout")
            pending = list(self._handlers)
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.wait(pending, timeout=1)

    async def exchange(self, reader, writer, index):
        if self.ssl and writer.get_extra_info("ssl_object").selected_alpn_protocol() != "http/1.1":
            raise ValueError("Wrong ALPN")
        if self.layer in ("tcp", "tls"):
            if await reader.readexactly(1) != b"!":
                raise ValueError("Missing trigger")
            self.requests_per_connection[index] += 1
        else:
            if self.layer == "reuse":
                await self.read_get(reader, index)
                writer.write(self.first)
                await writer.drain()
            headers = await self.read_get(reader, index)
            if self.layer == "ws":
                await websocket(reader, writer, headers, self.body)
                return
        writer.write(self.body)

    async def read_get(self, reader, index):
        headers = await reader.readuntil(b"\r\n\r\n")
        if not headers.startswith(b"GET / HTTP/1.1\r\n"):
            raise ValueError("Unexpected request")
        self.requests_per_connection[index] += 1
        return headers

    async def serve(self, reader, writer):
        index = len(self.requests_per_connection)
        self.requests_per_connection.append(0)
        try:
            await asyncio.wait_for(self.exchange(reader, writer, index), 10)
            await writer.drain()
        except Exception as error:
            self.errors.append(repr(error))
        finally:
            writer.close()
            await writer.wait_closed()


async def _test_settlement():
    # The peer can go away before its handler finishes validation.
    for outcome in ("ok", "error", "timeout"):
        entered = asyncio.Event()
        release = asyncio.Event()

        async def exchange(reader, writer, index):
            fixture.requests_per_connection[index] += 1
            entered.set()
            await release.wait()
            if outcome == "error":
                raise ValueError("late failure")

        fixture = Fixture("tcp", 0, None)
        fixture.exchange = exchange
        server = await fixture.start()
        _, peer = await asyncio.open_connection(*server.sockets[0].getsockname())
        await asyncio.wait_for(entered.wait(), 1)
        peer.close()
        await peer.wait_closed()
        if outcome != "timeout":
            asyncio.get_running_loop().call_soon(release.set)
        await fixture.settle(server, timeout=0.05 if outcome == "timeout" else 1)
        assert not fixture._handlers and not server.is_serving()
        assert fixture.requests_per_connection == [1]
        if outcome == "ok":
            assert not fixture.errors
        else:
            expected = "late failure" if outcome == "error" else "timeout"
            assert any(expected in error for error in fixture.errors), fixture.errors


if __name__ == "__main__":
    asyncio.run(_test_settlement())
