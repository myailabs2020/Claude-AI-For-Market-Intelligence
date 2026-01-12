import logging
from mcp.server.fastmcp import FastMCP
from client import FirefliesClient

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp-fireflies")

mcp = FastMCP("Fireflies Meeting Intelligence")
client = FirefliesClient()

@mcp.tool()
def search_meetings(keyword: str) -> str:
    """
    Search for recent meetings/calls containing a keyword in the title.
    Useful for finding 'Earnings Call', 'Expert Interview', etc.
    """
    try:
        results = client.search_transcripts(keyword)
        if not results:
            return "No meetings found matching that keyword."
        
        output = []
        for t in results:
            output.append(f"ID: {t['id']} | Date: {t['date']} | Title: {t['title']}")
        return "\n".join(output)
    except Exception as e:
        return f"Error searching meetings: {str(e)}"

@mcp.tool()
def get_meeting_content(meeting_id: str, focus_topic: str = None) -> str:
    """
    Retrieves transcript. 
    OPTIMIZATION: If 'focus_topic' is provided, returns only relevant segments 
    to save context window space.
    """
    try:
        data = client.get_transcript_text(meeting_id)
        if not data:
            return "No transcript."
        
        sentences = data.get("sentences", [])
        
        if not focus_topic:
            # Return Full (Truncated to safe limit)
            return "\n".join([f"{s['speaker_name']}: {s['text']}" for s in sentences[:500]])

        # SMART WINDOWING LOGIC
        relevant_indices = []
        lower_topic = focus_topic.lower()
        
        for i, s in enumerate(sentences):
            if lower_topic in s.get('text', '').lower():
                relevant_indices.append(i)
        
        if not relevant_indices:
            return f"Topic '{focus_topic}' not found in this meeting."

        # Expand context (Get +3/-3 sentences around match)
        final_indices = set()
        for idx in relevant_indices:
            start = max(0, idx - 3)
            end = min(len(sentences), idx + 4)
            final_indices.update(range(start, end))
            
        sorted_indices = sorted(list(final_indices))
        
        # Build Output
        output = [f"--- Filtered Transcript for '{focus_topic}' ---"]
        last_idx = -1
        
        for idx in sorted_indices:
            if last_idx != -1 and idx > last_idx + 1:
                output.append("... (skipped) ...")
            
            s = sentences[idx]
            output.append(f"[{idx}] {s.get('speaker_name', 'Unknown')}: {s.get('text', '')}")
            last_idx = idx
            
        return "\n".join(output)

    except Exception as e:
        return f"Error: {str(e)}"

if __name__ == "__main__":
    mcp.run()