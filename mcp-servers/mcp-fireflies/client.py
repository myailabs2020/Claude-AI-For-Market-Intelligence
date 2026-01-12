import os
import requests
import logging
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger("fireflies-client")

class FirefliesClient:
    API_URL = "https://api.fireflies.ai/graphql"

    def __init__(self):
        self.api_key = os.getenv("FIREFLIES_API_KEY")
        if not self.api_key:
            logger.error("CRITICAL: FIREFLIES_API_KEY is missing.")

    @retry(
        stop=stop_after_attempt(5), 
        wait=wait_exponential(multiplier=1, min=2, max=20),
        reraise=True
    )
    def _query(self, query: str, variables: dict = None):
        """
        Executes GraphQL query with Enterprise Retry Logic.
        """
        if not self.api_key:
            raise ValueError("API Key missing")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.post(
                self.API_URL, 
                json={"query": query, "variables": variables}, 
                headers=headers,
                timeout=15 # Explicit timeout
            )
            response.raise_for_status()
            
            data = response.json()
            
            # GraphQL specific error handling
            if "errors" in data:
                logger.error(f"GraphQL Error: {data['errors']}")
                # Don't retry on syntax errors, but maybe on server errors
                # For now, we simply raise to bubble up the issue
                raise Exception(f"Fireflies API Error: {data['errors'][0]['message']}")
                
            return data
            
        except requests.exceptions.RequestException as e:
            logger.warning(f"Network error interacting with Fireflies: {e}")
            raise e

    def search_transcripts(self, keyword: str, limit: int = 5):
        """
        Search for transcripts by title/keyword.
        """
        query = """
        query Transcripts($title: String, $limit: Int) {
            transcripts(title: $title, limit: $limit) {
                id
                title
                date
                organizer_email
                participant_emails
            }
        }
        """
        data = self._query(query, {"title": keyword, "limit": limit})
        return data.get("data", {}).get("transcripts", [])

    def get_transcript_text(self, transcript_id: str):
        """
        Fetches the sentences/text of a specific meeting.
        """
        query = """
        query Transcript($id: String!) {
            transcript(id: $id) {
                id
                title
                sentences {
                    speaker_name
                    text
                }
            }
        }
        """
        data = self._query(query, {"id": transcript_id})
        return data.get("data", {}).get("transcript", {})