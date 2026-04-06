param(
    [string]$ServerName = "openclaw-kvm-operator",
    [string]$WorkspaceRoot = ""
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $WorkspaceRoot) {
    $WorkspaceRoot = $repoRoot
}
$openclawCmd = (Get-Command openclaw.cmd -ErrorAction SilentlyContinue).Source
if (-not $openclawCmd) {
    $openclawCmd = (Get-Command openclaw -ErrorAction Stop).Source
}

$definition = @{
    command = "python"
    args = @("-m", "openclaw_kvm_operator.mcp_server")
    cwd = $repoRoot
    env = @{
        PIKVM_WORKSPACE_ROOT = $WorkspaceRoot
    }
}

$json = $definition | ConvertTo-Json -Compress -Depth 8
$tempJson = Join-Path ([System.IO.Path]::GetTempPath()) ("openclaw-kvm-operator-" + [System.Guid]::NewGuid().ToString() + ".json")
Set-Content -Path $tempJson -Value $json -Encoding UTF8

try {
    python -X utf8 -c "import pathlib, subprocess; value=pathlib.Path(r'$tempJson').read_text(encoding='utf-8'); subprocess.run([r'$openclawCmd','mcp','set',r'$ServerName',value], check=True)"
    & $openclawCmd mcp show $ServerName --json
}
finally {
    Remove-Item -Path $tempJson -Force -ErrorAction SilentlyContinue
}
