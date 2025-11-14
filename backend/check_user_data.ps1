# Quick script to check if username/display_name are being extracted

Write-Host "`n=== USER DATA EXTRACTION CHECK ===" -ForegroundColor Cyan
Write-Host ""

# Check for debug file
if (Test-Path "debug_tweet_structure.json") {
    Write-Host "✓ Found debug_tweet_structure.json" -ForegroundColor Green
    Write-Host ""
    
    $content = Get-Content "debug_tweet_structure.json" -Raw | ConvertFrom-Json
    
    # Check different possible locations for user data
    Write-Host "Checking user data locations..." -ForegroundColor Yellow
    Write-Host ""
    
    # Path 1: core.user_results.result.legacy
    if ($content.core.user_results.result.legacy) {
        $legacy = $content.core.user_results.result.legacy
        Write-Host "Found at: core.user_results.result.legacy" -ForegroundColor Green
        Write-Host "  Username: $($legacy.screen_name)" -ForegroundColor White
        Write-Host "  Display Name: $($legacy.name)" -ForegroundColor White
    }
    # Path 2: user_results.result.legacy
    elseif ($content.user_results.result.legacy) {
        $legacy = $content.user_results.result.legacy
        Write-Host "Found at: user_results.result.legacy" -ForegroundColor Green
        Write-Host "  Username: $($legacy.screen_name)" -ForegroundColor White
        Write-Host "  Display Name: $($legacy.name)" -ForegroundColor White
    }
    # Path 3: author.legacy
    elseif ($content.author.legacy) {
        $legacy = $content.author.legacy
        Write-Host "Found at: author.legacy" -ForegroundColor Green
        Write-Host "  Username: $($legacy.screen_name)" -ForegroundColor White
        Write-Host "  Display Name: $($legacy.name)" -ForegroundColor White
    }
    # Path 4: legacy.user
    elseif ($content.legacy.user) {
        $user = $content.legacy.user
        Write-Host "Found at: legacy.user" -ForegroundColor Green
        Write-Host "  Username: $($user.screen_name)" -ForegroundColor White
        Write-Host "  Display Name: $($user.name)" -ForegroundColor White
    }
    else {
        Write-Host "Could not find user data in known locations!" -ForegroundColor Red
        Write-Host ""
        Write-Host "Top-level keys in tweet:" -ForegroundColor Yellow
        $content.PSObject.Properties.Name | ForEach-Object { Write-Host "  - $_" }
        
        if ($content.core) {
            Write-Host "`nKeys in 'core':" -ForegroundColor Yellow
            $content.core.PSObject.Properties.Name | ForEach-Object { Write-Host "  - $_" }
        }
    }
    
    Write-Host ""
    Write-Host "To see full structure, open: debug_tweet_structure.json" -ForegroundColor Gray
    
} else {
    Write-Host "✗ debug_tweet_structure.json not found" -ForegroundColor Red
    Write-Host ""
    Write-Host "Please run a scraping session first." -ForegroundColor Yellow
    Write-Host "The file will be created automatically on the first tweet." -ForegroundColor Gray
}

Write-Host "`n" + ("="*50) + "`n"

