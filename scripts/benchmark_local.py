"""Offline local regression check. Use a fresh SQLite database, never the user database."""
import concurrent.futures
import os
from pathlib import Path
import secrets
import socket
import statistics
import subprocess
import sys
import tempfile
import time

import httpx


def benchmark(client, csrf):
    headers = {"X-CSRF-Token": csrf}
    source = Path('examples/REJEU_100_TRANSACTIONS.csv').read_bytes()
    batch = client.post('/api/v1/predict/batch', headers=headers,
                        files={'file': ('sample.csv', source, 'text/csv')})
    batch.raise_for_status()
    assert batch.json()['alerts'] == 4

    def request(i):
        start = time.perf_counter()
        if i % 5 == 0:
            response = client.post('/api/v1/behavior/events/93/score', headers=headers,
                                   json={'amount': 1000+i})
        elif i % 5 == 1:
            response = client.get('/api/v1/behavior/overview')
        elif i % 5 == 2:
            response = client.get('/api/v1/behavior/events', params={'mode':'all','offset':i})
        elif i % 5 == 3:
            response = client.get(f'/api/v1/behavior/events/{1+i}')
        else:
            response = client.get('/api/v1/ready')
        return response.status_code, (time.perf_counter()-start)*1000

    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(request, range(200)))
    duration = time.perf_counter()-start
    times = sorted(t for code, t in rows)
    ok = sum(code == 200 for code, _ in rows)
    print(dict(requests=len(rows), threads=8, ok=ok,
               median_ms=round(statistics.median(times), 2), p95_ms=round(times[189], 2),
               elapsed=round(duration, 2), rps=round(200/duration, 2)))
    assert ok == len(rows)


def run_isolated(folder):
    os.environ.update(SENTINEL_ENV='banking', DATABASE_URL='sqlite:///'+folder+'/test.db',
                      SENTINEL_SECRET_KEY=secrets.token_urlsafe(48))
    from apps.api.app.database import init_db, engine
    from apps.api.app import totp
    from scripts.bank_account import provision

    init_db()
    password = secrets.token_urlsafe(30)+'Z1'
    for name, role in [('local.manager','administrator'),('local.verify','fraud_analyst')]:
        secret = totp.new_secret()
        code = totp.primitive(secret).generate(int(time.time())-30).decode()
        provision(name, role, password, secret, code)
    engine.dispose()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    process = subprocess.Popen([sys.executable,'-B','-m','uvicorn','apps.api.app.main:app',
                                '--host','127.0.0.1','--port',str(port),'--log-level','warning'])
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=15) as client:
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError('Server failed to start')
                try:
                    if client.get('/api/v1/ready').json().get('behavioral_ready'):
                        break
                except httpx.TransportError:
                    pass
                time.sleep(.5)
            else:
                raise TimeoutError('Service unavailable')
            code = totp.primitive(secret).generate(int(time.time())).decode()
            login = client.post('/api/v1/auth/login',json={
                'username':name, 'password':password, 'totp':code})
            login.raise_for_status()
            benchmark(client, login.json()['csrf'])
    finally:
        process.terminate()
        process.wait(timeout=15)




def main():
    # Let the process that opened the SQLite handles exit before Windows cleanup.
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([
            sys.executable, '-B', '-c',
            'import sys; from scripts.benchmark_local import run_isolated; run_isolated(sys.argv[1])',
            folder
        ], check=True)


if __name__ == '__main__':
    main()
