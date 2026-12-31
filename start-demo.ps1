# Launch the local demo on loopback without changing .env or resetting demo data.
$ErrorActionPreference = 'Stop'
$backend = Join-Path $PSScriptRoot 'backend'
$frontend = Join-Path $PSScriptRoot 'frontend'
$python = Join-Path $backend 'venv\Scripts\python.exe'
$node = (Get-Command node.exe).Source
$vite = Join-Path $frontend 'node_modules\vite\bin\vite.js'
if (!(Test-Path -LiteralPath $python) -or !(Test-Path -LiteralPath $vite)) {
    throw 'Install the backend and frontend dependencies first.'
}

foreach ($port in 8000, 5173) {
    if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port -contains $port) {
        throw "Port $port is already in use. Check the running app before starting another copy."
    }
}

function Start-DemoService {
    param($Directory, $Executable, $Arguments, $Settings)
    $previous = @{}
    try {
        foreach ($key in $Settings.Keys) {
            $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
            [Environment]::SetEnvironmentVariable($key, $Settings[$key], 'Process')
        }
        Start-Process -FilePath $Executable -WorkingDirectory $Directory -ArgumentList $Arguments -WindowStyle Hidden -PassThru
    } finally {
        foreach ($key in $previous.Keys) {
            [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process')
        }
    }
}

$api = Start-DemoService $backend $python '-B -m uvicorn app.main:app --host 127.0.0.1 --port 8000' @{
    APP_ENV = 'development'
    MONGODB_URL = 'mongodb://127.0.0.1:27017'
    MONGODB_DB_NAME = 'todolist_demo'
    SECRET_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
    SMTP_EMAIL = 'your_email@gmail.com'
    SMTP_PASSWORD = 'your_gmail_app_password'
    FRONTEND_URL = 'http://127.0.0.1:5173'
}
$web = Start-DemoService $frontend $node 'node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort' @{
    VITE_API_URL = 'http://127.0.0.1:8000'
    VITE_DEV_DEMO_ENABLED = 'false'
}
Write-Output "Demo: http://127.0.0.1:5173/ (web PID $($web.Id), backend launcher PID $($api.Id))"
