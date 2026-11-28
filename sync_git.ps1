param(
    [string]$message = "Update project files and experiments"
)

Write-Host "Syncing repository to GitHub..." -ForegroundColor Cyan
git add .
$status = git status --porcelain
if ($status) {
    git commit -m $message
    git push origin main
    Write-Host "Changes successfully pushed to GitHub!" -ForegroundColor Green
} else {
    Write-Host "Working tree is clean. No changes to commit." -ForegroundColor Yellow
}
