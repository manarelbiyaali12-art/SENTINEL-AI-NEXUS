"""Prepare fresh production configuration locally, with generated secrets. No deployment or network request."""
import argparse, getpass, os, re, secrets
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def valid_domain(value):
    return len(value)<=253 and '.' in value and all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',part) for part in value.split('.')) and not value.endswith(('.invalid','.localhost','.example','.test','.local'))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--domain');args=parser.parse_args()
    target=ROOT/'.env.production'
    if target.exists():raise SystemExit('Configuration already exists; no overwrite.')
    domain=(args.domain or input('Public hostname controlled by you: ')).strip().lower()
    if not valid_domain(domain):raise SystemExit('Expected a real DNS hostname, without scheme, path or port.')
    db=secrets.token_urlsafe(36);key=secrets.token_urlsafe(48)
    values={'SENTINEL_DOMAIN':domain,'POSTGRES_PASSWORD':db,'DATABASE_URL':f'postgresql+psycopg://sentinel:{db}@db:5432/sentinel','SENTINEL_SECRET_KEY':key}
    with os.fdopen(os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',encoding='utf-8') as f:
        for k,v in values.items():f.write(f'{k}={v}\n')
    print('Private .env.production created. Do not share or commit. Windows: restrict file ACL to the operator. Create a named administrator using scripts.bank_account. Deployment not started.')
if __name__=='__main__':main()
