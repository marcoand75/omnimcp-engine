# Rigenera site/assets/stats.js dai dati reali del repository.
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    $srcFiles = (Get-ChildItem -Path "src/omnimcp" -Filter "*.py" -Recurse).Count
    $testFiles = (Get-ChildItem -Path "tests" -Filter "*.py" -Recurse).Count
    $locSrc = 0
    Get-ChildItem -Path "src/omnimcp" -Filter "*.py" -Recurse | ForEach-Object {
        $locSrc += (Get-Content $_.FullName).Count
    }
    $locTests = 0
    Get-ChildItem -Path "tests" -Filter "*.py" -Recurse | ForEach-Object {
        $locTests += (Get-Content $_.FullName).Count
    }
    $testCases = (Select-String -Path "tests/*.py" -Pattern "^(async )?def test_").Count

    $content = @"
// Generato da tools/site_update.ps1 - non modificare a mano.
window.SITE_STATS = {
  operations: 9,
  transports: 2,
  srcFiles: $srcFiles,
  testFiles: $testFiles,
  testCases: $testCases,
  locSrc: $locSrc,
  locTests: $locTests
};
"@
    Set-Content -Path "site/assets/stats.js" -Value $content -Encoding UTF8
    Write-Host "Aggiornato site/assets/stats.js ($srcFiles src files, $testCases tests, $locSrc LOC)"
} finally {
    Pop-Location
}
