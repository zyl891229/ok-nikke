import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def check(ref):
    base = git('rev-parse', '--verify', f'{ref}^{{commit}}')
    expected = set(git('ls-tree', '-r', '--name-only', base, '--', 'src/tasks').splitlines())
    if not expected:
        raise SystemExit('对照提交中没有 src/tasks')
    actual = {path.relative_to(ROOT).as_posix() for path in (ROOT / 'src/tasks').rglob('*.py')}
    changed = set(git('diff', '--name-only', base, '--', 'src/tasks').splitlines())
    differences = sorted(changed | (actual - expected))
    print(f'{base}  src/tasks  {len(expected)} 个文件，{len(differences)} 个差异')
    for path in differences:
        print(path)
    return int(bool(differences))


if __name__ == '__main__':
    sys.exit(check(sys.argv[1] if len(sys.argv) > 1 else git('merge-base', 'HEAD', 'origin/main')))
