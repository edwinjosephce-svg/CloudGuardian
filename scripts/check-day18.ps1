param([string]$Stack = "cloudguardian-dev", [string]$Region = "ap-south-1")

$ErrorActionPreference = "Stop"
$results = @()

function Add-Check($name, $ok, $detail) {
    $script:results += [pscustomobject]@{
        Check  = $name
        Result = $(if ($ok) { "PASS" } else { "FAIL" })
        Detail = $detail
    }
}

function Invoke-CheckGroup([string]$name, [scriptblock]$checks) {
    try { & $checks }
    catch { Add-Check $name $false $_.Exception.Message }
}

function Get-AwsJson([string[]]$arguments) {
    $ErrorActionPreference = "Continue"
    $raw = & aws @arguments --region $Region --output json --no-cli-pager 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "AWS $($arguments[0]) $($arguments[1]) failed: $($raw -join ' ')"
    }
    $raw -join "`n" | ConvertFrom-Json -ErrorAction Stop
}

function Get-Allowed($role, [string[]]$actions, $resource) {
    $simulation = Get-AwsJson (@("iam", "simulate-principal-policy", "--policy-source-arn", $role,
        "--resource-arns", $resource, "--action-names") + $actions)
    $evaluated = @($simulation.EvaluationResults | ForEach-Object { $_.EvalActionName } | Sort-Object -Unique)
    if (($evaluated -join ",") -ne (($actions | Sort-Object) -join ",")) {
        throw "IAM simulation did not evaluate all requested actions."
    }
    $simulation.EvaluationResults | Where-Object EvalDecision -eq "allowed" | ForEach-Object { $_.EvalActionName }
}

function Get-OutputValue($key) {
    $value = ($outputs | Where-Object OutputKey -eq $key).OutputValue
    if (-not $value) { throw "Stack output $key is missing." }
    $value
}

Invoke-CheckGroup "Stack configuration" {
    Get-Command aws -ErrorAction Stop | Out-Null
    $outputs = (Get-AwsJson @("cloudformation", "describe-stacks", "--stack-name", $Stack)).Stacks[0].Outputs
    $bucket = Get-OutputValue "TrailBucketName"
    $queueUrl = Get-OutputValue "IncidentQueueUrl"
    $functionName = Get-OutputValue "IncidentHandlerName"
    $incidentsTable = Get-OutputValue "IncidentsTableName"
    $productsTable = Get-OutputValue "ProductsTableName"

    Invoke-CheckGroup "CloudTrail configuration" {
        $trailName = "$Stack-trail"
        $trails = (Get-AwsJson @("cloudtrail", "describe-trails", "--trail-name-list", $trailName,
            "--no-include-shadow-trails")).trailList
        $trail = $trails | Where-Object Name -eq $trailName
        $status = Get-AwsJson @("cloudtrail", "get-trail-status", "--name", $trailName)
        Add-Check "Trail exists and is logging to the stack bucket" ($trail.S3BucketName -eq $bucket -and $status.IsLogging -eq $true) "IsLogging=$($status.IsLogging)"
        Add-Check "Trail log file validation is on" ($trail.LogFileValidationEnabled -eq $true) $trail.LogFileValidationEnabled

        $selection = Get-AwsJson @("cloudtrail", "get-event-selectors", "--trail-name", $trailName)
        $selectors = @($selection.EventSelectors)
        $selector = $selectors[0]
        $writeOnly = ($trail.HomeRegion -eq $Region) -and ($trail.IsMultiRegionTrail -eq $false) -and
            ($trail.IncludeGlobalServiceEvents -eq $false) -and ($selectors.Count -eq 1) -and
            ($selector.ReadWriteType -eq "WriteOnly") -and ($selector.IncludeManagementEvents -eq $true) -and
            (-not $selector.DataResources) -and (-not $selector.ExcludeManagementEventSources)
        Add-Check "Trail records regional management writes" $writeOnly "ReadWriteType=$($selector.ReadWriteType)"
    }

    Invoke-CheckGroup "Log bucket configuration" {
        $pab = (Get-AwsJson @("s3api", "get-public-access-block", "--bucket", $bucket)).PublicAccessBlockConfiguration
        $allBlocked = $pab.BlockPublicAcls -and $pab.BlockPublicPolicy -and $pab.IgnorePublicAcls -and $pab.RestrictPublicBuckets
        Add-Check "Log bucket blocks all public access" $allBlocked "Four settings"

        $lifecycle = Get-AwsJson @("s3api", "get-bucket-lifecycle-configuration", "--bucket", $bucket)
        $expiry = $lifecycle.Rules | Where-Object ID -eq "expire-logs"
        $expires = ($expiry.Status -eq "Enabled") -and ($expiry.Expiration.Days -eq 7) -and
            (-not $expiry.Prefix) -and (-not $expiry.Filter.Prefix) -and (-not $expiry.Filter.Tag) -and
            (-not $expiry.Filter.And) -and ($null -eq $expiry.Filter.ObjectSizeGreaterThan) -and
            ($null -eq $expiry.Filter.ObjectSizeLessThan)
        Add-Check "Log files expire after 7 days" $expires $expiry.Expiration.Days

        $encryption = Get-AwsJson @("s3api", "get-bucket-encryption", "--bucket", $bucket)
        $algorithm = $encryption.ServerSideEncryptionConfiguration.Rules.ApplyServerSideEncryptionByDefault.SSEAlgorithm
        Add-Check "Log bucket uses SSE-S3" ($algorithm -eq "AES256") $algorithm
    }

    Invoke-CheckGroup "Detection rules and Lambda policy" {
        $functionArn = (Get-AwsJson @("lambda", "get-function-configuration", "--function-name", $functionName)).FunctionArn
        $expectedRuleIds = @("IncidentHandlerFunctionOpenSecurityGroup", "IncidentHandlerFunctionLoggingDisabled")
        $resources = Get-AwsJson @("cloudformation", "list-stack-resources", "--stack-name", $Stack)
        $ruleResources = @($resources.StackResourceSummaries | Where-Object {
            $_.ResourceType -eq "AWS::Events::Rule" -and $_.LogicalResourceId -in $expectedRuleIds
        })
        $rules = @(foreach ($resource in $ruleResources) {
            Get-AwsJson @("events", "describe-rule", "--event-bus-name", "default", "--name", $resource.PhysicalResourceId)
        })
        $enabled = @($rules | Where-Object State -eq "ENABLED")
        Add-Check "Two detection rules exist and are enabled" ($rules.Count -eq 2 -and $enabled.Count -eq 2) "$($enabled.Count) enabled of $($rules.Count)"
        foreach ($rule in $rules) {
            $configured = Get-AwsJson @("events", "list-targets-by-rule", "--event-bus-name", "default", "--rule", $rule.Name)
            $targets = @($configured.Targets)
            Add-Check "Rule targets the incident handler" ($targets.Count -eq 1 -and $targets[0].Arn -eq $functionArn) $rule.Name
        }

        $policy = (Get-AwsJson @("lambda", "get-policy", "--function-name", $functionName)).Policy | ConvertFrom-Json
        $sourceArns = @(foreach ($statement in $policy.Statement) {
            if ($statement.Effect -eq "Allow" -and $statement.Action -is [string] -and
                $statement.Action -eq "lambda:InvokeFunction" -and
                $statement.Resource -eq $functionArn -and
                @($statement.Principal.PSObject.Properties).Count -eq 1 -and
                $statement.Principal.Service -eq "events.amazonaws.com") {
                if ($statement.Condition.ArnLike) { $statement.Condition.ArnLike.'AWS:SourceArn' }
                else { $statement.Condition.ArnEquals.'AWS:SourceArn' }
            }
        })
        $expectedArns = @($rules | ForEach-Object Arn | Sort-Object)
        $scoped = ($expectedArns.Count -eq 2) -and (@($policy.Statement).Count -eq 2) -and
            (($sourceArns | Sort-Object) -join ",") -eq ($expectedArns -join ",")
        Add-Check "Lambda resource policy allows the two EventBridge rules" $scoped "$($sourceArns.Count) rule grants"
    }

    Invoke-CheckGroup "Asynchronous failure handling" {
        $config = Get-AwsJson @("lambda", "get-function-event-invoke-config", "--function-name", $functionName, "--qualifier", '$LATEST')
        $attributes = (Get-AwsJson @("sqs", "get-queue-attributes", "--queue-url", $queueUrl,
            "--attribute-names", "QueueArn", "MessageRetentionPeriod", "SqsManagedSseEnabled")).Attributes
        $destination = $attributes.QueueArn -and ($config.DestinationConfig.OnFailure.Destination -eq $attributes.QueueArn)
        Add-Check "Failed events go to the dead-letter queue" $destination "OnFailure destination"
        $retryLimits = ($config.MaximumRetryAttempts -eq 2) -and ($config.MaximumEventAgeInSeconds -eq 3600)
        Add-Check "Retries are limited to 2 and events to 1 hour" $retryLimits "$($config.MaximumRetryAttempts) retries, $($config.MaximumEventAgeInSeconds) seconds"
        $queueSettings = ($attributes.MessageRetentionPeriod -eq "1209600") -and ($attributes.SqsManagedSseEnabled -eq "true")
        Add-Check "Dead-letter queue is encrypted and retains messages for 14 days" $queueSettings "$($attributes.MessageRetentionPeriod) seconds"
    }

    Invoke-CheckGroup "Handler role permissions" {
        $role = (Get-AwsJson @("lambda", "get-function-configuration", "--function-name", $functionName)).Role
        $incidentsArn = (Get-AwsJson @("dynamodb", "describe-table", "--table-name", $incidentsTable)).Table.TableArn
        $productsArn = (Get-AwsJson @("dynamodb", "describe-table", "--table-name", $productsTable)).Table.TableArn
        $queueArn = (Get-AwsJson @("sqs", "get-queue-attributes", "--queue-url", $queueUrl,
            "--attribute-names", "QueueArn")).Attributes.QueueArn
        $dynamoActions = "dynamodb:PutItem", "dynamodb:GetItem", "dynamodb:Scan", "dynamodb:UpdateItem",
            "dynamodb:DeleteItem", "dynamodb:Query", "dynamodb:BatchWriteItem", "dynamodb:DeleteTable"

        $onIncidents = @(Get-Allowed $role $dynamoActions $incidentsArn)
        Add-Check "Handler can only PutItem on Incidents" (($onIncidents -join ",") -eq "dynamodb:PutItem") ($onIncidents -join ",")
        $onProducts = @(Get-Allowed $role $dynamoActions $productsArn)
        Add-Check "Handler cannot access Products with the checked actions" ($onProducts.Count -eq 0) "Allowed actions: $($onProducts.Count)"
        $onQueue = @(Get-Allowed $role @("sqs:SendMessage", "sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:PurgeQueue") $queueArn)
        Add-Check "Handler can only send to the queue" (($onQueue -join ",") -eq "sqs:SendMessage") ($onQueue -join ",")

        $roleName = ($role -split "/")[-1]
        $inlineNames = (Get-AwsJson @("iam", "list-role-policies", "--role-name", $roleName)).PolicyNames
        $statements = @(foreach ($policyName in $inlineNames) {
            $document = (Get-AwsJson @("iam", "get-role-policy", "--role-name", $roleName, "--policy-name", $policyName)).PolicyDocument
            if ($document -is [string]) { $document = [uri]::UnescapeDataString($document) | ConvertFrom-Json }
            $document.Statement
        })
        $grants = @(foreach ($statement in $statements) {
            if ($statement.Effect -eq "Allow" -and @($statement.Action).Count -eq 1 -and @($statement.Resource).Count -eq 1) {
                "$($statement.Action) $($statement.Resource)"
            }
        })
        $expected = "dynamodb:PutItem $incidentsArn,sqs:SendMessage $queueArn"
        $exact = ($statements.Count -eq 2) -and ((($grants | Sort-Object) -join ",") -eq $expected)
        $partition = ($role -split ":")[1]
        $managed = @((Get-AwsJson @("iam", "list-attached-role-policies", "--role-name", $roleName)).AttachedPolicies)
        $logsOnly = ($managed.Count -eq 1) -and ($managed[0].PolicyArn -eq "arn:${partition}:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole")
        Add-Check "Role grants are scoped to Incidents, the queue, and Lambda logs" ($exact -and $logsOnly) "Inline statements=$($statements.Count), managed policies=$($managed.Count)"
    }
}

Invoke-CheckGroup "Template policy check" {
    $python = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $python)) { $python = "python" }
    $detail = & $python (Join-Path $PSScriptRoot "check-template-policies.py") (Join-Path $PSScriptRoot "..\template.yaml")
    Add-Check "Template policy grants avoid broad wildcards" ($LASTEXITCODE -eq 0) ($detail -join "; ")
}

$results | Format-Table -AutoSize -Wrap
if ($results | Where-Object Result -eq "FAIL") { exit 1 }
exit 0
