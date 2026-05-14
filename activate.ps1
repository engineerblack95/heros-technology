venv\Scripts\activate.bat
function prompt { "($(Split-Path $env:VIRTUAL_ENV -Leaf)) PS " + $(Get-Location) + "> " }
