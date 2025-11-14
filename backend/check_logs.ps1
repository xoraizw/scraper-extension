# Log Verification Script for Twitter/X Scraper
# Run this AFTER starting a scrape to verify logging is working

Write-Host "`n=== TWITTER/X SCRAPER LOG CHECKER ===" -ForegroundColor Cyan
Write-Host ""

# Check if log file exists
$logFile = "logs\scraper.log"

if (Test-Path $logFile) {
    Write-Host "✓ Log file found!" -ForegroundColor Green
    Write-Host "  Location: $(Resolve-Path $logFile)" -ForegroundColor Gray
    Write-Host ""
    
    # Get file size
    $size = (Get-Item $logFile).Length
    $sizeKB = [math]::Round($size / 1KB, 2)
    Write-Host "  File size: $sizeKB KB" -ForegroundColor Gray
    
    # Get line count
    $lineCount = (Get-Content $logFile | Measure-Object -Line).Lines
    Write-Host "  Total lines: $lineCount" -ForegroundColor Gray
    Write-Host ""
    
    # Check for key events
    Write-Host "=== KEY EVENTS ===" -ForegroundColor Yellow
    
    $content = Get-Content $logFile
    
    # Check for file logging enabled message
    $logEnabled = $content | Select-String "File logging enabled"
    if ($logEnabled) {
        Write-Host "✓ File logging initialized" -ForegroundColor Green
    }
    
    # Check for API calls
    $apiCalls = $content | Select-String "API Call:"
    if ($apiCalls) {
        Write-Host "✓ API calls detected: $($apiCalls.Count)" -ForegroundColor Green
        
        # Show unique endpoints
        $endpoints = $apiCalls | ForEach-Object { 
            if ($_ -match "API Call: (.+)$") { $matches[1] }
        } | Sort-Object -Unique
        
        Write-Host "`n  Endpoints called:" -ForegroundColor Gray
        foreach ($endpoint in $endpoints) {
            Write-Host "    - $endpoint" -ForegroundColor Gray
        }
    } else {
        Write-Host "⚠ No API calls detected yet" -ForegroundColor Yellow
    }
    
    # Check for tweets extracted
    $tweetsExtracted = $content | Select-String "Extracted .* tweets"
    if ($tweetsExtracted) {
        Write-Host "`n✓ Tweet extraction working" -ForegroundColor Green
        Write-Host "  Last extraction: $($tweetsExtracted[-1].Line)" -ForegroundColor Gray
    } else {
        Write-Host "`n⚠ No tweets extracted yet" -ForegroundColor Yellow
    }
    
    # Check for errors
    $errors = $content | Select-String "ERROR"
    if ($errors) {
        Write-Host "`n⚠ Errors found: $($errors.Count)" -ForegroundColor Red
        Write-Host "`n  Last 3 errors:" -ForegroundColor Gray
        $errors | Select-Object -Last 3 | ForEach-Object {
            Write-Host "    $($_.Line)" -ForegroundColor Red
        }
    } else {
        Write-Host "`n✓ No errors logged" -ForegroundColor Green
    }
    
    # Show last 15 lines
    Write-Host "`n=== LAST 15 LOG LINES ===" -ForegroundColor Yellow
    Get-Content $logFile -Tail 15 | ForEach-Object {
        if ($_ -match "ERROR") {
            Write-Host $_ -ForegroundColor Red
        } elseif ($_ -match "WARNING") {
            Write-Host $_ -ForegroundColor Yellow
        } elseif ($_ -match "API Call:") {
            Write-Host $_ -ForegroundColor Cyan
        } elseif ($_ -match "Extracted.*tweets") {
            Write-Host $_ -ForegroundColor Green
        } else {
            Write-Host $_
        }
    }
    
    Write-Host "`n=== QUICK COMMANDS ===" -ForegroundColor Cyan
    Write-Host "  Watch logs live:     Get-Content $logFile -Wait -Tail 50"
    Write-Host "  Show all API calls:  Select-String -Path $logFile -Pattern 'API Call:'"
    Write-Host "  Show all errors:     Select-String -Path $logFile -Pattern 'ERROR'"
    Write-Host "  Show tweet counts:   Select-String -Path $logFile -Pattern 'Extracted.*tweets'"
    Write-Host ""
    
} else {
    Write-Host "ℹ️ Log file not found yet" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "This is normal if you haven't started scraping yet." -ForegroundColor Gray
    Write-Host ""
    Write-Host "The log file will be created automatically when you:" -ForegroundColor Gray
    Write-Host "  1. Click 'Start Scraping' in the Chrome extension" -ForegroundColor Gray
    Write-Host "  2. OR make a request to /api/scrape/start" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Expected location: $(Resolve-Path .\logs\scraper.log -ErrorAction SilentlyContinue -ErrorVariable PathError; if ($PathError) { '.\logs\scraper.log' })" -ForegroundColor Gray
    Write-Host ""
}

Write-Host "=== END ===" -ForegroundColor Cyan
Write-Host ""

