function Invoke-Cg {
    param([string]$Name, [hashtable]$Event)
    $file = Join-Path $env:TEMP "cg-event.json"
    $out  = Join-Path $env:TEMP "cg-out.json"
    $json = $Event | ConvertTo-Json -Compress -Depth 5
    Set-Content -Path $file -Value $json -Encoding ascii
    aws lambda invoke --function-name "cloudguardian-dev-$Name" --payload "fileb://$file" $out --region ap-south-1 | Out-Null
    $result = Get-Content $out -Raw | ConvertFrom-Json
    if ($result.statusCode) {
        Write-Host "Status: $($result.statusCode)"
        $result.body | ConvertFrom-Json
    } else {
        $result
    }
}