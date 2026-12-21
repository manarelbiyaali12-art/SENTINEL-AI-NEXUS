"""Matrice des permissions (RBAC). Appliquée côté serveur, jamais seulement dans l'interface.

Séparation des tâches : l'administrateur gère les comptes mais ne rend pas de décision
sur les alertes ; l'auditeur lit tout, ne modifie rien.
"""
ROLES = ("viewer", "fraud_analyst", "senior_analyst", "risk_manager", "auditor", "administrator",
         "security_officer", "ml_engineer", "student", "demo_guest")

READ = {"model:read", "data:read", "alerts:read"}
ANALYST = READ | {"predict", "alerts:create", "alerts:work_own"}
SENIOR = ANALYST | {"alerts:assign", "alerts:work_any", "alerts:export"}
MANAGER = SENIOR | {"audit:read", "monitoring:read", "demo:reset"}
AUDITOR = READ | {"audit:read", "security:read", "alerts:export", "monitoring:read"}
ADMIN = READ | {"alerts:generate", "users:manage", "sessions:revoke", "security:read", "audit:read", "monitoring:read", "demo:reset"}

# Rôles ajoutés en 4.0, sans élévation : aucun ne reçoit users:manage ni la décision sur les alertes.
SECURITY_OFFICER = READ | {"security:read", "audit:read", "monitoring:read", "sessions:revoke"}
ML_ENGINEER = READ | {"predict", "monitoring:read"}
STUDENT = {"model:read", "data:read"}          # rôle historique lecture modèle/données : aucun accès aux dossiers d'alertes
DEMO_GUEST = {"model:read", "data:read", "alerts:read"}  # lecture seule, comptes de démonstration uniquement

PERMISSIONS: dict[str, set[str]] = {
    "viewer": READ, "fraud_analyst": ANALYST, "senior_analyst": SENIOR,
    "risk_manager": MANAGER, "auditor": AUDITOR, "administrator": ADMIN,
    "security_officer": SECURITY_OFFICER, "ml_engineer": ML_ENGINEER, "student": STUDENT, "demo_guest": DEMO_GUEST,
}
# Rôles qu'on peut obtenir sans mot de passe en mode démonstration local.
DEMO_ROLES = set(ROLES) - {"administrator"}


def can(role: str, permission: str) -> bool:
    return permission in PERMISSIONS.get(role, set())
