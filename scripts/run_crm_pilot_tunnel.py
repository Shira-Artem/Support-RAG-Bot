"""Keep the existing isolated CRM Mini App tunnel alive for local manual tests.

Publishes a verified URL for new cards; old free-domain links cannot be renewed.
No bot token, message, payment, staff call, or polling process is handled here.
"""
import argparse
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import time
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--crm-root', type=Path, required=True)
    parser.add_argument('--crm-env-file', type=Path)
    parser.add_argument('--url-file', type=Path)
    args = parser.parse_args()
    root = args.crm_root.resolve()
    from dotenv import dotenv_values
    values = dotenv_values(args.crm_env_file or root / '.local/crm.env')
    if values.get('MYSQL_HOST') != '127.0.0.1' or values.get('MYSQL_DB') != 'crm_rag_demo':
        raise SystemExit('Only the isolated CRM pilot is permitted')
    target = args.url_file or root / '.local/webapp-url.txt'
    while True:
        process = subprocess.Popen([
            'ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=no',
            '-o', 'UserKnownHostsFile=NUL', '-o', 'ServerAliveInterval=15',
            '-o', 'ServerAliveCountMax=3', '-o', 'ExitOnForwardFailure=yes',
            '-R', '80:127.0.0.1:8092', 'nokey@localhost.run', '--', '--output', 'json',
        ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding='utf8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        lines = queue.Queue()
        def read(stream):
            for line in stream:
                lines.put(line)
        threading.Thread(target=read, args=(process.stdout,), daemon=True).start()
        candidate = None
        last_probe = 0
        failures = 0
        try:
            while process.poll() is None:
                try:
                    line = lines.get(timeout=1)
                    found = re.search(r'https://[a-z0-9]+\.app\.lhr\.life', line)
                    if found:
                        candidate = found.group(0)
                        last_probe = 0
                except queue.Empty:
                    pass
                if candidate and time.monotonic() - last_probe >= 15:
                    last_probe = time.monotonic()
                    try:
                        with urlopen(candidate + '/healthz', timeout=10) as response:
                            health = json.load(response)
                        if health.get('status') != 'ok':
                            raise ValueError('not healthy')
                        if not target.exists() or target.read_text(encoding='utf8').strip() != candidate:
                            with urlopen(candidate + '/support', timeout=10) as response:
                                if b'id="composer"' not in response.read():
                                    raise ValueError('Mini App unavailable')
                            temporary = target.with_suffix('.tmp')
                            temporary.write_text(candidate, encoding='utf8')
                            os.replace(temporary, target)
                            print(json.dumps({'event': 'verified_url', 'url': candidate}), flush=True)
                        failures = 0
                    except Exception as exc:
                        failures += 1
                        print(json.dumps({'event': 'probe_failed', 'type': type(exc).__name__}), flush=True)
                        if failures >= 3:
                            process.terminate()
            print(json.dumps({'event': 'reconnecting', 'exit_code': process.returncode}), flush=True)
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)
        time.sleep(5)


if __name__ == '__main__':
    main()
