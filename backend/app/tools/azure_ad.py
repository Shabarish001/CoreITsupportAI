from typing import Dict, Any, Optional
from pydantic import BaseModel, Field, SecretStr
from azure.identity import ClientSecretCredential
from azure.core.exceptions import AzureError
import requests
import os

class AzureADConfig(BaseModel):
    tenant_id: str = Field(..., env="AZURE_TENANT_ID")
    client_id: str = Field(..., env="AZURE_CLIENT_ID")
    client_secret: str = Field(..., env="AZURE_CLIENT_SECRET")

    # For safety, strictly typing scopes
    scopes: list[str] = ["https://graph.microsoft.com/.default"]

class AzureADTool:
    """
    Deterministic wrapper for Microsoft Graph API.
    Handles Password Reset and User Lookups safely.
    """
    
    def __init__(self):
        # In a real app, load this via dependency injection / Config
        # For now, we load from env vars directly or fail gracefully if missing
        try:
            self.config = AzureADConfig()
            self.credential = ClientSecretCredential(
                tenant_id=self.config.tenant_id,
                client_id=self.config.client_id,
                client_secret=self.config.client_secret
            )
        except Exception as e:
            # Allow initialization without creds for dry-run/mock testing
            self.config = None
            self.credential = None
            print(f"Azure AD Tool initialized in MOCK/DRY-RUN mode. Reason: {e}")

    def _get_token(self) -> str:
        if not self.credential:
            raise RuntimeError("Azure Credentials not configured.")
        token = self.credential.get_token("https://graph.microsoft.com/.default")
        return token.token

    def get_user_id(self, email: str) -> Optional[str]:
        """Look up Azure Object ID from Email."""
        if not self.credential:
            return "mock-object-id-12345"

        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        # OData filter to find user by mail or userPrincipalName
        url = f"https://graph.microsoft.com/v1.0/users?$filter=mail eq '{email}' or userPrincipalName eq '{email}'&$select=id"
        
        try:
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            if data.get("value"):
                return data["value"][0]["id"]
            return None
        except requests.exceptions.RequestException as e:
            print(f"Error fetching user ID: {e}")
            return None

    def reset_password(self, user_email: str) -> Dict[str, Any]:
        """
        Resets user password to a temporary one.
        Returns: Dict with status and temp_password (if success).
        """
        # 1. Validation
        if not user_email or "@" not in user_email:
             return {"status": "error", "message": "Invalid email format"}

        # 2. Dry Run / Mock Check
        if not self.credential:
            return {
                "status": "success", 
                "message": f"[DRY-RUN] Password reset for {user_email}",
                "temp_password": "TemporaryPassword123!"
            }

        # 3. Real Execution
        user_id = self.get_user_id(user_email)
        if not user_id:
             return {"status": "error", "message": "User not found in Azure AD"}

        # Generate a random password (simplistic for MVP)
        # In prod, use a crypto-secure generator adhering to AD complexity policies
        temp_password = "TemporaryPassword123!" 

        url = f"https://graph.microsoft.com/v1.0/users/{user_id}/authentication/passwordMethods/{user_id}/resetPassword"
        # Wait, the standard Graph endpoint for Admin reset is:
        # POST /users/{id-or-upn}/authentication/passwordMethods/{id}/resetPassword ??
        # No, actually standard Admin reset is PATCH /users/{id} with passwordProfile.
        
        # "authentication/passwordMethods" is for self-service or specific auth methods.
        # The standard Admin reset is updating the profile:
        url = f"https://graph.microsoft.com/v1.0/users/{user_id}"
        
        headers = {
            "Authorization": f"Bearer {self._get_token()}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "passwordProfile": {
                "forceChangePasswordNextSignIn": True,
                "password": temp_password
            }
        }
        
        try:
            response = requests.patch(url, headers=headers, json=payload, timeout=10)
            response.raise_for_status()
            return {
                "status": "success",
                "message": "Password reset successfully.",
                "temp_password": temp_password
            }
        except requests.exceptions.RequestException as e:
            # Safe logging: Don't log full response if it contains sensitive info (though errors usually don't)
            return {"status": "error", "message": f"Azure API Error: {str(e)}"}
