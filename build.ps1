$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python -m PyInstaller --noconfirm --onefile --windowed --name MapToDWG --collect-all tkinterdnd2 app.py
if ($LASTEXITCODE) { throw 'MapToDWG build failed' }
python -m PyInstaller --noconfirm --onefile --windowed --name AMapToDWG --collect-all tkinterdnd2 --collect-all rapidocr --collect-all onnxruntime gaode_app.py
if ($LASTEXITCODE) { throw 'AMapToDWG build failed' }
