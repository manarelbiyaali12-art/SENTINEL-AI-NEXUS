"""Single local launcher; no public bind; readiness before browser opening."""
import argparse, os, socket, subprocess, sys, time, urllib.request, json, webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--banking',action='store_true');ap.add_argument('--https',action='store_true');args=ap.parse_args()

    os.chdir(ROOT);os.environ['SENTINEL_ENV']='banking'
    os.environ['DATABASE_URL']='sqlite:///'+str(ROOT/'sentinel_banking.db')
    print('Banking workstation: named accounts and MFA required. Loopback only.',flush=True)
    # Windows and Linux: exclusive lock by atomic create; stale locks handled by operator.
    lock=ROOT/'.workstation-launch.lock'
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError: raise SystemExit('Launcher already running (or stale lock after crash). Close previous launcher; remove the lock only after checking its process is stopped.')
    os.write(fd,str(os.getpid()).encode());os.close(fd)
    child=None
    try:
        from apps.api.app.database import init_db,SessionLocal,User
        from apps.api.app import config
        from sqlalchemy import select
        init_db()
        with SessionLocal() as db:
            admins = db.scalars(select(User).where(
                User.active.is_(True), User.is_demo.is_(False),
                User.role == 'administrator', User.totp_enabled.is_(True)
            ))
            exists = any(config.professional_username(u.username) and u.totp_secret_enc for u in admins)
        if not exists:
            subprocess.run([sys.executable, '-m', 'scripts.bank_account'], check=True)
        port=None
        tls_args,context=[],None
        if args.https:
            from scripts.local_tls import local_tls
            tls_args,context=local_tls()
        for candidate in (range(8443,8453) if args.https else range(8000,8100)):
            with socket.socket() as sock:
                try: sock.bind(('127.0.0.1',candidate));port=candidate;break
                except OSError:continue
        if port is None:raise RuntimeError('No free local port')
        url=('https' if args.https else 'http')+f'://127.0.0.1:{port}';print('Starting',url,flush=True)
        child=subprocess.Popen([sys.executable,'-m','uvicorn','apps.api.app.main:app','--host','127.0.0.1','--port',str(port),*tls_args])
        for _ in range(300):
            if child.poll() is not None:raise RuntimeError('Uvicorn exited. See logs above.')
            try:
                with urllib.request.urlopen(url+'/api/v1/ready',timeout=1,context=context) as r:
                    if json.load(r).get('status')=='ready':break
            except Exception:time.sleep(.5)
        else:raise RuntimeError('Server did not become ready.')
        print('READY:',url+'/login',flush=True);webbrowser.open(url+'/login');code=child.wait()
        if code: raise RuntimeError(f"Uvicorn exited ({code}).")
    except KeyboardInterrupt:print('Stopping...')
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=10)
            except subprocess.TimeoutExpired:child.kill();child.wait()
        lock.unlink(missing_ok=True)
if __name__=='__main__':main()
