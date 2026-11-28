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
    $r = $null
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 2
        $r = aws logs get-query-results --query-id $id --region $Region | ConvertFrom-Json
        if ($r.status -in "Complete", "Failed", "Cancelled", "Timeout") { break }
    }
    return $r
}

function Get-Count($result) {
    $row = @($result.results)[0]
    if (-not $row) { return 0 }
    return [int](($row | Where-Object field -eq "n").value)
}