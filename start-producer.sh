#!/bin/sh
# Headless, loopback-only launcher for StoryStudio A01.
set -eu
umask 077
CDPATH='' cd -- "$(dirname -- "$0")"
if [ -x .venv/bin/python ]; then
    python=.venv/bin/python
else
    python=python3
fi
if ! "$python" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
    printf '%s\n' 'StoryStudio needs Python 3.11+. Check python3 or the project .venv.' >&2
    exit 1
fi
exec "$python" -m producer --no-open "$@"
