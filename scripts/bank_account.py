"""Trusted operator provisioning; run on a controlled terminal, never expose as a web service."""
import getpass
import re
from sqlalchemy import select, update
from apps.api.app import config, audit, totp
from apps.api.app.database import init_db, SessionLocal, User, SessionRow
from apps.api.app.permissions import ROLES
from apps.api.app.security import check_password_policy, encrypt, hash_password


def provision(username, role, password, secret, code, *, rotate=False):
    if not config.banking_enabled():
        raise ValueError('Banking or production profile required.')
    if not re.fullmatch(r'[a-z][a-z0-9._-]{2,39}', username) or username.endswith('.demo') or username == 'admin':
        raise ValueError('Use a personal username (e.g. prenom.nom), never admin or .demo.')
    if role not in ROLES or not config.professional_role(role):
        raise ValueError('Invalid professional role.')
    check_password_policy(password)
    step = totp.match_step(secret, code)
    if step is None:
        raise ValueError('Invalid authenticator code. No account changed.')
    with SessionLocal() as db:
        record = db.scalar(select(User).where(User.username == username).with_for_update())
        if rotate:
            if not record or record.is_demo or record.role != role:
                raise ValueError('Rotation requires an existing personal account and its unchanged role.')
        elif record:
            raise ValueError('Account exists; use approved rotation workflow.')
        if not rotate:
            record = User(username=username, role=role, is_demo=False, active=True)
            db.add(record)
        record.password_hash = hash_password(password)
        record.totp_secret_enc = encrypt(secret)
        record.totp_enabled = True
        record.totp_last_step = step
        record.recovery_hashes = ''  # recovery requires verified operator workflow, not a fallback login
        record.failed_attempts = 0
        record.locked_until = ''
        db.flush()
        db.execute(update(SessionRow).where(SessionRow.user_id == record.id).values(revoked=True))
        audit.record(db, 'trusted-operator', 'operator', 'bank.account.rotate' if rotate else 'bank.account.create', f'user:{record.id}:{role}', 'success', '')


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rotate', action='store_true')
    args = parser.parse_args()
    if not config.banking_enabled():
        raise SystemExit('Set SENTINEL_ENV=banking or production.')
    if config.PRODUCTION and (len(config.SECRET_KEY) < 32 or config.SECRET_KEY.startswith('REPLACE_') or not config.DATABASE_URL.startswith('postgresql')):
        raise SystemExit('Valid PostgreSQL configuration and private key required.')
    init_db()
    print('PRIVATE TERMINAL ONLY. Confirm employee identity and approval before provisioning.')
    username = input('Personal username (prenom.nom): ').strip()
    with SessionLocal() as db:
        has_admin = db.scalar(select(User.id).where(User.role == 'administrator', User.active.is_(True), User.is_demo.is_(False), User.totp_enabled.is_(True)))
    if not has_admin and not args.rotate:
        role = 'administrator'
        print('First account: administrator (no fraud decisions).')
    else:
        roles = [r for r in ROLES if config.professional_role(r)]
        for i, r in enumerate(roles, 1): print(f'{i}. {r}')
        choice = input('Role: ').strip()
        role = roles[int(choice)-1] if choice.isdigit() and 1 <= int(choice) <= len(roles) else choice
    password = getpass.getpass('Personal password (16+ characters, uppercase and digit): ')
    if password != getpass.getpass('Confirm password: '): raise SystemExit('Passwords differ.')
    try: check_password_policy(password)
    except Exception as exc: raise SystemExit(getattr(exc,'detail','Invalid password'))
    secret = totp.new_secret()
    print('In your authenticator app, add a time-based account SENTINEL AI / '+username)
    print('Private Base32 setup key (do not share, log or screenshot): '+secret)
    code = getpass.getpass('Current six-digit code from your authenticator: ')
    try: provision(username, role, password, secret, code, rotate=args.rotate)
    except Exception as exc: raise SystemExit(getattr(exc,'detail',str(exc)))
    print('Account provisioned. Wait for a NEW code before login. Close this private terminal.')

if __name__ == '__main__': main()
