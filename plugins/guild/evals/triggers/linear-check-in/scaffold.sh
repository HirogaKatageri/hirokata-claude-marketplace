#!/bin/bash
# Scaffold of a trigger case on a Linear board. It writes ONE file into the scratch working
# directory of the eval: .guild/config.yaml with backend: linear and team ENG.
# No .guild/guild.db, no credentials, never the repository's own config.
set -euo pipefail
mkdir -p .guild
cat > .guild/config.yaml <<'YAML'
backend: linear
linear:
  team: ENG
YAML
