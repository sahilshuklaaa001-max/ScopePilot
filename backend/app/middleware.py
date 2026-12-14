"""Bound request bodies and per-process AI request rates without trusting forwarded IPs."""
import json
import threading
import time
from collections import deque


class RequestProtection:
    def __init__(self, app, max_bytes: int, ai_requests_per_minute: int):
        self.app = app
        self.max_bytes = max_bytes
        self.limit = ai_requests_per_minute
        self.clients: dict[str, deque[float]] = {}
        self.lock = threading.Lock()
        self.last_cleanup = 0.0

    async def _reject(self, send, status: int, code: str, message: str, retry_after: int | None = None):
        body = json.dumps({'error': {'code': code, 'message': message}}).encode('utf-8')
        headers = [(b'content-type', b'application/json'), (b'content-length', str(len(body)).encode()), (b'cache-control', b'no-store')]
        if retry_after is not None:
            headers.append((b'retry-after', str(retry_after).encode()))
        await send({'type': 'http.response.start', 'status': status, 'headers': headers})
        await send({'type': 'http.response.body', 'body': body})

    def _allow(self, host: str, limit: int | None = None) -> tuple[bool, int]:
        now = time.monotonic()
        with self.lock:
            # Prune expired entries and cap state growth under many distinct clients.
            if now - self.last_cleanup >= 30 or (host not in self.clients and len(self.clients) >= 10000):
                for key, timestamps in list(self.clients.items()):
                    while timestamps and timestamps[0] <= now - 60:
                        timestamps.popleft()
                    if not timestamps:
                        del self.clients[key]
                self.last_cleanup = now
            if host not in self.clients and len(self.clients) >= 10000:
                return False, 60
            timestamps = self.clients.setdefault(host, deque())
            while timestamps and timestamps[0] <= now - 60:
                timestamps.popleft()
            if len(timestamps) >= (limit if limit is not None else self.limit):
                return False, max(1, int(61 - (now - timestamps[0])))
            timestamps.append(now)
            return True, 0

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        method, path = scope['method'], scope['path']
        if method in {'POST', 'PUT', 'PATCH'}:
            headers = dict(scope.get('headers', []))
            length = headers.get(b'content-length')
            try:
                if length is not None:
                    size_hint = int(length)
                    if size_hint < 0:
                        raise ValueError('Negative request length')
                    if size_hint > self.max_bytes:
                        await self._reject(send, 413, 'REQUEST_TOO_LARGE', 'Request exceeds the allowed size.')
                        return
            except ValueError:
                await self._reject(send, 400, 'INVALID_CONTENT_LENGTH', 'Invalid request length.')
                return
            if method == 'POST' and path in {'/api/analyze', '/api/clarify'}:
                client = scope.get('client')
                allowed, retry = self._allow(client[0] if client else 'unknown')
                if not allowed:
                    await self._reject(send, 429, 'RATE_LIMITED', 'Too many analysis requests. Wait before retrying.', retry)
                    return
            if method == 'POST' and (path == '/api/projects' or (path.startswith('/api/projects/') and path.endswith('/review-links')) or (path.startswith('/api/reviews/') and path.endswith('/actions'))):
                client = scope.get('client')
                host = client[0] if client else 'unknown'
                category = 'create' if path == '/api/projects' else 'review-link' if path.endswith('/review-links') else 'review-action'
                allowed, retry = self._allow(f'{category}:{host}', 60)
                if not allowed:
                    await self._reject(send, 429, 'RATE_LIMITED', 'Too many requests. Wait before retrying.', retry)
                    return
            chunks, size = [], 0
            while True:
                message = await receive()
                if message['type'] == 'http.disconnect':
                    return
                chunk = message.get('body', b'')
                size += len(chunk)
                if size > self.max_bytes:
                    await self._reject(send, 413, 'REQUEST_TOO_LARGE', 'Request exceeds the allowed size.')
                    return
                chunks.append(chunk)
                if not message.get('more_body', False):
                    break
            body = b''.join(chunks)
            delivered = False
            async def replay():
                nonlocal delivered
                if delivered:
                    return await receive()
                delivered = True
                return {'type': 'http.request', 'body': body, 'more_body': False}
            await self.app(scope, replay, send)
            return
        await self.app(scope, receive, send)
