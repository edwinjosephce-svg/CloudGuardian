function Invoke-Insights {
    param(
        [string[]]$LogGroups,
        [string]$Query,
        [int]$Hours = 6,
        [string]$Region = "ap-south-1"
    )
    $end   = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $start = $end - ($Hours * 3600)
    $id = aws logs start-query --log-group-names $LogGroups --start-time $start --end-time $end --query-string $Query --region $Region --query queryId --output text
    if ($LASTEXITCODE -ne 0 -or -not $id) { throw "Could not start the Logs Insights query" }

    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 2
        $result = aws logs get-query-results --query-id $id --region $Region --output json | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0) { throw "Could not get results for Logs Insights query $id" }
        if ($result.status -eq "Complete") { return $result }
        if ($result.status -in "Failed", "Cancelled", "Timeout", "Unknown") {
            throw "Logs Insights query $id ended with status $($result.status)"
        }
    }
    throw "Logs Insights query $id did not complete within the polling window"
}

function Get-Count($result) {
    $row = @($result.results)[0]
    if (-not $row) { return 0 }
    return [int](($row | Where-Object field -eq "n").value)
}