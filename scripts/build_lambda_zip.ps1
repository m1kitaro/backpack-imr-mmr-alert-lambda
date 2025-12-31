Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Build a Lambda deployment zip for Python 3.12 on Amazon Linux using the SAM build image.
# Output: function.zip (repo root)
#
# Requirements:
# - Docker Desktop running

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$ZipOut = "function.zip"
$PackageDir = Join-Path $Root "package"

Write-Host "[*] Cleaning build artifacts..."
if (Test-Path $PackageDir) { Remove-Item -Recurse -Force $PackageDir }
if (Test-Path (Join-Path $Root $ZipOut)) { Remove-Item -Force (Join-Path $Root $ZipOut) }
New-Item -ItemType Directory -Path $PackageDir | Out-Null

Write-Host "[*] Installing dependencies in Amazon Linux container..."
docker run --rm -v "${Root}:/var/task" public.ecr.aws/sam/build-python3.12:latest `
  bash -lc "pip install -r requirements.txt -t package"

Write-Host "[*] Copying project code..."
Copy-Item -Recurse -Force (Join-Path $Root "backpack_lending") $PackageDir
Copy-Item -Force (Join-Path $Root "lambda_function.py") $PackageDir

Write-Host "[*] Creating zip (contents of package/, not the folder itself)..."
if (Test-Path (Join-Path $Root $ZipOut)) { Remove-Item -Force (Join-Path $Root $ZipOut) }
Compress-Archive -Path (Join-Path $PackageDir "*") -DestinationPath (Join-Path $Root $ZipOut) -Force

Write-Host "[+] Done: $ZipOut"
Write-Host "    - Ensure Lambda runtime = Python 3.12"
Write-Host "    - Ensure Lambda architecture = x86_64"
Write-Host "    - Handler must be: lambda_function.lambda_handler"



