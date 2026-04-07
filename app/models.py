from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class Fingerprint(BaseModel):
    type: str   # "canvas", "webgl", "fonts", "audio"
    hash: str

class Identifier(BaseModel):
    type: str   # "ip_subnet", "phone_prefix", "address_normalized"
    value: str

class UserRegistration(BaseModel):
    user_id: str
    name: str
    fingerprints: List[Fingerprint]
    identifiers: List[Identifier]
    banned: bool = False

class RiskResponse(BaseModel):
    user_id: str
    cluster_id: Optional[str]
    cluster_size: int
    banned_users_in_cluster: int
    risk_score: float