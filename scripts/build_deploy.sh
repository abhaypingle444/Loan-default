#!/usr/bin/env bash
# Assemble a clean folder with only what the API needs, so `railway up` never
# uploads the borrower data or other outputs.
#   scripts/build_deploy.sh            -> builds .deploy/
#   railway up .deploy                 -> deploys it
set -euo pipefail
cd "$(dirname "$0")/.."

MODEL=model_output/model.joblib
[ -f "$MODEL" ] || { echo "No $MODEL. Run the model-comparison skill first."; exit 1; }

rm -rf .deploy
mkdir -p .deploy/app/model .deploy/app/static
cp Dockerfile railway.json .deploy/
cp app/main.py app/requirements.txt .deploy/app/
cp app/static/index.html .deploy/app/static/
cp "$MODEL" .deploy/app/model/model.joblib
echo "Built .deploy/:"
find .deploy -type f | sort
