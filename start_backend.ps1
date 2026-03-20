# Start the FastAPI backend server
# Run from the project root with the venv activated:
#   .\venv\Scripts\Activate.ps1
#   .\start_backend.ps1

Write-Host "Starting Indian Bank RFP AI Backend..." -ForegroundColor Cyan
Write-Host "API will be available at: http://localhost:8000" -ForegroundColor Green
Write-Host "API docs (Swagger) at:   http://localhost:8000/docs" -ForegroundColor Green
Write-Host ""

Set-Location $PSScriptRoot
uvicorn backend.api:app --reload --port 8000 --host 0.0.0.0
