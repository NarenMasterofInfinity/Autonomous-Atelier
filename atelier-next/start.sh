#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if ! command -v npm >/dev/null && [[ -s "$HOME/.nvm/nvm.sh" ]]; then
  source "$HOME/.nvm/nvm.sh"
  nvm use 22
fi
npm start
