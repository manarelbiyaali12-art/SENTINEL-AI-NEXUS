"""Contrôle d'intégrité du modèle : joblib.load exécute du code, on ne charge donc qu'un fichier dont l'empreinte SHA-256
correspond à celle écrite par notre script d'entraînement. Aucune route ne permet d'envoyer ou de remplacer un modèle."""
import hashlib
import hmac
from pathlib import Path

from ml import config


class ModelIntegrityError(RuntimeError):
    pass


def sidecar(path: Path) -> Path:
    return path.with_name(path.name + ".sha256")


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_digest(path: Path) -> str:
    digest = sha256_of(path)
    sidecar(path).write_text(f"{digest}  {path.name}\n")
    return digest


def verify(path: Path) -> str:
    path = Path(path).resolve()
    if not path.is_relative_to(config.MODEL_PATH.parent.resolve()):
        raise ModelIntegrityError("Le modèle doit se trouver dans le dossier models/.")
    if not sidecar(path).exists():
        raise ModelIntegrityError("Empreinte SHA-256 absente : modèle refusé.")
    expected = sidecar(path).read_text().split()[0]
    actual = sha256_of(path)
    if not hmac.compare_digest(expected, actual):
        raise ModelIntegrityError("Empreinte SHA-256 différente : modèle modifié ou corrompu, chargement refusé.")
    return actual
