#!/bin/sh
set -eu
umask 077
CDPATH='' cd -- "$(dirname -- "$0")"
exec sh ./start-producer.sh --port 8770 "$@"
