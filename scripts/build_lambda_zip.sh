#!/usr/bin/env bash
set -euo pipefail

# Build a Lambda deployment zip for Python 3.12 on Amazon Linux using the SAM build image.
# This avoids native extension issues like: No module named '_cffi_backend'
#
# Output: function.zip (at repo root)
#
# Requirements:
# - Docker
# - zip (available in Git Bash on Windows typically)

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ZIP_OUT="${1:-function.zip}"

echo "[*] Cleaning build artifacts..."
rm -rf package "$ZIP_OUT"
mkdir -p package

echo "[*] Installing dependencies in Amazon Linux container..."
docker run --rm -v "$ROOT_DIR":/var/task public.ecr.aws/sam/build-python3.12:latest \
  bash -lc "pip install -r requirements.txt -t package"

echo "[*] Copying project code..."
cp -r backpack_lending lambda_function.py package/

echo "[*] Creating zip (must be CONTENTS of package/, not the folder itself)..."
(cd package && zip -r "../$ZIP_OUT" .)

echo "[+] Done: $ZIP_OUT"
echo "    - Ensure Lambda runtime = Python 3.12"
echo "    - Ensure Lambda architecture = x86_64"
echo "    - Handler must be: lambda_function.lambda_handler"



