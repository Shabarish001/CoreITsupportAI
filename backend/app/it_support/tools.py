# backend/app/agent/tools.py
import json
from datetime import datetime

def verify_identity(user_email: str) -> str:
    """
    Simulates checking if a user exists in the Active Directory.
    
    Args:
        user_email: The email address of the user to verify.
    """
    # Mock database lookup
    print(f"[TOOL EXECUTION] Verifying identity for: {user_email}")
    if "admin" in user_email:
        return json.dumps({"status": "verified", "role": "admin", "risk_profile": "high"})
    return json.dumps({"status": "verified", "role": "standard_user", "risk_profile": "low"})

def simulate_password_reset(user_email: str) -> str:
    """
    Simulates the action of resetting a user's password.
    CRITICAL: This tool requires USER CONFIRMATION before execution.
    
    Args:
        user_email: The email address of the user.
    """
    print(f"[TOOL EXECUTION] Simulating password reset for: {user_email}")
    # In a real app, this would call Graph API
    temp_password = "Temp" + datetime.now().strftime("%H%M%S") + "!"
    return json.dumps({
        "status": "success", 
        "message": f"Password reset simulated. Temporary password generated: {temp_password}"
    })

def check_ticket_status(ticket_id: str) -> str:
    """
    Checks the status of an existing ITSM ticket.
    
    Args:
        ticket_id: The ID of the ticket (e.g., INC12345).
    """
    print(f"[TOOL EXECUTION] Checking ticket status: {ticket_id}")
    return json.dumps({
        "ticket_id": ticket_id,
        "status": "In Progress",
        "assigned_to": "Tier 2 Support",
        "last_update": "Technician is investigating logs."
    })

def log_audit_event(action: str, status: str, details: str) -> str:
    """
    Logs an event to the internal audit system.
    Must be called at the end of every transaction.
    
    Args:
        action: The action performed (e.g., "PASSWORD_RESET").
        status: Outcome (SUCCESS, FAILURE, CANCELLED).
        details: Brief summary of the event.
    """
    print(f"[AUDIT LOG] {action} | {status} | {details}")
    return json.dumps({"audit_id": "LOG-" + datetime.now().strftime("%Y%m%d-%H%M%S")})

# List of tools to provide to the Vertex AI Agent
defined_tools = [verify_identity, simulate_password_reset, check_ticket_status, log_audit_event]
