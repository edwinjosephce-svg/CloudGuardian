$global:ApiUrl = (aws cloudformation describe-stacks --stack-name cloudguardian-dev --region ap-south-1 --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text).Trim()

function Invoke-Api {
    param(
        [string]$Method,
        [string]$Path,
        [string]$Token,
        $Body
    )
    $params = @{ Method = $Method; Uri = "$($global:ApiUrl)$Path"; UseBasicParsing = $true; Headers = @{} }
    if ($Token) { $params.Headers["Authorization"] = $Token }
    if ($null -ne $Body) {
        $params.Body = ($Body | ConvertTo-Json -Compress)
        $params.ContentType = "application/json"
    }
    try {
        $r = Invoke-WebRequest @params
        $status = [int]$r.StatusCode
        $text = $r.Content
    } catch {
        $status = [int]$_.Exception.Response.StatusCode
        $text = $_.ErrorDetails.Message
        if (-not $text) {
            try {
                $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
                $text = $reader.ReadToEnd()
            } catch { $text = "" }
        }
    }
    try { $parsed = $text | ConvertFrom-Json } catch { $parsed = $text }
    [pscustomobject]@{ Status = $status; Body = $parsed }
}