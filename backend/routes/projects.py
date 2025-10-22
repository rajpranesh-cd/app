from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import List, Optional
from datetime import datetime
from ..models.project import (
    Project, ProjectCreate, ProjectUpdate, ProjectMember, ProjectMemberRole
)
from ..utils.dependencies import get_database, get_current_active_user
from ..utils.permissions import PermissionChecker
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["Projects"])

@router.post("", response_model=Project)
async def create_project(
    project_data: ProjectCreate,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Create a new project"""
    project = Project(
        organization_id=current_user["organization_id"],
        name=project_data.name,
        client_name=project_data.client_name,
        client_email=project_data.client_email,
        description=project_data.description,
        project_type=project_data.project_type,
        start_date=project_data.start_date,
        end_date=project_data.end_date,
        scope=project_data.scope,
        exclusions=project_data.exclusions,
        methodology=project_data.methodology,
        testing_environment=project_data.testing_environment,
        created_by_id=current_user["id"]
    )
    
    project_dict = project.model_dump()
    project_dict['created_at'] = project_dict['created_at'].isoformat()
    project_dict['updated_at'] = project_dict['updated_at'].isoformat()
    project_dict['start_date'] = project_dict['start_date'].isoformat()
    if project_dict.get('end_date'):
        project_dict['end_date'] = project_dict['end_date'].isoformat()
    if project_dict.get('archived_at'):
        project_dict['archived_at'] = project_dict['archived_at'].isoformat()
    
    await db.projects.insert_one(project_dict)
    
    # Add creator as project lead
    member = ProjectMember(
        project_id=project.id,
        user_id=current_user["id"],
        role=ProjectMemberRole.PROJECT_LEAD,
        permissions={
            "can_edit_findings": True,
            "can_generate_reports": True,
            "can_invite_members": True,
            "can_edit_project": True
        }
    )
    
    member_dict = member.model_dump()
    member_dict['joined_at'] = member_dict['joined_at'].isoformat()
    if member_dict.get('last_accessed_at'):
        member_dict['last_accessed_at'] = member_dict['last_accessed_at'].isoformat()
    
    await db.project_members.insert_one(member_dict)
    
    # Add team members
    for user_id in project_data.team_members:
        if user_id != current_user["id"]:
            team_member = ProjectMember(
                project_id=project.id,
                user_id=user_id,
                role=ProjectMemberRole.PENTESTER,
                permissions={
                    "can_edit_findings": True,
                    "can_generate_reports": True,
                    "can_invite_members": False,
                    "can_edit_project": False
                }
            )
            
            team_member_dict = team_member.model_dump()
            team_member_dict['joined_at'] = team_member_dict['joined_at'].isoformat()
            if team_member_dict.get('last_accessed_at'):
                team_member_dict['last_accessed_at'] = team_member_dict['last_accessed_at'].isoformat()
            
            await db.project_members.insert_one(team_member_dict)
    
    # Log activity
    activity = {
        "id": str(project.id),
        "project_id": project.id,
        "user_id": current_user["id"],
        "action": "CREATED_PROJECT",
        "entity_type": "Project",
        "entity_id": project.id,
        "changes": {},
        "created_at": datetime.now().isoformat()
    }
    await db.activity_logs.insert_one(activity)
    
    # Mock email
    if project.client_email:
        logger.info(f"📧 Mock Email to {project.client_email}: You've been added to project '{project.name}'")
    
    return project

@router.get("", response_model=List[Project])
async def get_projects(
    status: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get all projects user has access to"""
    # Get user's project IDs
    member_projects = await db.project_members.find({"user_id": current_user["id"]}).to_list(1000)
    project_ids = [m["project_id"] for m in member_projects]
    
    # Build query
    query = {
        "id": {"$in": project_ids},
        "organization_id": current_user["organization_id"],
        "archived_at": None
    }
    
    if status:
        query["status"] = status
    
    projects = await db.projects.find(query, {"_id": 0}).to_list(1000)
    
    # Convert ISO strings to datetime
    for project in projects:
        if isinstance(project.get('created_at'), str):
            project['created_at'] = datetime.fromisoformat(project['created_at'])
        if isinstance(project.get('updated_at'), str):
            project['updated_at'] = datetime.fromisoformat(project['updated_at'])
        if isinstance(project.get('start_date'), str):
            project['start_date'] = datetime.fromisoformat(project['start_date'])
        if project.get('end_date') and isinstance(project['end_date'], str):
            project['end_date'] = datetime.fromisoformat(project['end_date'])
    
    return projects

@router.get("/{project_id}", response_model=Project)
async def get_project(
    project_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get a specific project"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    project = await db.projects.find_one({"id": project_id}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Convert ISO strings to datetime
    if isinstance(project.get('created_at'), str):
        project['created_at'] = datetime.fromisoformat(project['created_at'])
    if isinstance(project.get('updated_at'), str):
        project['updated_at'] = datetime.fromisoformat(project['updated_at'])
    if isinstance(project.get('start_date'), str):
        project['start_date'] = datetime.fromisoformat(project['start_date'])
    if project.get('end_date') and isinstance(project['end_date'], str):
        project['end_date'] = datetime.fromisoformat(project['end_date'])
    
    return project

@router.put("/{project_id}", response_model=Project)
async def update_project(
    project_id: str,
    project_data: ProjectUpdate,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Update a project"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Check permission
    can_edit = await PermissionChecker.check_project_permission(
        db, current_user["id"], project_id, "can_edit_project"
    )
    if not can_edit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to edit this project"
        )
    
    # Build update dict
    update_dict = {k: v for k, v in project_data.model_dump(exclude_unset=True).items() if v is not None}
    update_dict["updated_at"] = datetime.now().isoformat()
    
    if update_dict:
        await db.projects.update_one(
            {"id": project_id},
            {"$set": update_dict}
        )
    
    # Log activity
    activity = {
        "id": project_id,
        "project_id": project_id,
        "user_id": current_user["id"],
        "action": "UPDATED_PROJECT",
        "entity_type": "Project",
        "entity_id": project_id,
        "changes": update_dict,
        "created_at": datetime.now().isoformat()
    }
    await db.activity_logs.insert_one(activity)
    
    # Get updated project
    return await get_project(project_id, current_user, db)

@router.delete("/{project_id}")
async def delete_project(
    project_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Delete a project (actually archives it)"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Check permission
    can_edit = await PermissionChecker.check_project_permission(
        db, current_user["id"], project_id, "can_edit_project"
    )
    if not can_edit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to delete this project"
        )
    
    # Archive project
    await db.projects.update_one(
        {"id": project_id},
        {"$set": {"archived_at": datetime.now().isoformat()}}
    )
    
    return {"message": "Project archived successfully"}

@router.get("/{project_id}/members")
async def get_project_members(
    project_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get project members"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    members = await db.project_members.find({"project_id": project_id}, {"_id": 0}).to_list(1000)
    
    # Get user details for each member
    result = []
    for member in members:
        user = await db.users.find_one({"id": member["user_id"]}, {"_id": 0, "password_hash": 0, "mfa_secret": 0})
        if user:
            result.append({
                **member,
                "user": {
                    "id": user["id"],
                    "email": user["email"],
                    "first_name": user["first_name"],
                    "last_name": user["last_name"],
                    "avatar": user.get("avatar")
                }
            })
    
    return result

@router.post("/{project_id}/members")
async def add_project_member(
    project_id: str,
    user_id: str,
    role: ProjectMemberRole = ProjectMemberRole.PENTESTER,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Add member to project"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Check permission
    can_invite = await PermissionChecker.check_project_permission(
        db, current_user["id"], project_id, "can_invite_members"
    )
    if not can_invite:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to invite members"
        )
    
    # Check if already a member
    existing = await db.project_members.find_one({"project_id": project_id, "user_id": user_id})
    if existing:
        raise HTTPException(status_code=400, detail="User is already a member")
    
    # Create member
    member = ProjectMember(
        project_id=project_id,
        user_id=user_id,
        role=role,
        permissions={
            "can_edit_findings": role != ProjectMemberRole.CLIENT_VIEW_ONLY,
            "can_generate_reports": role != ProjectMemberRole.CLIENT_VIEW_ONLY,
            "can_invite_members": role == ProjectMemberRole.PROJECT_LEAD,
            "can_edit_project": role == ProjectMemberRole.PROJECT_LEAD
        }
    )
    
    member_dict = member.model_dump()
    member_dict['joined_at'] = member_dict['joined_at'].isoformat()
    if member_dict.get('last_accessed_at'):
        member_dict['last_accessed_at'] = member_dict['last_accessed_at'].isoformat()
    
    await db.project_members.insert_one(member_dict)
    
    # Send notification
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    project = await db.projects.find_one({"id": project_id}, {"_id": 0})
    logger.info(f"📧 Mock Email to {user['email']}: You've been added to project '{project['name']}'")
    
    return {"message": "Member added successfully"}

@router.delete("/{project_id}/members/{user_id}")
async def remove_project_member(
    project_id: str,
    user_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Remove member from project"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Check permission
    can_invite = await PermissionChecker.check_project_permission(
        db, current_user["id"], project_id, "can_invite_members"
    )
    if not can_invite:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to remove members"
        )
    
    await db.project_members.delete_one({"project_id": project_id, "user_id": user_id})
    
    return {"message": "Member removed successfully"}