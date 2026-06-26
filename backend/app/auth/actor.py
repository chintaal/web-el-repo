"""
Actor — the resolved identity extracted from a verified JWT.

Fields are derived exclusively from the JWT payload; nothing is loaded from the
database at this stage (that happens in `identity.resolve_learner`).
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Actor:
    """Immutable identity snapshot derived from a Supabase JWT.

    Attributes:
        supabase_auth_id: The ``sub`` claim — Supabase's stable UUID for this user.
                          This is the universal cross-service identity key.
        email:            The user's email address from the JWT.
        role:             Supabase role claim: ``"authenticated"`` | ``"service_role"``.
        is_admin:         True when ``app_metadata.role == "admin"`` in the JWT.
                          Admin status is set via the Supabase Dashboard and is NOT
                          stored in the application database (doing so would allow
                          privilege escalation via a DB write).
    """
    supabase_auth_id: str
    email: str
    role: str
    is_admin: bool
