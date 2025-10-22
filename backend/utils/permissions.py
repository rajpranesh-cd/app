from fastapi import HTTPException, status
from typing import List
from ..models.user import UserRole
from ..models.project import ProjectMemberRole

class PermissionChecker:
    @staticmethod
    async def check_project_access(db, user_id: str, project_id: str) -> bool:
        """Check if user has access to a project"""
        member = await db.project_members.find_one({
            "user_id": user_id,
            "project_id": project_id
        })
        return member is not None
    
    @staticmethod
    async def check_project_permission(db, user_id: str, project_id: str, permission: str) -> bool:
        """Check if user has specific permission in a project"""
        member = await db.project_members.find_one({
            "user_id": user_id,
            "project_id": project_id
        })
        
        if not member:
            return False
        
        # Project leads and admins have all permissions
        if member.get("role") in [ProjectMemberRole.PROJECT_LEAD]:
            return True
        
        # Check specific permission
        permissions = member.get("permissions", {})
        return permissions.get(permission, False)
    
    @staticmethod
    async def require_project_access(db, user_id: str, project_id: str):
        """Raise exception if user doesn't have access to project"""
        if not await PermissionChecker.check_project_access(db, user_id, project_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this project"
            )
    
    @staticmethod
    async def require_role(user: dict, allowed_roles: List[str]):
        """Raise exception if user doesn't have required role"""
        if user.get("role") not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions"
            )
    
    @staticmethod
    def is_client_user(user: dict) -> bool:
        """Check if user is a client"""
        return user.get("role") == UserRole.CLIENT