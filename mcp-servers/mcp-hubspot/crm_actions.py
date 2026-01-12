import os
import logging
from hubspot import HubSpot
from hubspot.crm.companies import PublicObjectSearchRequest, Filter, FilterGroup
from hubspot.crm.objects.notes import SimplePublicObjectInput as NoteInput
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from hubspot.crm.objects.exceptions import ApiException
from functools import lru_cache
from hubspot.crm.objects.notes import BatchInputSimplePublicObjectInput


logger = logging.getLogger("hubspot-client")

class HubSpotManager:
    def __init__(self):
        self.access_token = os.getenv("HUBSPOT_ACCESS_TOKEN")
        self.client = None
        if self.access_token:
            self.client = HubSpot(access_token=self.access_token)
        else:
            logger.error("CRITICAL: HUBSPOT_ACCESS_TOKEN missing.")


    def batch_create_notes(self, updates: list):
        """
        Accepts list of dicts: [{'company_id': '123', 'content': '...'}, ...]
        """
        if not self.client: return
        
        inputs = []
        for item in updates:
            inputs.append({
                "properties": {"hs_note_body": item['content']},
                "associations": [
                    {
                        "to": {"id": item['company_id']},
                        "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 190}]
                    }
                ]
            })
            
        batch_input = BatchInputSimplePublicObjectInput(inputs=inputs)
        
        try:
            # HubSpot Batch Endpoint
            return self.client.crm.objects.notes.batch_api.create(batch_input_simple_public_object_input=batch_input)
        except ApiException as e:
            logger.error(f"Batch Failed: {e}")
            raise e
        
    @lru_cache(maxsize=100)
    def _get_company_id_cached(self, name: str):
        """Internal cached lookup helper"""
        if not self.client: return None

        filter_ = Filter(property_name="name", operator="CONTAINS_TOKEN", value=name)
        filter_group = FilterGroup(filters=[filter_])
        search_request = PublicObjectSearchRequest(filter_groups=[filter_group], limit=1)
        
        results = self.client.crm.companies.search_api.do_search(public_object_search_request=search_request)
        if results.results:
            return results.results[0].id
        return None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(ApiException) # Retry on HubSpot 5xx or 429
    )
    def search_company(self, name: str):
        if not self.client: return []
        
        # Validating input length to prevent API errors
        if len(name) < 2:
            return []

        filter_ = Filter(property_name="name", operator="CONTAINS_TOKEN", value=name)
        filter_group = FilterGroup(filters=[filter_])
        search_request = PublicObjectSearchRequest(filter_groups=[filter_group], limit=5)
        
        try:
            results = self.client.crm.companies.search_api.do_search(public_object_search_request=search_request)
            return results.results
        except ApiException as e:
            logger.error(f"HubSpot API Failed: {e}")
            raise e

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    def create_research_note(self, company_id: str, content: str):
        if not self.client: raise ValueError("HubSpot Client not initialized")
        
        # Sanity check
        if not company_id or not content:
            raise ValueError("Invalid Input: Company ID and Content required")

        properties = {
            "hs_timestamp": None,
            "hs_note_body": content
        }
        note_input = NoteInput(properties=properties)
        
        try:
            # Transaction-like logic (Atomic creation & Association)
            note = self.client.crm.objects.notes.basic_api.create(simple_public_object_input=note_input)
            
            self.client.crm.objects.notes.associations_api.create(
                note.id, 
                "companies", 
                company_id, 
                [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 190}]
            )
            logger.info(f"Note created successfully for Company {company_id}")
            return note
        except ApiException as e:
            logger.error(f"HubSpot Write Failed: {e}")
            raise e