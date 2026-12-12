#!/usr/bin/env python3
"""Archive and remove explicitly named branches from a trusted audit report."""
import argparse
import json
import subprocess as sp
import sys
import uuid

from audit import busy_names, git, github, refs


def require(ok, reason):
    if not ok:
        sys.exit(reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', help='JSON produced by audit.py')
    parser.add_argument('scope',choices=['local','remote'])
    parser.add_argument('names',nargs='+',help='Exact branch names in the selected scope')
    parser.add_argument('--reviewed',action='store_true',help='Include individually reviewed non-ancestor tips')
    parser.add_argument('--apply',action='store_true',help='Actually archive and delete')
    args = parser.parse_args()
    with open(args.report) as f:
        report = json.load(f)
    base, remote = report['base'], report['remote']
    require(report['repository']==git('rev-parse','--path-format=absolute','--git-common-dir')[0],
            'Report belongs to another repository')
    local = refs('refs/heads/')
    targets = set(args.names)
    selected = {r['name']:r for r in report['branches'] if r['scope']==args.scope and r['name'] in targets}
    require(targets == selected.keys(), 'Missing names or wrong scope')
    require(not remote.startswith('-'), 'Invalid remote')
    for name,row in selected.items():
        git('check-ref-format','refs/heads/'+name)
        require(not row['protected'] and name != base, 'Protected at audit: '+name)
        require(row['status']=='merged' or (args.reviewed and row['status'] in
                ('patch match','snapshot match','no net change','review')), 'Review required: '+name)
        git('cat-file','-e',row['tip']+'^{commit}')
    if report['live']:
        require(git('remote','get-url',remote)==[report['endpoint']], 'Remote URL changed')
        heads, default, protected = github(remote)
        require(not targets.intersection(protected), 'Default branch or open PR')
        require(heads.get(base)==report['oid'], 'Remote base changed')
        if args.scope=='remote':
            require(git('remote','get-url','--push','--all',remote)==git('remote','get-url','--all',remote)
                    and len(git('remote','get-url','--all',remote))==1, 'Separate or multiple push URLs')
            mirror = sp.run(['git','config','--bool','--get',f'remote.{remote}.mirror'],capture_output=True)
            require(mirror.returncode==1 or mirror.stdout.strip()==b'false', 'Mirror remote')
    else:
        require(args.scope=='local' and not git('remote'), 'Use a live --github report for connected repositories')
        require(local.get(base)==report['oid'], 'Local base changed')
    current = local if args.scope=='local' else heads
    require(not targets.intersection(busy_names()), 'Branch in a worktree')
    for name,row in selected.items():
        require(current.get(name)==row['tip'], 'Tip changed: '+name)
        print(args.scope,name,row['tip'],row['status'],flush=True)
    if not args.apply:
        print('Dry run')
        return
    prefix = 'refs/archive/branch-cleanup/'+uuid.uuid4().hex+'/'+args.scope+'/'
    tips = {b:r['tip'] for b,r in selected.items()}
    commands = [f'create {prefix}{b} {h}' for b,h in tips.items()]
    if args.scope=='local':
        for b,h in tips.items():
            require(sp.run(['git','symbolic-ref','-q','refs/heads/'+b]).returncode==1, 'Symbolic branch')
            commands.append(f'delete refs/heads/{b} {h}')
        if not report['live']:
            commands.append(f"verify refs/heads/{base} {report['oid']}")
    require(not targets.intersection(busy_names()),'Worktree changed')
    sp.run(['git','update-ref','--no-deref','--stdin'],input='\n'.join(commands)+'\n',text=True,check=True)
    print('Local recovery prefix',prefix,flush=True)
    require(refs(prefix)==tips,'Archive mismatch')
    if args.scope=='remote':
        git('push','--atomic','--no-follow-tags','--recurse-submodules=no',
            *[f'--force-with-lease=refs/heads/{b}:{h}' for b,h in tips.items()],
            remote,*[':refs/heads/'+b for b in tips])
        after,_,_ = github(remote)
    else:
        after = refs('refs/heads/')
    require(not targets.intersection(after),'Some target refs still exist')
    changed = {b for b in current.keys() | after.keys() if b not in targets and current.get(b)!=after.get(b)}
    require(not changed,'Other branches changed concurrently: '+repr(changed))
    print('Verified',len(tips),'removed,',len(after),'remaining')


if __name__ == '__main__':
    main()
