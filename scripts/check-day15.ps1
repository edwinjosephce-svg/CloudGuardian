param([string]$Region = "ap-south-1")

$results = @()
function Add-Check($name, $ok, $detail) {
    $script:results += [pscustomobject]@{
        Check  = $name
        Result = $(if ($ok) { "PASS" } else { "FAIL" })
        Detail = $detail
    }
}

# 1. The three saved events exist, parse, and are the right events
$expect = @(
    @("sg-open-ssh.json",       "AuthorizeSecurityGroupIngress", "aws.ec2"),
    @("sg-create-benign.json",  "CreateSecurityGroup",           "aws.ec2"),
    @("iam-attach-policy.json", "AttachUserPolicy",              "aws.iam")
)
foreach ($x in $expect) {
    $path = "monitoring\test-events\$($x[0])"
    if (-not (Test-Path $path)) { Add-Check "$($x[0]) is saved" $false "file missing"; continue }
    try { $j = Get-Content $path -Raw | ConvertFrom-Json } catch { Add-Check "$($x[0]) is valid JSON" $false "cannot parse"; continue }
    $ok = ($j.detail.eventName -eq $x[1]) -and ($j.source -eq $x[2]) -and ($j."detail-type" -eq "AWS API Call via CloudTrail")
    Add-Check "$($x[0]) is the right event" $ok "$($j.detail.eventName) / $($j.source)"
}

# 2. The open-to-the-internet range is really inside the SSH event
if (Test-Path "monitoring\test-events\sg-open-ssh.json") {
    $text = Get-Content "monitoring\test-events\sg-open-ssh.json" -Raw
    Add-Check "sg-open-ssh.json contains 0.0.0.0/0" ($text -match '0\.0\.0\.0/0') "cidrIp found"
}

# 3. Redaction: nothing personal in the saved files
$files = @(Get-ChildItem monitoring\test-events\*.json -ErrorAction SilentlyContinue)
if ($files.Count -gt 0) {
    $digits = @($files | Select-String -Pattern '\d{12}' -AllMatches | ForEach-Object { $_.Matches.Value } | Sort-Object -Unique)
    Add-Check "Only the fake account number appears" (($digits.Count -eq 0) -or (($digits.Count -eq 1) -and ($digits[0] -eq "111122223333"))) ($digits -join ",")
    $keys = @($files | Select-String -Pattern 'AKIA|ASIA' | Where-Object { $_.Line -notmatch 'AKIAEXAMPLE' })
    Add-Check "No real access key IDs" ($keys.Count -eq 0) "$($keys.Count) found"
    $ips = @($files | Select-String -Pattern '"sourceIPAddress"' | Where-Object { $_.Line -notmatch '203\.0\.113\.10' })
    Add-Check "No real IP addresses" ($ips.Count -eq 0) "$($ips.Count) found"
    $names = @($files | Select-String -Pattern 'edwiniam')
    Add-Check "No real IAM user name" ($names.Count -eq 0) "$($names.Count) found"
}

# 4. Test resources were deleted
$sgLeft = aws ec2 describe-security-groups --region $Region --filters Name=group-name,Values=cg-day15-test --query "SecurityGroups[].GroupId" --output text
Add-Check "Test security group is deleted" ([string]::IsNullOrWhiteSpace($sgLeft)) "$sgLeft"
$userLeft = aws iam list-users --query "Users[?UserName=='cg-day15-test-user'].UserName" --output text
Add-Check "Test IAM user is deleted" ([string]::IsNullOrWhiteSpace($userLeft)) "$userLeft"

# 5. Notes and ledger
Add-Check "monitoring\detections.md exists" (Test-Path monitoring\detections.md) ""
$ledger = @(Select-String -Path cost-analysis.md -Pattern "Day 15" -ErrorAction SilentlyContinue)
Add-Check "Cost ledger has a Day 15 line" ($ledger.Count -ge 1) ""

# 6. Saved to Git
$dirty = git status --porcelain
Add-Check "Everything is committed" ([string]::IsNullOrWhiteSpace($dirty)) $(if ($dirty) { "uncommitted changes" } else { "clean" })
$ahead = git rev-list --count '@{u}..HEAD' 2>$null
Add-Check "Everything is pushed" ($ahead -eq "0") $(if ($ahead) { "$ahead commit(s) not pushed" } else { "no upstream set" })

$results | Format-Table -AutoSize -Wrap
if ($results | Where-Object Result -eq "FAIL") { exit 1 }