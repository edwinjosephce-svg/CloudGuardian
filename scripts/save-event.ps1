param(
    [string]$Region,
    [string]$EventName,
    [string]$OutFile,
    [string]$UserName = "edwiniam"
)

$e = aws cloudtrail lookup-events --region $Region --lookup-attributes AttributeKey=EventName,AttributeValue=$EventName --max-results 1 | ConvertFrom-Json
if (-not $e.Events) { Write-Host "Not found yet: $EventName in $Region"; exit 1 }

# Remove anything personal before the event is saved.
$raw = $e.Events[0].CloudTrailEvent
$raw = $raw -replace [regex]::Escape($UserName), 'admin-user'
$raw = $raw -replace '\d{12}', '111122223333'
$raw = $raw -replace '"sourceIPAddress":"[^"]*"', '"sourceIPAddress":"203.0.113.10"'
$raw = $raw -replace '"accessKeyId":"[^"]*"', '"accessKeyId":"AKIAEXAMPLE"'
$raw = $raw -replace '"principalId":"[^"]*"', '"principalId":"AIDAEXAMPLE"'
$record = $raw | ConvertFrom-Json

# Wrap it the way EventBridge delivers it to a Lambda.
$envelope = [ordered]@{
    version       = "0"
    id            = $record.eventID
    "detail-type" = "AWS API Call via CloudTrail"
    source        = "aws." + ($record.eventSource -replace '\.amazonaws\.com$', '')
    account       = "111122223333"
    time          = $record.eventTime
    region        = $record.awsRegion
    resources     = @()
    detail        = $record
}
$text = $envelope | ConvertTo-Json -Depth 30
[IO.File]::WriteAllText((Join-Path $PWD.Path $OutFile), $text, (New-Object Text.UTF8Encoding $false))
Write-Host "Saved $OutFile"