import boto3
import json
import os
from typing import Dict, Any

class SecretsManager:
    """
    Abstracts fetching secrets. 
    In Production (AWS), fetches from Secrets Manager.
    In Local, relies on Environment Variables.
    """
    def __init__(self, region_name: str = "us-east-1"):
        self.client = boto3.client("secretsmanager", region_name=region_name)

    def get_secret(self, secret_name: str) -> Dict[str, Any]:
        """
        Fetches a secret. If ENV is 'local', returns mocked/env data.
        """
        env = os.getenv("APP_ENV", "local")
        
        if env == "local":
            # In local dev, we assume variables are already in os.environ via .env
            return {}
        
        try:
            response = self.client.get_secret_value(SecretId=secret_name)
            if "SecretString" in response:
                return json.loads(response["SecretString"])
        except Exception as e:
            print(f"Error fetching secret {secret_name}: {e}")
            raise e
        return {}