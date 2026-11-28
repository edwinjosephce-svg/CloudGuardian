param(
    [string]$Stack = "cloudguardian-dev",
    [string]$Region = "ap-south-1",
    [string]$AdminUser = "edwiniam"
)

$outputs = aws cloudformation describe-stacks --stack-name $Stack --region $Region --query "Stacks[0].Outputs" | ConvertFrom-Json
function Get-Out($key) { ($outputs | Where-Object OutputKey -eq $key).OutputValue }
$apiId    = ((Get-Out "ApiUrl") -split '[/.]')[2]
$poolId   = Get-Out "UserPoolId"
$clientId = Get-Out "UserPoolClientId"

$results = @()
function Add-Check($name, $ok, $detail) {
    $script:results += [pscustomobject]@{
        Control = $name
        Result  = $(if ($ok) { "PASS" } else { "FAIL" })
        Detail  = $detail
    }
}

# --- API Gateway: which routes need login ---
$resources = (aws apigateway get-resources --rest-api-id $apiId --region $Region | ConvertFrom-Json).items
$routes = @(
    @("/health", "GET", "NONE"),
    @("/products", "GET", "COGNITO_USER_POOLS"),
    @("/products", "POST", "COGNITO_USER_POOLS"),
    @("/products/{productId}", "GET", "COGNITO_USER_POOLS"),
    @("/products/{productId}", "PATCH", "COGNITO_USER_POOLS"),
    @("/products/{productId}", "DELETE", "COGNITO_USER_POOLS")
)
foreach ($r in $routes) {
    $res = $resources | Where-Object { $_.path -eq $r[0] }
    $type = aws apigateway get-method --rest-api-id $apiId --resource-id $res.id --http-method $r[1] --region $Region --query authorizationType --output text
    Add-Check "Route $($r[1]) $($r[0]) uses $($r[2])" ($type -eq $r[2]) $type
}

# --- API Gateway: throttling ---
$stage = aws apigateway get-stage --rest-api-id $apiId --stage-name Prod --region $Region | ConvertFrom-Json
$ms = $stage.methodSettings.'*/*'
Add-Check "API throttle is 10 per second, burst 20" (($ms.throttlingRateLimit -eq 10) -and ($ms.throttlingBurstLimit -eq 20)) "$($ms.throttlingRateLimit) / $($ms.throttlingBurstLimit)"

# --- Cognito ---
$pool = (aws cognito-idp describe-user-pool --user-pool-id $poolId --region $Region | ConvertFrom-Json).UserPool
Add-Check "Cognito: only admins can create users" ($pool.AdminCreateUserConfig.AllowAdminCreateUserOnly -eq $true) $pool.AdminCreateUserConfig.AllowAdminCreateUserOnly
Add-Check "Cognito: password minimum length is 12 or more" ($pool.Policies.PasswordPolicy.MinimumLength -ge 12) $pool.Policies.PasswordPolicy.MinimumLength
$groups = @((aws cognito-idp list-groups --user-pool-id $poolId --region $Region | ConvertFrom-Json).Groups.GroupName)
Add-Check "Cognito: groups admin and user exist" (($groups -contains "admin") -and ($groups -contains "user")) ($groups -join ",")
$client = (aws cognito-idp describe-user-pool-client --user-pool-id $poolId --client-id $clientId --region $Region | ConvertFrom-Json).UserPoolClient
Add-Check "Cognito: app client has no secret" (-not $client.ClientSecret) "no secret stored"

# --- Lambda: who may invoke each API function ---
foreach ($fn in "create-product", "get-product", "list-products", "update-product", "delete-product") {
    $pol = aws lambda get-policy --function-name "$Stack-$fn" --region $Region --query Policy --output text | ConvertFrom-Json
    $principals = @($pol.Statement | ForEach-Object { $_.Principal.Service })
    $bad = @($principals | Where-Object { $_ -ne "apigateway.amazonaws.com" })
    Add-Check "Only API Gateway may invoke $fn" (($principals.Count -gt 0) -and ($bad.Count -eq 0)) ($principals -join ",")
}

# --- Template: no broad policy grants ---
$python = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) { $python = "python" }
if (Get-Command $python -ErrorAction SilentlyContinue) {
    $templatePolicy = & $python (Join-Path $PSScriptRoot "check-template-policies.py") (Join-Path $PSScriptRoot "..\template.yaml")
    Add-Check "template.yaml policy grants avoid broad wildcards" ($LASTEXITCODE -eq 0) ($templatePolicy -join "; ")
} else {
    Add-Check "template.yaml policy grants avoid broad wildcards" $false "Python executable is unavailable"
}

# --- Account hygiene ---
$acct = aws sts get-caller-identity --query Account --output text
$budgets = @((aws budgets describe-budgets --account-id $acct --region us-east-1 | ConvertFrom-Json).Budgets)
Add-Check "At least one budget exists" ($budgets.Count -ge 1) "$($budgets.Count) budget(s)"
$sum = (aws iam get-account-summary | ConvertFrom-Json).SummaryMap
Add-Check "Root account has MFA" ($sum.AccountMFAEnabled -eq 1) $sum.AccountMFAEnabled
Add-Check "Root account has no access keys" ($sum.AccountAccessKeysPresent -eq 0) $sum.AccountAccessKeysPresent
$mfa = aws iam list-mfa-devices --user-name $AdminUser --query "length(MFADevices)" --output text
Add-Check "Admin IAM user has MFA" ([int]$mfa -ge 1) "$mfa device(s)"

$results | Format-Table -AutoSize -Wrap
if ($results | Where-Object Result -eq "FAIL") { exit 1 }
