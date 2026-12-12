param([string]$Stack = "cloudguardian-dev", [string]$Region = "ap-south-1", [int]$Hours = 6)
. "$PSScriptRoot\insights.ps1"

$results = @()
function Add-Check($name, $ok, $detail) {
    $script:results += [pscustomobject]@{
        Check  = $name
        Result = $(if ($ok) { "PASS" } else { "FAIL" })
        Detail = $detail
    }
}

$groups = @((aws logs describe-log-groups --log-group-name-prefix "/aws/lambda/$Stack-" --region $Region | ConvertFrom-Json).logGroups.logGroupName)
$incident = "/aws/lambda/$Stack-incident-handler"
$writers  = @("create-product", "update-product", "delete-product") | ForEach-Object { "/aws/lambda/$Stack-$_" }

# 1. Saved queries
$definitions = aws logs describe-query-definitions --query-definition-name-prefix $Stack --region $Region --output json
if ($LASTEXITCODE -ne 0) { throw "Could not list saved CloudWatch queries" }
$defs = @(($definitions | ConvertFrom-Json).queryDefinitions | Where-Object { $_.name -like "$Stack/*" })
$uniqueNames = @($defs | Select-Object -ExpandProperty name -Unique)
Add-Check "Seven saved queries exist" ($defs.Count -eq 7 -and $uniqueNames.Count -eq 7) "$($defs.Count) found, $($uniqueNames.Count) unique"

# 2. No leftover free-text logging in the code
$old = @(Get-ChildItem "$PSScriptRoot\..\src" -Recurse -Filter *.py | Select-String -Pattern "print\(|logger\.exception|logger\.info")
Add-Check "Code logs only through common/logs.py" ($old.Count -eq 0) "$($old.Count) old-style calls"

# 3. Fields are readable by Insights
$r = Invoke-Insights -LogGroups $incident -Query "filter ispresent(event) | stats count() as n" -Hours $Hours -Region $Region
Add-Check "Insights can read the JSON fields" ((Get-Count $r) -gt 0) "$(Get-Count $r) structured lines"

# 4. Each event type has been seen
$expect = @(
    @("incident_recorded",  @($incident)),
    @("incident_duplicate", @($incident)),
    @("invalid_event",      @($incident)),
    @("forbidden",          $writers),
    @("admin_action",       $writers)
)
foreach ($e in $expect) {
    $r = Invoke-Insights -LogGroups $e[1] -Query "filter event = '$($e[0])' | stats count() as n" -Hours $Hours -Region $Region
    Add-Check "Seen in the last $Hours hours: $($e[0])" ((Get-Count $r) -gt 0) "$(Get-Count $r) lines"
}

# 5. Nothing sensitive in any log group
$r = Invoke-Insights -LogGroups $groups -Query "filter @message like /eyJ[A-Za-z0-9_-]{20,}/ or @message like /cloudguardian\.test/ or @message like /Bearer / | stats count() as n" -Hours $Hours -Region $Region
Add-Check "No tokens or test emails in any log" ((Get-Count $r) -eq 0) "$(Get-Count $r) matches"

# 6. Saved to Git
$dirty = git status --porcelain
Add-Check "Everything is committed" ([string]::IsNullOrWhiteSpace($dirty)) $(if ($dirty) { "uncommitted changes" } else { "clean" })

$results | Format-Table -AutoSize -Wrap
if ($results | Where-Object Result -eq "FAIL") { exit 1 }