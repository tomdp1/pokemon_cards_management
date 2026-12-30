#!/bin/zsh
# Finder starts .command files outside the project directory.
cd "${0:A:h}" || exit 1
url='http://127.0.0.1:5055/'

sealed_ready() {
  curl --noproxy '*' --silent --fail --max-time 1 "$url" |
    grep -q 'data-page="stock"'
}

open_catalogue() {
  open "${url}#stock" || print "Open ${url}#stock in your browser."
}

if sealed_ready; then
  print "Sealed is already running."
  open_catalogue
  exit 0
fi

export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ ! -x .venv/bin/python ]]; then
  if ! command -v uv >/dev/null || ! uv sync --frozen; then
    print "Could not prepare Sealed. Install uv and run this file again."
    exit 1
  fi
fi

print "Starting Sealed at ${url}#stock"
print "Keep this window open while using Sealed. Press Control-C to stop."
(
  for attempt in {1..60}; do
    if sealed_ready; then
      open_catalogue
      exit 0
    fi
    sleep 0.25
  done
  print "Sealed did not respond within 15 seconds. Check the server messages above."
) &
exec .venv/bin/python main.py
