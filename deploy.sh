#!/bin/sh
# Rebuild the LARP Technologies Lab site and publish it to Vercel.
# Deletes the temporary Vercel token file afterwards so no credential is left lying in the folder.
set -eu
cd "$(dirname "$0")"
uv run lab site
cd site
trap 'rm -f .env.local' EXIT
vercel link --yes --project larp-technologies-lab >/dev/null 2>&1
vercel deploy --prod --yes 2>&1 | grep -o "Production URL: [^\"]*" || { echo "deploy failed"; exit 1; }
