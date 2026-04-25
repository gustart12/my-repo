from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class AdminLoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class DeviceRegisterIn(BaseModel):
    device_id: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    protocol: Literal["mqtt", "coap", "http"]
    cert_fingerprint: str | None = None


class DeviceAuthIn(BaseModel):
    device_id: str
    token: str


class DeviceOut(BaseModel):
    device_id: str
    name: str
    protocol: str
    is_active: bool

    class Config:
        from_attributes = True


class CertificateOut(BaseModel):
    device_id: str
    cert_path: str
    cert_pem: str


class IngestEventIn(BaseModel):
    device_id: str
    protocol: Literal["mqtt", "coap", "http"]
    payload: str
    source_ip: str | None = None
    topic: str | None = None
    coap_path: str | None = None
    http_path: str | None = None
    http_method: str | None = None


class CoAPProxyIn(BaseModel):
    host: str
    path: str
    payload: str


class PolicyIn(BaseModel):
    name: str
    source_device_id: str
    target_device_id: str
    action: Literal["allow", "deny"] = "allow"
    time_window: str | None = Field(default=None, description="Mon,Tue,Wed 08:00-18:30")
    enabled: bool = True


class PolicyUpdateIn(BaseModel):
    action: Literal["allow", "deny"]
    time_window: str | None = Field(default=None, description="Mon,Tue,Wed 08:00-18:30")
    enabled: bool = True


class AccessCheckIn(BaseModel):
    source_device_id: str
    target_device_id: str


class PolicyOut(BaseModel):
    id: int
    name: str
    source_device_id: str
    target_device_id: str
    action: str
    time_window: str | None
    enabled: bool

    class Config:
        from_attributes = True


class EventOut(BaseModel):
    id: int
    event_type: str
    level: str
    source_device_id: str | None
    source_ip: str | None
    description: str
    created_at: datetime

    class Config:
        from_attributes = True


class TLSStatusOut(BaseModel):
    tls_enabled: bool
    min_version: str
    cert_exists: bool
    key_exists: bool
    recommendation: str


class NormalizedEventOut(BaseModel):
    device_id: str
    protocol: str
    payload: str
    normalized_at: str
    meta: dict[str, Any]
