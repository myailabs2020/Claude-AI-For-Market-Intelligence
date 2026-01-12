import os
import io
import time
import shutil
import tempfile
import logging
from typing import Optional

# Third-party imports
import pdfplumber
import pytesseract
from PIL import Image
from tenacity import retry, stop_after_attempt, wait_exponential
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from mcp.server.fastmcp import FastMCP

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp-drive")

# Initialize FastMCP
mcp = FastMCP("Google Drive Semiconductor Intel")

# --- CONFIGURATION ---
SCOPES = ['https://www.googleapis.com/auth/drive.readonly']
SERVICE_ACCOUNT_FILE = '/app/service_account.json'

# Cache Configuration (Optimization: Disk Cache)
CACHE_DIR = "/tmp/drive_cache"
MAX_CACHE_SIZE_BYTES = 500 * 1024 * 1024  # 500 MB
os.makedirs(CACHE_DIR, exist_ok=True)

# --- HELPER FUNCTIONS ---

def get_drive_service():
    """Singleton connection to Drive API"""
    try:
        creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        return build('drive', 'v3', credentials=creds)
    except Exception as e:
        logger.error(f"Failed to authenticate with Google Drive: {e}")
        raise RuntimeError("Google Drive Authentication Failed. Check service_account.json")

def clean_cache_lru():
    """Removes old files if cache exceeds limit"""
    try:
        current_size = sum(os.path.getsize(os.path.join(CACHE_DIR, f)) for f in os.listdir(CACHE_DIR))
        if current_size > MAX_CACHE_SIZE_BYTES:
            # Sort files by access time (oldest first)
            files = [os.path.join(CACHE_DIR, f) for f in os.listdir(CACHE_DIR)]
            files.sort(key=os.path.getatime)
            
            for f in files:
                try:
                    size = os.path.getsize(f)
                    os.remove(f)
                    current_size -= size
                    if current_size < (MAX_CACHE_SIZE_BYTES * 0.8):
                        break
                except OSError:
                    pass
    except Exception as e:
        logger.warning(f"Cache cleanup failed: {e}")

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def download_file_stream(service, file_id, destination_path):
    """Downloads file with exponential backoff retry"""
    request = service.files().get_media(fileId=file_id)
    with open(destination_path, "wb") as fh:
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while done is False:
            status, done = downloader.next_chunk()

def extract_content_from_pdf(file_path: str, max_pages: int = 15) -> str:
    """
    Advanced Extraction:
    1. Extracts Text.
    2. Extracts Tables as Markdown.
    3. Fallback to OCR if page is an image.
    """
    content_parts = []
    
    try:
        with pdfplumber.open(file_path) as pdf:
            pages_to_process = pdf.pages[:max_pages]
            
            for i, page in enumerate(pages_to_process):
                page_text = ""
                
                # A. Try Standard Text Extraction
                raw_text = page.extract_text()
                
                # B. OCR Fallback (Optimization: Tesseract)
                # If text is very short (< 50 chars), assume scanned image
                if not raw_text or len(raw_text) < 50:
                    logger.info(f"Page {i+1} seems scanned. Running OCR...")
                    try:
                        # 300 DPI for better accuracy
                        img = page.to_image(resolution=300).original
                        raw_text = pytesseract.image_to_string(img)
                        page_text += f"\n[OCR Extracted Page {i+1}]:\n{raw_text}\n"
                    except Exception as ocr_err:
                        logger.error(f"OCR Failed on page {i+1}: {ocr_err}")
                else:
                    page_text += raw_text

                # C. Table Extraction (Optimization: Table-Aware)
                tables = page.extract_tables()
                if tables:
                    page_text += "\n[Tables Detected]:\n"
                    for table in tables:
                        # Convert to Markdown Table
                        if table:
                            # Header
                            page_text += "\n| " + " | ".join([str(c).replace('\n', ' ') if c else '' for c in table[0]]) + " |\n"
                            # Separator
                            page_text += "| " + " | ".join(["---"] * len(table[0])) + " |\n"
                            # Rows
                            for row in table[1:]:
                                page_text += "| " + " | ".join([str(c).replace('\n', ' ') if c else '' for c in row]) + " |\n"
                
                content_parts.append(page_text)
                
            if len(pdf.pages) > max_pages:
                content_parts.append(f"\n... [Document truncated. Processed {max_pages} of {len(pdf.pages)} pages] ...")

    except Exception as e:
        return f"PDF Processing Error: {str(e)}"

    return "\n".join(content_parts)

# --- MCP TOOLS ---

@mcp.tool()
def search_files(query: str, limit: int = 10) -> str:
    """
    Search Google Drive for files (datasheets, reports, risks).
    """
    try:
        service = get_drive_service()
        # Filter for non-trashed files
        q = f"name contains '{query}' and trashed = false"
        
        results = service.files().list(
            q=q, pageSize=limit, fields="nextPageToken, files(id, name, mimeType)"
        ).execute()
        
        files = results.get('files', [])
        if not files:
            return "No files found matching that query."
        
        return "\n".join([f"ID: {f['id']} | Name: {f['name']} | Type: {f['mimeType']}" for f in files])
    except Exception as e:
        return f"Search failed: {str(e)}"

@mcp.tool()
def read_file_content(file_id: str, mime_type: str = "application/pdf") -> str:
    """
    Downloads and reads a file. Uses local caching to speed up repeated access.
    Handles PDFs (with tables/OCR) and Text files.
    """
    service = get_drive_service()
    
    # 1. Check Cache (Optimization: LRU Disk Cache)
    cached_path = os.path.join(CACHE_DIR, file_id)
    file_path = cached_path
    
    try:
        if os.path.exists(cached_path):
            logger.info(f"Cache hit for {file_id}")
            os.utime(cached_path, None) # Touch file to update LRU
        else:
            logger.info(f"Cache miss for {file_id}. Downloading...")
            clean_cache_lru() # Make space
            download_file_stream(service, file_id, cached_path)

        # 2. Extract Content based on Type
        content = ""
        if "pdf" in mime_type.lower():
            content = extract_content_from_pdf(file_path)
        else:
            # Assume text-based (CSV, txt, md)
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(15000) # Read first 15k chars for text files

        return content

    except Exception as e:
        # If file is corrupt, remove from cache
        if os.path.exists(cached_path):
            os.remove(cached_path)
        return f"Error reading file: {str(e)}"

if __name__ == "__main__":
    mcp.run()