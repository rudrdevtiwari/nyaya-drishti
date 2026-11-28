param(
    [string]$message = "Update project files and experiments"
)

Set-Location $PSScriptRoot
Write-Host "Syncing repository to GitHub from $PSScriptRoot..." -ForegroundColor Cyan
git add .
$status = git status --porcelain
if ($status) {
    git commit -m $message
    git push origin main
    Write-Host "Changes successfully pushed to GitHub!" -ForegroundColor Green
} else {
    Write-Host "Working tree is clean. No changes to commit." -ForegroundColor Yellow
}
