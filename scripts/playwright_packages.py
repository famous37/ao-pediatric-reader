"""Extract only package-name tokens from the pinned Playwright dry run."""
import re
import sys
from pathlib import Path


def packages(plan: str) -> list[str]:
    marker = 'apt-get install -y --no-install-recommends '
    if plan.count(marker) != 1:
        raise ValueError('Unrecognized Playwright apt-get install plan')
    tail = plan.split(marker, 1)[1].strip()
    if tail.endswith(('"', "'")):
        tail = tail[:-1]
    names = tail.split()
    if not names or any(not re.fullmatch(r'[a-z0-9][a-z0-9.+-]+', name) for name in names):
        raise ValueError('Invalid Debian package name in Playwright plan')
    if not {'libgtk-3-0t64', 'libgtk-4-1', 'xvfb', 'libicu74'} <= set(names):
        raise ValueError('Expected Ubuntu 24.04 Firefox and WebKit dependencies')
    return sorted(set(names))


if __name__ == '__main__':
    print(*packages(Path(sys.argv[1]).read_text(encoding='utf-8')), sep='\n')
