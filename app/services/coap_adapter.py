from __future__ import annotations

from typing import Callable

from app.config import settings

try:
    import aiocoap.resource as resource
    from aiocoap import Context, Message
    from aiocoap.numbers.codes import POST
except Exception:  # pragma: no cover
    resource = None
    Context = None
    Message = None
    POST = None


class CoAPBridge:
    def __init__(self) -> None:
        self.enabled = settings.coap_enabled and Context is not None and resource is not None
        self._server_context = None

    async def start_server(self, ingest_callback: Callable[[str, str, str], None]) -> None:
        if not self.enabled:
            return

        class IngestResource(resource.Resource):
            async def render_post(self, request):
                payload = request.payload.decode("utf-8", errors="ignore")
                # ????: /ingest/<device_id>
                path = tuple(request.opt.uri_path or ())
                device_id = path[1] if len(path) > 1 else "unknown"
                ingest_callback(device_id, "coap", payload)
                return Message(payload=b"ok")

        site = resource.Site()
        site.add_resource(("ingest",), IngestResource())
        self._server_context = await Context.create_server_context(
            site,
            bind=(settings.coap_host, settings.coap_port),
        )

    async def send(self, host: str, path: str, payload: str) -> str:
        if not self.enabled:
            raise RuntimeError("CoAP is not enabled")
        protocol = await Context.create_client_context()
        req = Message(code=POST, payload=payload.encode("utf-8"), uri=f"coap://{host}/{path.lstrip('/')}")
        resp = await protocol.request(req).response
        return resp.payload.decode("utf-8", errors="ignore")
