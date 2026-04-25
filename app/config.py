from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart Home Security Gateway"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = "sqlite:///./gateway.db"

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120
    admin_username: str = "admin"
    admin_password: str = "admin123"

    ids_window_seconds: int = 60
    ids_request_threshold: int = 120

    enable_iptables: bool = False

    tls_cert_dir: str = "./certs"
    ca_common_name: str = "SmartHomeGateway-CA"
    tls_server_cert: str = ""
    tls_server_key: str = ""
    tls_min_version: str = "TLSv1.2"

    mqtt_enabled: bool = False
    mqtt_broker_host: str = "127.0.0.1"
    mqtt_broker_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_topics: str = "home/+/telemetry"

    coap_enabled: bool = False
    coap_host: str = "0.0.0.0"
    coap_port: int = 5683

    smtp_enabled: bool = False
    smtp_host: str = "smtp.example.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "gateway@example.com"
    smtp_to: str = "admin@example.com"

    wecom_enabled: bool = False
    wecom_webhook: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
