def simulate_update_check(device_type: str, os_version: str) -> str:
    """Simulate checking for available updates."""
    return (
        "SIMULATION: Would check for updates on "
        f"{device_type} running {os_version}."
    )


def simulate_update_install(device_type: str, os_version: str) -> str:
    """Simulate installing updates."""
    return (
        "SIMULATION: Would install available updates on "
        f"{device_type} running {os_version}."
    )


def simulate_update_ticket_close(ticket_id: str) -> str:
    """Simulate closing an update support ticket."""
    return f"SIMULATION: Would close update ticket_id={ticket_id} after verification."
