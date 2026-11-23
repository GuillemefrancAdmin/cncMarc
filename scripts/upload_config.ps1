# Upload config.yaml to the FluidNC board over WiFi, copy it to the SD card backup,
# then restart the board over serial.
# Usage (from the cncMarc folder):  .\scripts\upload_config.ps1
param(
    [string]$BoardIp = "192.168.69.73",
    [string]$ConfigFile = "$PSScriptRoot\..\config.yaml"
)

Write-Host "Uploading $ConfigFile to the board's flash (http://$BoardIp/files) ..."
curl.exe -s -m 30 -F "path=/" -F "myfile[]=@$ConfigFile;filename=config.yaml" "http://$BoardIp/files" | Out-Null

# Keep the SD card backup in sync (see CLAUDE.md / README_RESTORE.txt on the card).
Write-Host "Copying it to the SD card backup (/cncMarc_backup/board_flash/config.yaml) ..."
curl.exe -s -m 20 "http://$BoardIp/upload?action=createdir&path=/&filename=cncMarc_backup" | Out-Null
curl.exe -s -m 20 "http://$BoardIp/upload?action=createdir&path=/cncMarc_backup/&filename=board_flash" | Out-Null
$code = curl.exe -s -m 30 -o NUL -w "%{http_code}" --form-string "path=/cncMarc_backup/board_flash/" -F "myfile[]=@$ConfigFile;filename=/cncMarc_backup/board_flash/config.yaml" "http://$BoardIp/upload"
if ($code -ne "200") { Write-Warning "SD backup copy failed (HTTP $code). Is the SD card in the board?" }

Write-Host ""
Write-Host "Restarting board (reads boot log for errors)..."
python "$PSScriptRoot\serial_console.py" '$Bye'
