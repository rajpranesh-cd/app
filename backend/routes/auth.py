from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from datetime import datetime, timedelta
import speakeasy
import qrcode
import io
import base64
from ..models.user import User, UserCreate, UserLogin, UserResponse, TokenResponse, UserRole
from ..models.organization import Organization, OrganizationCreate
from ..utils.auth import get_password_hash, verify_password, create_access_token
from ..utils.dependencies import get_database, get_current_active_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=TokenResponse)
async def register(user_data: UserCreate, db: AsyncIOMotorDatabase = Depends(get_database)):
    """Register a new user and organization"""
    # Check if user already exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create organization
    org = Organization(
        name=user_data.organization_name or f"{user_data.first_name}'s Organization"
    )
    org_dict = org.model_dump()
    org_dict['created_at'] = org_dict['created_at'].isoformat()
    org_dict['updated_at'] = org_dict['updated_at'].isoformat()
    await db.organizations.insert_one(org_dict)
    
    # Create user
    user = User(
        email=user_data.email,
        password_hash=get_password_hash(user_data.password),
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        role=UserRole.ADMIN,  # First user is admin
        organization_id=org.id,
        email_verified=True  # Auto-verify for now
    )
    
    user_dict = user.model_dump()
    user_dict['created_at'] = user_dict['created_at'].isoformat()
    user_dict['updated_at'] = user_dict['updated_at'].isoformat()
    if user_dict.get('last_login'):
        user_dict['last_login'] = user_dict['last_login'].isoformat()
    
    await db.users.insert_one(user_dict)
    
    # Mock email verification
    logger.info(f"📧 Mock Email: Welcome {user.email}! Your account has been created.")
    
    # Create access token
    access_token = create_access_token(data={"sub": user.id})
    
    user_response = UserResponse(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        role=user.role,
        avatar=user.avatar,
        mfa_enabled=user.mfa_enabled,
        email_verified=user.email_verified,
        organization_id=user.organization_id
    )
    
    return TokenResponse(access_token=access_token, user=user_response)

@router.post("/login", response_model=TokenResponse)
async def login(credentials: UserLogin, db: AsyncIOMotorDatabase = Depends(get_database)):
    """Login user"""
    # Find user
    user = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    # Verify password
    if not verify_password(credentials.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    # Check if MFA is enabled
    if user.get("mfa_enabled", False):
        if not credentials.mfa_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="MFA code required"
            )
        
        # Verify MFA code
        if not speakeasy.totp_verify(user["mfa_secret"], credentials.mfa_code, window=1):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid MFA code"
            )
    
    # Update last login
    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {"last_login": datetime.now().isoformat()}}
    )
    
    # Create access token
    access_token = create_access_token(data={"sub": user["id"]})
    
    user_response = UserResponse(
        id=user["id"],
        email=user["email"],
        first_name=user["first_name"],
        last_name=user["last_name"],
        role=user["role"],
        avatar=user.get("avatar"),
        mfa_enabled=user.get("mfa_enabled", False),
        email_verified=user.get("email_verified", False),
        organization_id=user["organization_id"]
    )
    
    return TokenResponse(access_token=access_token, user=user_response)

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: dict = Depends(get_current_active_user)):
    """Get current user information"""
    return UserResponse(
        id=current_user["id"],
        email=current_user["email"],
        first_name=current_user["first_name"],
        last_name=current_user["last_name"],
        role=current_user["role"],
        avatar=current_user.get("avatar"),
        mfa_enabled=current_user.get("mfa_enabled", False),
        email_verified=current_user.get("email_verified", False),
        organization_id=current_user["organization_id"]
    )

@router.post("/2fa/setup")
async def setup_2fa(current_user: dict = Depends(get_current_active_user), db: AsyncIOMotorDatabase = Depends(get_database)):
    """Setup 2FA for user"""
    # Generate secret
    secret = speakeasy.random_secret(length=20)
    
    # Generate QR code
    totp_uri = f"otpauth://totp/PentestPlatform:{current_user['email']}?secret={secret}&issuer=PentestPlatform"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(totp_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to base64
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    qr_code_base64 = base64.b64encode(buffer.getvalue()).decode()
    
    # Store secret (temporarily, user needs to verify)
    await db.users.update_one(
        {"id": current_user["id"]},
        {"$set": {"mfa_secret": secret}}
    )
    
    return {
        "secret": secret,
        "qr_code": f"data:image/png;base64,{qr_code_base64}",
        "manual_entry_code": secret
    }

@router.post("/2fa/verify")
async def verify_2fa(code: str, current_user: dict = Depends(get_current_active_user), db: AsyncIOMotorDatabase = Depends(get_database)):
    """Verify 2FA code and enable it"""
    user = await db.users.find_one({"id": current_user["id"]}, {"_id": 0})
    
    if not user.get("mfa_secret"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="2FA not set up"
        )
    
    # Verify code
    if not speakeasy.totp_verify(user["mfa_secret"], code, window=1):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid code"
        )
    
    # Enable 2FA
    await db.users.update_one(
        {"id": current_user["id"]},
        {"$set": {"mfa_enabled": True}}
    )
    
    return {"message": "2FA enabled successfully"}

@router.post("/2fa/disable")
async def disable_2fa(current_user: dict = Depends(get_current_active_user), db: AsyncIOMotorDatabase = Depends(get_database)):
    """Disable 2FA"""
    await db.users.update_one(
        {"id": current_user["id"]},
        {"$set": {"mfa_enabled": False, "mfa_secret": None}}
    )
    
    return {"message": "2FA disabled successfully"}

@router.post("/forgot-password")
async def forgot_password(email: str, db: AsyncIOMotorDatabase = Depends(get_database)):
    """Request password reset"""
    user = await db.users.find_one({"email": email}, {"_id": 0})
    
    if not user:
        # Don't reveal if email exists
        return {"message": "If the email exists, a reset link has been sent"}
    
    # Generate reset token
    reset_token = create_access_token(
        data={"sub": user["id"], "type": "password_reset"},
        expires_delta=timedelta(hours=1)
    )
    
    # Mock email
    logger.info(f"📧 Mock Email to {email}: Password reset link: http://localhost:3000/reset-password?token={reset_token}")
    
    return {"message": "If the email exists, a reset link has been sent"}

@router.post("/reset-password")
async def reset_password(token: str, new_password: str, db: AsyncIOMotorDatabase = Depends(get_database)):
    """Reset password with token"""
    from ..utils.auth import verify_token
    
    payload = verify_token(token)
    if not payload or payload.get("type") != "password_reset":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired token"
        )
    
    user_id = payload.get("sub")
    
    # Update password
    await db.users.update_one(
        {"id": user_id},
        {"$set": {"password_hash": get_password_hash(new_password)}}
    )
    
    # Mock email
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    logger.info(f"📧 Mock Email to {user['email']}: Your password has been reset successfully.")
    
    return {"message": "Password reset successfully"}