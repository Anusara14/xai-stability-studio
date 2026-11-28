param(
  [ValidatePattern('^https://[a-z0-9-]+\.trycloudflare\.com$')]
  [string]$Origin,
  [ValidatePattern('^[a-z0-9-]+$')]
  [string]$Project = 'xai-stability-studio'
)
$ErrorActionPreference = 'Stop'
$stage = Join-Path ([IO.Path]::GetTempPath()) ("xai-pages-" + [guid]::NewGuid())
$assets = Join-Path $stage 'public'
New-Item -ItemType Directory -Path $assets -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'pages/_worker.js'), (Join-Path $PSScriptRoot '../docs/usability/sample_patients.csv') -Destination $assets
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'pages/session.html') -Destination (Join-Path $assets 'guide.txt')
$config = @{
  name = $Project
  pages_build_output_dir = './public'
  compatibility_date = '2026-11-01'
  vars = @{ SESSION_ORIGIN = [string]$Origin; SESSION_END = [string][DateTimeOffset]::UtcNow.AddHours(6).ToUnixTimeMilliseconds() }
}
$configPath = Join-Path $stage 'wrangler.json'
[IO.File]::WriteAllText($configPath, ($config | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
Push-Location $stage
try {
  rtk proxy npx.cmd --yes wrangler@4 pages deploy public --project-name $Project --branch main --commit-dirty=true
  if ($LASTEXITCODE -ne 0) { throw 'Cloudflare Pages deployment failed.' }
} finally { Pop-Location }
