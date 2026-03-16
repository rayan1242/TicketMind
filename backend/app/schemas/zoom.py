from pydantic import BaseModel


class ZoomWebhookPayload(BaseModel):
    event: str
    payload: dict


class ZoomConnectionStatus(BaseModel):
    connected: bool
    email: str | None = None
