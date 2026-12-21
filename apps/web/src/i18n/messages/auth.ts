import type { Catalog } from "../index";

const catalog: Catalog = {
  fr: {
    "auth.title": "Connexion", "auth.subtitle": "Accédez au centre de surveillance. Chaque action est journalisée.",
    "auth.username": "Identifiant", "auth.password": "Mot de passe", "auth.totp": "Code à 6 chiffres (MFA)",
    "auth.submit": "Se connecter", "auth.submitting": "Connexion…",
    "auth.demo.title": "Accès démonstration (local)", "auth.demo.hint": "Comptes isolés à privilèges limités, sans mot de passe. Désactivés en production.",
    "auth.demo.as": "Entrer comme {role}", "auth.back": "Retour à l'accueil",
    "auth.err.invalid": "Identifiants invalides.", "auth.err.locked": "Compte verrouillé temporairement après des échecs répétés.",
    "auth.err.rate": "Trop de tentatives. Patientez quelques minutes.", "auth.err.mfa": "Code MFA requis ou invalide.",
    "auth.expired": "Votre session a expiré. Reconnectez-vous.",
  },
  en: {
    "auth.title": "Sign in", "auth.subtitle": "Access the monitoring center. Every action is logged.",
    "auth.username": "Username", "auth.password": "Password", "auth.totp": "6-digit code (MFA)",
    "auth.submit": "Sign in", "auth.submitting": "Signing in…",
    "auth.demo.title": "Demonstration access (local)", "auth.demo.hint": "Isolated accounts with limited privileges, no password. Disabled in production.",
    "auth.demo.as": "Enter as {role}", "auth.back": "Back to home",
    "auth.err.invalid": "Invalid credentials.", "auth.err.locked": "Account temporarily locked after repeated failures.",
    "auth.err.rate": "Too many attempts. Please wait a few minutes.", "auth.err.mfa": "MFA code required or invalid.",
    "auth.expired": "Your session has expired. Please sign in again.",
  },
  es: {
    "auth.title": "Iniciar sesión", "auth.subtitle": "Acceda al centro de supervisión. Cada acción queda registrada.",
    "auth.username": "Usuario", "auth.password": "Contraseña", "auth.totp": "Código de 6 dígitos (MFA)",
    "auth.submit": "Iniciar sesión", "auth.submitting": "Conectando…",
    "auth.demo.title": "Acceso de demostración (local)", "auth.demo.hint": "Cuentas aisladas con privilegios limitados, sin contraseña. Desactivadas en producción.",
    "auth.demo.as": "Entrar como {role}", "auth.back": "Volver al inicio",
    "auth.err.invalid": "Credenciales no válidas.", "auth.err.locked": "Cuenta bloqueada temporalmente tras varios fallos.",
    "auth.err.rate": "Demasiados intentos. Espere unos minutos.", "auth.err.mfa": "Código MFA obligatorio o no válido.",
    "auth.expired": "Su sesión ha caducado. Vuelva a iniciar sesión.",
  },
};
export default catalog;
