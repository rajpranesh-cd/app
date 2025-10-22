from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid

class ProjectType(str, Enum):
    WEBAPP = "WEBAPP"
    MOBILE = "MOBILE"
    NETWORK = "NETWORK"
    API = "API"
    CLOUD = "CLOUD"
    SOCIAL_ENGINEERING = "SOCIAL_ENGINEERING"

class ProjectStatus(str, Enum):
    SCOPING = "SCOPING"
    IN_PROGRESS = "IN_PROGRESS"
    TESTING_COMPLETE = "TESTING_COMPLETE"
    REPORT_DRAFT = "REPORT_DRAFT"
    DELIVERED = "DELIVERED"
    CLOSED = "CLOSED"

class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

class ProjectMemberRole(str, Enum):
    PROJECT_LEAD = "PROJECT_LEAD"
    PENTESTER = "PENTESTER"
    REVIEWER = "REVIEWER"
    CLIENT_VIEW_ONLY = "CLIENT_VIEW_ONLY"

class Project(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    organization_id: str
    name: str
    client_name: str
    client_email: Optional[str] = None
    description: Optional[str] = None
    project_type: ProjectType
    status: ProjectStatus = ProjectStatus.SCOPING
    severity: Optional[Severity] = None
    start_date: datetime
    end_date: Optional[datetime] = None
    scope: List[Dict[str, Any]] = Field(default_factory=list)
    exclusions: List[str] = Field(default_factory=list)
    methodology: List[str] = Field(default_factory=list)
    testing_environment: Optional[str] = None
    custom_fields: Dict[str, Any] = Field(default_factory=dict)
    template_id: Optional[str] = None
    archived_at: Optional[datetime] = None
    created_by_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: datetime = Field(default_factory=lambda: datetime.now())

class ProjectCreate(BaseModel):
    name: str
    client_name: str
    client_email: Optional[str] = None
    description: Optional[str] = None
    project_type: ProjectType
    start_date: datetime
    end_date: Optional[datetime] = None
    scope: List[Dict[str, Any]] = Field(default_factory=list)
    exclusions: List[str] = Field(default_factory=list)
    methodology: List[str] = Field(default_factory=list)
    testing_environment: Optional[str] = None
    team_members: List[str] = Field(default_factory=list)

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    client_name: Optional[str] = None
    client_email: Optional[str] = None
    description: Optional[str] = None
    status: Optional[ProjectStatus] = None
    severity: Optional[Severity] = None
    end_date: Optional[datetime] = None
    scope: Optional[List[Dict[str, Any]]] = None
    exclusions: Optional[List[str]] = None

class ProjectMember(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    user_id: str
    role: ProjectMemberRole
    permissions: Dict[str, bool] = Field(default_factory=dict)
    joined_at: datetime = Field(default_factory=lambda: datetime.now())
    last_accessed_at: Optional[datetime] = None