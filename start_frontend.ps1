# Start the React frontend dev server
# Open a SECOND PowerShell window and run this:

Write-Host "Starting Indian Bank RFP AI Frontend..." -ForegroundColor Cyan
Write-Host "Frontend will be available at: http://localhost:5173" -ForegroundColor Green
Write-Host ""

Set-Location (Join-Path $PSScriptRoot "frontend")
npm run dev
