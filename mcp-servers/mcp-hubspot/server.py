import json
import logging
from mcp.server.fastmcp import FastMCP
from crm_actions import HubSpotManager
import bleach
import hashlib
from cachetools import TTLCache

logging.basicConfig(level=logging.INFO)
mcp = FastMCP("HubSpot CRM Operations")
hs = HubSpotManager()

ALLOWED_TAGS = ['b', 'i', 'u', 'br', 'p', 'ul', 'li', 'strong', 'em']

idempotency_cache = TTLCache(maxsize=1000, ttl=60)

def sanitize_content(content: str) -> str:
    """
    Strips script tags and malicious attributes.
    """
    return bleach.clean(content, tags=ALLOWED_TAGS, strip=True)

def is_duplicate(company_id: str, content: str) -> bool:
    """Check if we just wrote this exact note."""
    # Create a unique signature
    payload_hash = hashlib.sha256(f"{company_id}:{content}".encode()).hexdigest()
    
    if payload_hash in idempotency_cache:
        return True
    
    idempotency_cache[payload_hash] = True
    return False

@mcp.tool()
def find_company_id(name: str) -> str:
    """
    Finds the HubSpot Company ID for a given company name (e.g., 'NVIDIA', 'TSMC').
    """
    try:
        results = hs.search_company(name)
        if not results:
            return "No company found."
        
        output = []
        for c in results:
            # Safe access to properties
            c_name = c.properties.get('name', 'Unknown')
            c_domain = c.properties.get('domain', 'N/A')
            output.append(f"ID: {c.id} | Name: {c_name} | Domain: {c_domain}")
        
        return "\n".join(output)
    except Exception as e:
        return f"Search failed: {str(e)}"

@mcp.tool()
def draft_research_note(company_id: str, content: str) -> str:
    try:
        if is_duplicate(company_id, content):
            return "SKIPPED: Duplicate note detected within 60 seconds. Action ignored."
        
        clean_content = sanitize_content(content)

        final_content = f"<b>[AI GENERATED]</b><br/>{clean_content}"
        result = hs.create_research_note(company_id, final_content)
        return f"Note created: {result.id}"
    except Exception as e:
        return f"Error: {e}"
    
@mcp.tool()
def get_company_id_fast(name: str) -> str:
    """
    Fast lookup for Company ID. Uses internal cache to save API calls.
    Use this before 'draft_research_note'.
    """
    try:
        # Use the cached private method
        c_id = hs._get_company_id_cached(name)
        if c_id:
            return c_id
        return "Company not found."
    except Exception as e:
        return f"Error: {str(e)}"
    
@mcp.tool()
def batch_draft_notes(updates_json: str) -> str:
    """
    Create notes for multiple companies at once.
    Args:
        updates_json: JSON string list of objects e.g. '[{"company_id": "123", "content": "note"}]'
    """
    try:
        updates = json.loads(updates_json)
        # Validate and Sanitize inputs in loop
        for u in updates:
            u['content'] = sanitize_content(u['content'])
            
        result = hs.batch_create_notes(updates)
        return f"Successfully created {len(result.results)} notes in batch."
    except Exception as e:
        return f"Batch failed: {str(e)}"

if __name__ == "__main__":
    mcp.run()