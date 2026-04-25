import json
from datetime import datetime


SUPPORTED_PROTOCOLS = {"mqtt", "coap", "http"}


def normalize_payload(protocol: str, payload: str, device_id: str, **meta) -> dict:
    protocol = protocol.lower()
    if protocol not in SUPPORTED_PROTOCOLS:
        raise ValueError(f"Unsupported protocol: {protocol}")

    parsed_payload = payload
    try:
        parsed_payload = json.dumps(json.loads(payload), ensure_ascii=False)
    except Exception:
        pass

    normalized_meta = {
        "topic": meta.get("topic"),
        "coap_path": meta.get("coap_path"),
        "http_path": meta.get("http_path"),
        "http_method": meta.get("http_method"),
        "source_ip": meta.get("source_ip"),
    }
    return {
        "device_id": device_id,
        "protocol": protocol,
        "payload": parsed_payload,
        "normalized_at": datetime.utcnow().isoformat(),
        "meta": normalized_meta,
    }
