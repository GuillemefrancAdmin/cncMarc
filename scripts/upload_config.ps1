# Upload config.yaml to the FluidNC board over WiFi, then restart it over serial.
# Usage (from the cncMarc folder):  .\scripts\upload_config.ps1
param(
    [string]$BoardIp = "192.168.69.73",
    [string]$ConfigFile = "$PSScriptRoot\..\config.yaml"
)

Write-Host "Uploading $ConfigFile to http://$BoardIp/files ..."
curl.exe -s -m 30 -F "path=/" -F "myfile[]=@$ConfigFile;filename=config.yaml" "http://$BoardIp/files"
Write-Host ""
Write-Host "Restarting board (reads boot log for errors)..."
python "$PSScriptRoot\serial_console.py" '$Bye'
