param([string]$Region = "ap-south-1")

# Pattern file, event file, should it match?
$cases = @(
    @("sg-open-world",     "test-events/sg-open-ssh.json",                        $true),
    @("sg-open-world",     "test-events/sg-create-benign.json",                   $false),
    @("sg-open-world",     "test-events/iam-attach-policy.json",                  $false),
    @("sg-open-world",     "test-events/synthetic/sg-open-ipv6.json",             $true),
    @("sg-open-world",     "test-events/synthetic/sg-open-private.json",          $false),
    @("logging-disabled",  "test-events/cloudtrail-stoplogging-real.json",        $true),
    @("logging-disabled",  "test-events/synthetic/cloudtrail-deletetrail.json",   $true),
    @("logging-disabled",  "test-events/synthetic/cloudtrail-createtrail.json",   $false),
    @("logging-disabled",  "test-events/sg-open-ssh.json",                        $false),
    @("iam-admin-policy",  "test-events/iam-attach-policy.json",                  $false),
    @("iam-admin-policy",  "test-events/synthetic/iam-attach-admin.json",         $true),
    @("iam-admin-policy",  "test-events/sg-open-ssh.json",                        $false)
)

$rows = foreach ($c in $cases) {
    $out = aws events test-event-pattern --event-pattern "file://monitoring/patterns/$($c[0]).json" --event "file://monitoring/$($c[1])" --region $Region 2>&1
    if ($LASTEXITCODE -ne 0) {
        [pscustomobject]@{ Pattern = $c[0]; Event = $c[1]; Expected = $c[2]; Actual = "ERROR"; Result = "FAIL"; Note = ($out | Out-String).Trim() }
        continue
    }
    $actual = [bool](($out | ConvertFrom-Json).Result)
    [pscustomobject]@{
        Pattern  = $c[0]
        Event    = $c[1] -replace "^test-events/", ""
        Expected = $c[2]
        Actual   = $actual
        Result   = $(if ($actual -eq $c[2]) { "PASS" } else { "FAIL" })
        Note     = ""
    }
}
$rows | Format-Table -AutoSize -Wrap
if ($rows | Where-Object Result -eq "FAIL") { exit 1 }
