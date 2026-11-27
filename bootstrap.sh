#!/bin/sh
set -eu
AI_KIT_ROOT="$(cd "$(dirname "$0")" && pwd)"
exec "$AI_KIT_ROOT/scripts/ai-kit" doctor "$@"
