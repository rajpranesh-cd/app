import os
import aiofiles
import uuid
from pathlib import Path
from typing import Optional
from fastapi import UploadFile

STORAGE_PATH = Path("/app/storage")

class FileHandler:
    @staticmethod
    async def save_file(file: UploadFile, folder: str) -> str:
        """Save an uploaded file and return the path"""
        # Create folder if it doesn't exist
        folder_path = STORAGE_PATH / folder
        folder_path.mkdir(parents=True, exist_ok=True)
        
        # Generate unique filename
        file_extension = Path(file.filename).suffix
        unique_filename = f"{uuid.uuid4()}{file_extension}"
        file_path = folder_path / unique_filename
        
        # Save file
        async with aiofiles.open(file_path, 'wb') as f:
            content = await file.read()
            await f.write(content)
        
        return f"/storage/{folder}/{unique_filename}"
    
    @staticmethod
    async def delete_file(file_path: str) -> bool:
        """Delete a file"""
        try:
            full_path = Path("/app") / file_path.lstrip("/")
            if full_path.exists():
                full_path.unlink()
                return True
            return False
        except Exception:
            return False
    
    @staticmethod
    def get_file_url(file_path: str) -> str:
        """Get the URL for a file"""
        return file_path