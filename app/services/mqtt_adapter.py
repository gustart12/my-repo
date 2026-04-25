import logging
from typing import Callable

from app.config import settings

try:
    import paho.mqtt.client as mqtt
except Exception:  # pragma: no cover
    mqtt = None


class MQTTBridge:
    def __init__(self) -> None:
        self.client = None
        self.enabled = settings.mqtt_enabled and mqtt is not None
        self.connected = False

    def start(self, ingest_callback: Callable[[str, str, str], None]) -> None:
        if not self.enabled:
            return

        def on_connect(client, _userdata, _flags, rc):
            self.connected = rc == 0
            for topic in [t.strip() for t in settings.mqtt_topics.split(",") if t.strip()]:
                client.subscribe(topic)

        def on_message(_client, _userdata, msg):
            payload = msg.payload.decode("utf-8", errors="ignore")
            # topic convention: home/<device_id>/telemetry
            parts = msg.topic.split("/")
            device_id = parts[1] if len(parts) > 1 else "unknown"
            ingest_callback(device_id, "mqtt", payload)

        self.client = mqtt.Client()
        if settings.mqtt_username:
            self.client.username_pw_set(settings.mqtt_username, settings.mqtt_password)
        self.client.on_connect = on_connect
        self.client.on_message = on_message
        try:
            self.client.connect(settings.mqtt_broker_host, settings.mqtt_broker_port, keepalive=60)
            self.client.loop_start()
        except Exception as exc:  # pragma: no cover
            self.connected = False
            logging.warning(
                "MQTT broker not reachable (%s:%s): %s",
                settings.mqtt_broker_host,
                settings.mqtt_broker_port,
                exc,
            )

    def stop(self) -> None:
        if self.client is not None:
            self.client.loop_stop()
            self.client.disconnect()
