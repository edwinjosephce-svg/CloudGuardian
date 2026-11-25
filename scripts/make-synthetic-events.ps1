$root = Split-Path $PSScriptRoot -Parent
$dir  = Join-Path $root "monitoring\test-events\synthetic"
New-Item -ItemType Directory -Force $dir | Out-Null
$utf8 = New-Object Text.UTF8Encoding $false

function Read-Event($name) {
    Get-Content (Join-Path $root "monitoring\test-events\$name") -Raw | ConvertFrom-Json
}
function Write-Event($ev, $name) {
    [IO.File]::WriteAllText((Join-Path $dir $name), ($ev | ConvertTo-Json -Depth 30), $utf8)
    Write-Host "Wrote $name"
}

# 1. Security group opened to the world over IPv6
$ev = Read-Event "sg-open-ssh.json"
$item = $ev.detail.requestParameters.ipPermissions.items[0]
$item.PSObject.Properties.Remove("ipRanges")
$item | Add-Member -NotePropertyName ipv6Ranges -NotePropertyValue ([pscustomobject]@{ items = @([pscustomobject]@{ cidrIpv6 = "::/0" }) }) -Force -ErrorAction Stop
Write-Event $ev "sg-open-ipv6.json"

# 2. Security group opened only to a private network (should NOT match)
$ev = Read-Event "sg-open-ssh.json"
$ev.detail.requestParameters.ipPermissions.items[0].ipRanges.items[0].cidrIp = "10.0.0.0/8"
Write-Event $ev "sg-open-private.json"

# 3. CloudTrail events: two that should match, one that should not
function New-CloudTrailEvent($name) {
    $e = Read-Event "sg-create-benign.json"
    $e.source = "aws.cloudtrail"
    $e.detail.eventSource = "cloudtrail.amazonaws.com"
    $e.detail.eventName = $name
    $e.detail.requestParameters = [pscustomobject]@{ name = "cloudguardian-trail" }
    $e
}
Write-Event (New-CloudTrailEvent "StopLogging")  "cloudtrail-stoplogging.json"
Write-Event (New-CloudTrailEvent "DeleteTrail")  "cloudtrail-deletetrail.json"
Write-Event (New-CloudTrailEvent "CreateTrail")  "cloudtrail-createtrail.json"

# 4. The IAM event again, but attaching full admin
$raw = Get-Content (Join-Path $root "monitoring\test-events\iam-attach-policy.json") -Raw
$raw = $raw.Replace("arn:aws:iam::aws:policy/ReadOnlyAccess", "arn:aws:iam::aws:policy/AdministratorAccess")
if ($raw -notmatch "AdministratorAccess") { Write-Host "WARNING: could not find the policy name to replace" }
[IO.File]::WriteAllText((Join-Path $dir "iam-attach-admin.json"), $raw, $utf8)
Write-Host "Wrote iam-attach-admin.json"
