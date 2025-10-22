from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum
import uuid

class AssetType(str, Enum):
    DOMAIN = "DOMAIN"
    IP_ADDRESS = "IP_ADDRESS"
    URL = "URL"
    APPLICATION = "APPLICATION"
    API_ENDPOINT = "API_ENDPOINT"
    MOBILE_APP = "MOBILE_APP"
    AWS_ACCOUNT = "AWS_ACCOUNT"
    NETWORK_RANGE = "NETWORK_RANGE"

class AssetStatus(str, Enum):
    PENDING = "PENDING"
    TESTING = "TESTING"
    COMPLETED = "COMPLETED"

class Asset(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    name: str
    type: AssetType
    value: str
    description: Optional[str] = None
    credentials: Optional[str] = None
    vulnerability_count: int = 0
    critical_vuln_count: int = 0
    high_vuln_count: int = 0
    status: AssetStatus = AssetStatus.PENDING
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: datetime = Field(default_factory=lambda: datetime.now())

class AssetCreate(BaseModel):
    name: str
    type: AssetType
    value: str
    description: Optional[str] = None
    credentials: Optional[str] = None