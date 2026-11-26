"""Bound product bodies using the public ASGI receive protocol."""
import asyncio

from starlette.responses import JSONResponse


class BoundedProductBody:
    def __init__(self, app, maximum=16*1024*1024, timeout=5):
        self.app, self.maximum, self.timeout = app, maximum, timeout

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['method'] not in ('POST','DELETE') or not scope['path'].startswith('/api/'):
            return await self.app(scope,receive,send)
        data = bytearray()
        async def read():
            while True:
                message = await receive()
                if message['type'] == 'http.disconnect':
                    raise ConnectionError()
                if len(data)+len(message.get('body',b'')) > self.maximum:
                    raise OverflowError()
                data.extend(message.get('body',b''))
                if not message.get('more_body',False):
                    return
        try:
            await asyncio.wait_for(read(), self.timeout)
        except (OverflowError, asyncio.TimeoutError, ConnectionError) as exc:
            code = 413 if isinstance(exc,OverflowError) else 408
            return await JSONResponse({'detail':'Body too large or incomplete'},status_code=code)(scope,receive,send)
        delivered=False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered=True
                return {'type':'http.request','body':bytes(data),'more_body':False}
            return await receive()
        await self.app(scope,replay,send)
