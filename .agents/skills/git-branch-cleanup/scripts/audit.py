#!/usr/bin/env python3
"""Inspect local branches and cached or live remote heads. No ref changes."""
import argparse
import functools
import json
import os
import re
import subprocess as sp
import sys

os.environ.update(GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1')


def git(*args):
    return sp.check_output(['git', *args], text=True).splitlines()


def refs(prefix):
    return {r[len(prefix):]: h for r, h in
            (line.split() for line in git('for-each-ref', '--format=%(refname) %(objectname)', prefix))}


def busy_names():
    return {line[18:] for line in git('worktree', 'list', '--porcelain')
            if line.startswith('branch refs/heads/')}


def github(remote):
    url, = git('remote', 'get-url', remote)
    m = re.fullmatch(r'(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([\w.-]+/[\w.-]+?)(?:\.git)?/?', url)
    if not m:
        sys.exit('Expected a standard github.com remote URL')
    repo = m[1]
    heads = {}
    default = None
    for line in git('ls-remote', '--symref', remote, 'HEAD', 'refs/heads/*'):
        value, ref = line.split('\t')
        if value.startswith('ref: refs/heads/'):
            default = value[16:]
        elif ref.startswith('refs/heads/'):
            heads[ref[11:]] = value
    if default not in heads:
        sys.exit('Cannot identify remote default branch')
    pages = json.loads(sp.check_output(['gh', 'api', '--hostname', 'github.com', '--paginate',
                                        '--slurp', f'repos/{repo}/pulls?state=open&per_page=100']))
    protected = {default: 'default'}
    for page in pages:
        for pr in page:
            for side in ('head', 'base'):
                protected[pr[side]['ref']] = f"PR #{pr['number']}"
    return heads, default, protected


class History:
    """Read tree objects once. Compare full Git entries including file mode and deletion."""
    def __init__(self, base, limit):
        self.base = base
        self.commits = [line.split() for line in git('log', '--format=%H %T', '-n', str(limit), base)]
        self.proc = sp.Popen(['git', 'cat-file', '--batch'], stdin=sp.PIPE, stdout=sp.PIPE)

    @functools.lru_cache(maxsize=4096)
    def tree(self, oid):
        p = self.proc
        p.stdin.write(oid.encode() + b'\n')
        p.stdin.flush()
        header = p.stdout.readline().split()
        if len(header) != 3 or header[1] != b'tree':
            sys.exit('Missing tree. Fetch complete history first.')
        data = p.stdout.read(int(header[2]) + 1)
        i, entries = 0, {}
        while i < len(data) - 1:
            j = data.index(b'\0', i)
            mode, name = data[i:j].split(b' ', 1)
            i = j + 1 + len(oid) // 2
            entries[name] = mode, data[j+1:i].hex()
        return entries

    def lookup(self, root, path):
        mode = b'40000'
        for name in path.split(b'/'):
            if mode != b'40000':
                return None
            entry = self.tree(root).get(name)
            if not entry:
                return None
            mode, root = entry
        return mode, root

    @functools.lru_cache(None)
    def compare(self, tip):
        bases = sp.run(['git', 'merge-base', '--all', self.base, tip], capture_output=True, text=True)
        if bases.returncode == 1:
            return dict(status='unrelated')
        bases.check_returncode()
        if len(bases.stdout.splitlines()) != 1:
            return dict(status='multiple merge bases')
        fork = bases.stdout.strip()
        if fork == tip:
            return dict(status='merged')
        paths = sp.check_output(['git','diff','--no-renames','--no-ext-diff','--ignore-submodules=none',
                                 '--name-only','-z',fork,tip,'--']).split(b'\0')[:-1]
        if not paths:
            return dict(status='no net change', fork=fork)
        root, = git('rev-parse', tip+'^{tree}')
        expected = {path: self.lookup(root, path) for path in paths}
        missing = None
        for commit, tree in self.commits:
            diff = [p for p in paths if self.lookup(tree, p) != expected[p]]
            if missing is None or len(diff) < len(missing):
                missing, best = diff, commit
            if not missing:
                break
        patches = git('cherry', self.base, tip)
        unmatched = [line[2:] for line in patches if line.startswith('+')]
        merges = git('rev-list','--merges',fork+'..'+tip,'--not',self.base)
        if not missing:
            status = 'snapshot match'
        elif patches and not unmatched and not merges:
            status = 'patch match'
        else:
            status = 'review'
        return dict(status=status, fork=fork, matched=len(paths)-len(missing), total=len(paths),
                    snapshot=best, different=list(map(os.fsdecode, missing)), patches=len(patches),
                    unmatched=unmatched, merges=merges)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--remote', default='origin')
    parser.add_argument('--base', help='Branch name on selected remote or local fallback')
    parser.add_argument('--github', action='store_true', help='Read live GitHub heads and open PRs via gh')
    parser.add_argument('--limit', type=int, default=1000, help='Recent base commits to compare (default 1000)')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--ref', action='append', help='Inspect only these full local refs, including archives')
    args = parser.parse_args()
    if args.limit < 1 or args.remote.startswith('-'):
        parser.error('Use a positive limit and a valid remote')
    if git('rev-parse','--is-shallow-repository') != ['false']:
        sys.exit('Shallow history. Fetch full history before comparing.')
    local = refs('refs/heads/')
    prefix = 'refs/remotes/'+args.remote+'/'
    if args.github:
        remote, default, protected = github(args.remote)
    else:
        remote = refs(prefix)
        remote.pop('HEAD', None)
        sym = sp.run(['git','symbolic-ref','-q',prefix+'HEAD'],capture_output=True,text=True)
        default = sym.stdout.strip()[len(prefix):] or None
        protected = {default:'cached default'} if default else {}
    base = args.base or default
    oid = remote.get(base) or (local.get(base) if not args.github else None)
    if not oid:
        parser.error('Specify --base BRANCH, or check remote HEAD')
    protected[base] = 'base'
    protected.update(dict.fromkeys(busy_names(), 'worktree'))
    targets = [('local', b, h) for b,h in local.items()] + [('remote', b, h) for b,h in remote.items()]
    if args.ref:
        targets = []
        for ref in args.ref:
            git('check-ref-format',ref)
            h, = git('show-ref','--verify','--hash',ref)
            targets.append(('ref',ref,h))
    if sp.call(['git','cat-file','-e',oid+'^{commit}']):
        sys.exit('Base unavailable locally. Fetch the remote and retry.')
    history = History(oid, args.limit)
    results = []
    try:
        for scope,b,h in targets:
            row = dict(scope=scope, name=b, tip=h, protected=protected.get(b))
            if sp.call(['git','cat-file','-e',h+'^{commit}'],stderr=sp.DEVNULL):
                row.update(status='missing locally')
            else:
                row['date'], = git('show','-s','--format=%cs',h)
                row.update(history.compare(h))
            results.append(row)
    finally:
        history.proc.stdin.close()
        history.proc.wait()
    report = dict(repository=git('rev-parse','--path-format=absolute','--git-common-dir')[0],
                  endpoint=git('remote','get-url',args.remote)[0] if args.github else None,
                  base=base, oid=oid, remote=args.remote, live=args.github,
                  snapshots=len(history.commits), branches=results)
    if args.json:
        print(json.dumps(report,indent=2))
    else:
        print(base,oid, len(history.commits),'snapshots', 'live GitHub' if args.github else 'cached refs, PRs unchecked')
        for r in results:
            extra = ''
            if 'total' in r:
                extra = f" {r['matched']}/{r['total']} files at {r['snapshot'][:10]}" if r['matched'] else ' 0 matching files'
                extra += f", {r['patches']-len(r['unmatched'])}/{r['patches']} patches"
                if len(r['different']) <= 4:
                    extra += ' ' + ' '.join(map(repr,r['different']))
            print(r['scope'],r['name'],r['tip'][:10],r.get('date',''),r['protected'] or '-',r['status']+extra)


if __name__ == '__main__':
    main()
