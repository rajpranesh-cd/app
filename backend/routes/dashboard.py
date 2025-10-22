from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Dict, Any
from datetime import datetime, timedelta
from ..utils.dependencies import get_database, get_current_active_user

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("/stats")
async def get_dashboard_stats(
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_database)
) -> Dict[str, Any]:
    """Get dashboard statistics"""
    # Get user's project IDs
    member_projects = await db.project_members.find({"user_id": current_user["id"]}).to_list(1000)
    project_ids = [m["project_id"] for m in member_projects]
    
    # Get projects
    projects = await db.projects.find({
        "id": {"$in": project_ids},
        "organization_id": current_user["organization_id"],
        "archived_at": None
    }).to_list(1000)
    
    # Get vulnerabilities
    vulnerabilities = await db.vulnerabilities.find({
        "project_id": {"$in": project_ids}
    }).to_list(10000)
    
    # Calculate stats
    active_projects = len([p for p in projects if p.get("status") in ["SCOPING", "IN_PROGRESS", "TESTING_COMPLETE"]])
    total_vulnerabilities = len(vulnerabilities)
    critical_count = len([v for v in vulnerabilities if v.get("severity") == "CRITICAL"])
    high_count = len([v for v in vulnerabilities if v.get("severity") == "HIGH"])
    medium_count = len([v for v in vulnerabilities if v.get("severity") == "MEDIUM"])
    low_count = len([v for v in vulnerabilities if v.get("severity") == "LOW"])
    info_count = len([v for v in vulnerabilities if v.get("severity") == "INFORMATIONAL"])
    
    # Get reports generated this month
    month_ago = (datetime.now() - timedelta(days=30)).isoformat()
    reports = await db.generated_reports.count_documents({
        "project_id": {"$in": project_ids},
        "generated_at": {"$gte": month_ago}
    })
    
    # Project status distribution
    status_distribution = {}
    for project in projects:
        status = project.get("status", "SCOPING")
        status_distribution[status] = status_distribution.get(status, 0) + 1
    
    # Recent activity
    recent_activity = await db.activity_logs.find({
        "project_id": {"$in": project_ids}
    }, {"_id": 0}).sort("created_at", -1).limit(20).to_list(20)
    
    return {
        "active_projects": active_projects,
        "total_vulnerabilities": total_vulnerabilities,
        "critical_findings": critical_count,
        "reports_generated": reports,
        "severity_breakdown": {
            "critical": critical_count,
            "high": high_count,
            "medium": medium_count,
            "low": low_count,
            "informational": info_count
        },
        "status_distribution": status_distribution,
        "recent_activity": recent_activity
    }