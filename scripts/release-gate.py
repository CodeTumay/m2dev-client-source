"""Allow a production command to run for an exact, successfully checked Git commit."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess


def output(*args):
    return subprocess.check_output(args,text=True,timeout=45).strip()


def file_hash(path):
    with path.open('rb') as stream:
        digest=sha256()
        for chunk in iter(lambda:stream.read(1024*1024),b''):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',required=True)
    parser.add_argument('--branch',required=True)
    parser.add_argument('--receipt',required=True,type=Path)
    parser.add_argument('command',nargs=argparse.REMAINDER)
    args=parser.parse_args()
    matching={'CodeTumay/m2dev-client-source':'mt2009-launcher',
              'CodeTumay/metin2-origins-server':'main','CodeTumay/metin2-origins-web':'main'}
    if matching.get(args.repo)!=args.branch:
        parser.error('The specified repository or production branch is not recognized.')
    receipt=json.loads(args.receipt.read_text(encoding='utf8'))
    commit=receipt['commit']
    if not re.fullmatch('[0-9a-f]{40}',commit):
        parser.error('A full Git commit hash is required.')
    if output('git','rev-parse','HEAD')!=commit or output('git','status','--porcelain'):
        parser.error('The release checkout must be clean and at the tested commit.')
    ref=f'repos/{args.repo}/git/ref/heads/{args.branch}'
    if json.loads(output('gh','api',ref))['object']['sha']!=commit:
        parser.error('The tested commit is no longer the head of the production branch.')
    endpoint=f'repos/{args.repo}/actions/workflows/origins-verify.yml/runs'
    query=f'{endpoint}?branch={args.branch}&event=push&head_sha={commit}&per_page=20'
    runs=json.loads(output('gh','api',query))['workflow_runs']
    if not runs or runs[0]['head_sha']!=commit or runs[0]['conclusion']!='success':
        parser.error('The latest Release verification run for this exact commit must succeed.')
    smoke=receipt.get('smoke')
    if not isinstance(smoke,str) or not smoke.strip():
        parser.error('Record what passed in the live test or staging smoke test.')
    artifacts=receipt.get('artifacts')
    if not isinstance(artifacts,dict) or not artifacts:
        parser.error('Record a SHA-256 hash for every file that will be deployed.')
    for artifact,digest in artifacts.items():
        if not re.fullmatch('[0-9a-f]{64}',digest) or file_hash(Path(artifact))!=digest:
            parser.error(f'The tested file has changed: {artifact}')
    print(f'Verified {args.repo} {commit}, CI run {runs[0]["id"]}, {len(artifacts)} artifact(s).',flush=True)
    if args.command:
        command=args.command[1:] if args.command[0]=='--' else args.command
        if command:
            subprocess.run(command,check=True)


if __name__=='__main__':
    main()
