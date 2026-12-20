param(
    [string]$ServerHost = "",
    [string]$ServerUser = "ubuntu",
    [string]$KeyPath = "$env:USERPROFILE\.ssh\id_ed25519_lidigest"
)

$ErrorActionPreference = "Stop"
$proj = Split-Path -Parent $PSScriptRoot
Set-Location $proj

$localCfgPath = Join-Path $PSScriptRoot "server.local.json"
if (-not $ServerHost -and (Test-Path $localCfgPath)) {
    $cfg = Get-Content $localCfgPath -Raw | ConvertFrom-Json
    $ServerHost = $cfg.host
    if ($cfg.user) { $ServerUser = $cfg.user }
}
if (-not $ServerHost) {
    throw "请在 deploy/server.local.json 中配置 host，或通过 -ServerHost 参数传入服务器 IP。"
}

Write-Host "[1/3] 打包最新代码（保留服务器数据库与配置）..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -c "
import zipfile
from pathlib import Path
zip_path = Path('dist/lidigest-server.zip')
zip_path.parent.mkdir(exist_ok=True)
include_files = [
    'app.py','config.py','database.py','fetchers.py','pdf_utils.py',
    'pipeline.py','translator.py','daily_job.py','requirements-server.txt','README.md','deploy/deploy_ubuntu.sh'
]
with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
    for f in include_files:
        p = Path(f)
        if p.exists(): zf.write(p, f)
    for d in ['summarizers', 'static']:
        for p in Path(d).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                zf.write(p, p.as_posix())
print('Packed:', zip_path.stat().st_size, 'bytes')
"

Write-Host "[2/3] 上传到云服务器 $ServerUser@$ServerHost ..." -ForegroundColor Cyan
scp -i $KeyPath -o StrictHostKeyChecking=accept-new "$proj\dist\lidigest-server.zip" "${ServerUser}@${ServerHost}:/tmp/lidigest-server.zip"

Write-Host "[3/3] 解压并平滑热重启 lidigest 服务..." -ForegroundColor Cyan
ssh -i $KeyPath -o StrictHostKeyChecking=accept-new "${ServerUser}@${ServerHost}" "unzip -o /tmp/lidigest-server.zip -d /opt/lidigest >/dev/null && sudo systemctl restart lidigest && sleep 1 && sudo systemctl is-active lidigest"

Write-Host "热更新完成！访问 http://${ServerHost}:8765 即刻生效。" -ForegroundColor Green
