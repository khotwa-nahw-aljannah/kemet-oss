# بناء نسخة ويندوز بملف واحد. محتاج Python 3.11+ و pip.
$ErrorActionPreference = "Stop"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --onefile --windowed --name KemetDesktop `
  --add-data "..\kemet_ext;kemet_ext" `
  app.py
Write-Host "الملف جاهز: dist\KemetDesktop.exe"
