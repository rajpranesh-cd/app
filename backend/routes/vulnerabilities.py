from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import List, Optional
from datetime import datetime
from ..models.vulnerability import (
    Vulnerability, VulnerabilityCreate, VulnerabilityUpdate,
    VulnerabilityLibrary, VulnerabilitySeverity, VulnerabilityStatus
)
from ..utils.dependencies import get_database, get_current_active_user
from ..utils.permissions import PermissionChecker
from ..utils.file_handler import FileHandler
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects/{project_id}/vulnerabilities", tags=["Vulnerabilities"])

@router.post("", response_model=Vulnerability)
async def create_vulnerability(
    project_id: str,
    vuln_data: VulnerabilityCreate,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Create a new vulnerability"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Check permission
    can_edit = await PermissionChecker.check_project_permission(
        db, current_user["id"], project_id, "can_edit_findings"
    )
    if not can_edit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to create vulnerabilities"
        )
    
    # Get current max position
    existing = await db.vulnerabilities.find({"project_id": project_id}).to_list(1000)
    max_position = max([v.get("position", 0) for v in existing], default=0)
    
    vuln = Vulnerability(
        project_id=project_id,
        title=vuln_data.title,
        category=vuln_data.category,
        description=vuln_data.description,
        severity=vuln_data.severity,
        cvss_score=vuln_data.cvss_score,
        cvss_vector=vuln_data.cvss_vector,
        cwe_id=vuln_data.cwe_id,
        cve_id=vuln_data.cve_id,
        affected_assets=vuln_data.affected_assets,
        reproduction_steps=vuln_data.reproduction_steps,
        impact_description=vuln_data.impact_description,
        remediation=vuln_data.remediation,
        remediation_complexity=vuln_data.remediation_complexity,
        references=vuln_data.references,
        tags=vuln_data.tags,
        position=max_position + 1,
        created_by_id=current_user["id"],
        last_modified_by_id=current_user["id"]
    )
    
    vuln_dict = vuln.model_dump()
    vuln_dict['created_at'] = vuln_dict['created_at'].isoformat()
    vuln_dict['updated_at'] = vuln_dict['updated_at'].isoformat()
    vuln_dict['discovery_date'] = vuln_dict['discovery_date'].isoformat()
    if vuln_dict.get('retest_date'):
        vuln_dict['retest_date'] = vuln_dict['retest_date'].isoformat()
    if vuln_dict.get('fixed_date'):
        vuln_dict['fixed_date'] = vuln_dict['fixed_date'].isoformat()
    if vuln_dict.get('verified_date'):
        vuln_dict['verified_date'] = vuln_dict['verified_date'].isoformat()
    
    await db.vulnerabilities.insert_one(vuln_dict)
    
    # Log activity
    activity = {
        "id": vuln.id,
        "project_id": project_id,
        "user_id": current_user["id"],
        "action": "ADDED_VULN",
        "entity_type": "Vulnerability",
        "entity_id": vuln.id,
        "changes": {},
        "created_at": datetime.now().isoformat()
    }
    await db.activity_logs.insert_one(activity)
    
    return vuln

@router.get("", response_model=List[Vulnerability])
async def get_vulnerabilities(
    project_id: str,
    severity: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get all vulnerabilities for a project"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Build query
    query = {"project_id": project_id}
    
    if severity:
        query["severity"] = severity
    if status:
        query["status"] = status
    
    # Check if client - only show reported vulnerabilities
    is_client = PermissionChecker.is_client_user(current_user)
    if is_client:
        query["status"] = {"$in": ["REPORTED", "FIXING", "FIXED", "VERIFIED_FIXED"]}
    
    vulns = await db.vulnerabilities.find(query, {"_id": 0}).sort("position", 1).to_list(1000)
    
    # Convert ISO strings to datetime
    for vuln in vulns:
        if isinstance(vuln.get('created_at'), str):
            vuln['created_at'] = datetime.fromisoformat(vuln['created_at'])
        if isinstance(vuln.get('updated_at'), str):
            vuln['updated_at'] = datetime.fromisoformat(vuln['updated_at'])
        if isinstance(vuln.get('discovery_date'), str):
            vuln['discovery_date'] = datetime.fromisoformat(vuln['discovery_date'])
        if vuln.get('retest_date') and isinstance(vuln['retest_date'], str):
            vuln['retest_date'] = datetime.fromisoformat(vuln['retest_date'])
        if vuln.get('fixed_date') and isinstance(vuln['fixed_date'], str):
            vuln['fixed_date'] = datetime.fromisoformat(vuln['fixed_date'])
        if vuln.get('verified_date') and isinstance(vuln['verified_date'], str):
            vuln['verified_date'] = datetime.fromisoformat(vuln['verified_date'])
    
    return vulns

@router.get("/{vuln_id}", response_model=Vulnerability)
async def get_vulnerability(
    project_id: str,
    vuln_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Get a specific vulnerability"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    vuln = await db.vulnerabilities.find_one({"id": vuln_id, "project_id": project_id}, {"_id": 0})
    if not vuln:
        raise HTTPException(status_code=404, detail="Vulnerability not found")
    
    # Convert ISO strings to datetime
    if isinstance(vuln.get('created_at'), str):
        vuln['created_at'] = datetime.fromisoformat(vuln['created_at'])
    if isinstance(vuln.get('updated_at'), str):
        vuln['updated_at'] = datetime.fromisoformat(vuln['updated_at'])
    if isinstance(vuln.get('discovery_date'), str):
        vuln['discovery_date'] = datetime.fromisoformat(vuln['discovery_date'])
    if vuln.get('retest_date') and isinstance(vuln['retest_date'], str):
        vuln['retest_date'] = datetime.fromisoformat(vuln['retest_date'])
    if vuln.get('fixed_date') and isinstance(vuln['fixed_date'], str):
        vuln['fixed_date'] = datetime.fromisoformat(vuln['fixed_date'])
    if vuln.get('verified_date') and isinstance(vuln['verified_date'], str):
        vuln['verified_date'] = datetime.fromisoformat(vuln['verified_date'])
    
    return vuln

@router.put("/{vuln_id}", response_model=Vulnerability)
async def update_vulnerability(
    project_id: str,
    vuln_id: str,
    vuln_data: VulnerabilityUpdate,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Update a vulnerability"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Check permission
    can_edit = await PermissionChecker.check_project_permission(
        db, current_user["id"], project_id, "can_edit_findings"
    )
    if not can_edit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to edit vulnerabilities"
        )
    
    # Build update dict
    update_dict = {k: v for k, v in vuln_data.model_dump(exclude_unset=True).items() if v is not None}
    update_dict["updated_at"] = datetime.now().isoformat()
    update_dict["last_modified_by_id"] = current_user["id"]
    
    if update_dict:
        await db.vulnerabilities.update_one(
            {"id": vuln_id, "project_id": project_id},
            {"$set": update_dict}
        )
    
    # Log activity
    activity = {
        "id": vuln_id,
        "project_id": project_id,
        "user_id": current_user["id"],
        "action": "UPDATED_VULN",
        "entity_type": "Vulnerability",
        "entity_id": vuln_id,
        "changes": update_dict,
        "created_at": datetime.now().isoformat()
    }
    await db.activity_logs.insert_one(activity)
    
    # Get updated vulnerability
    return await get_vulnerability(project_id, vuln_id, current_user, db)

@router.delete("/{vuln_id}")
async def delete_vulnerability(
    project_id: str,
    vuln_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Delete a vulnerability"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Check permission
    can_edit = await PermissionChecker.check_project_permission(
        db, current_user["id"], project_id, "can_edit_findings"
    )
    if not can_edit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to delete vulnerabilities"
        )
    
    await db.vulnerabilities.delete_one({"id": vuln_id, "project_id": project_id})
    
    return {"message": "Vulnerability deleted successfully"}

@router.post("/{vuln_id}/evidence")
async def upload_evidence(
    project_id: str,
    vuln_id: str,
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Upload evidence file for vulnerability"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Save file
    file_path = await FileHandler.save_file(file, "evidence")
    
    # Add to vulnerability
    await db.vulnerabilities.update_one(
        {"id": vuln_id, "project_id": project_id},
        {"$push": {"evidence_urls": file_path}}
    )
    
    return {"file_path": file_path}

@router.delete("/{vuln_id}/evidence")
async def delete_evidence(
    project_id: str,
    vuln_id: str,
    file_path: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Delete evidence file"""
    await PermissionChecker.require_project_access(db, current_user["id"], project_id)
    
    # Delete file
    await FileHandler.delete_file(file_path)
    
    # Remove from vulnerability
    await db.vulnerabilities.update_one(
        {"id": vuln_id, "project_id": project_id},
        {"$pull": {"evidence_urls": file_path}}
    )
    
    return {"message": "Evidence deleted successfully"}