param([string]$Stack = "cloudguardian-dev", [string]$Region = "ap-south-1")

$outputs = aws cloudformation describe-stacks --stack-name $Stack --region $Region --query "Stacks[0].Outputs" | ConvertFrom-Json
$productsName  = ($outputs | Where-Object OutputKey -eq "ProductsTableName").OutputValue
$incidentsName = ($outputs | Where-Object OutputKey -eq "IncidentsTableName").OutputValue
$productsArn   = aws dynamodb describe-table --table-name $productsName  --region $Region --query Table.TableArn --output text
$incidentsArn  = aws dynamodb describe-table --table-name $incidentsName --region $Region --query Table.TableArn --output text

# What each function is supposed to be allowed to do, and nothing else.
$expected = [ordered]@{
    "create-product" = "dynamodb:PutItem"
    "get-product"    = "dynamodb:GetItem"
    "list-products"  = "dynamodb:Scan"
    "update-product" = "dynamodb:UpdateItem"
    "delete-product" = "dynamodb:DeleteItem"
    "health"         = ""
}

$dynamoActions = "dynamodb:PutItem", "dynamodb:GetItem", "dynamodb:Scan", "dynamodb:UpdateItem",
                 "dynamodb:DeleteItem", "dynamodb:Query", "dynamodb:BatchWriteItem", "dynamodb:DeleteTable"
$otherActions  = "iam:CreateUser", "s3:ListAllMyBuckets", "lambda:InvokeFunction",
                 "dynamodb:ListTables", "cognito-idp:AdminAddUserToGroup", "sns:Publish"

function Get-Allowed($role, $actions, $resource) {
    $raw = aws iam simulate-principal-policy --policy-source-arn $role --action-names $actions --resource-arns $resource | ConvertFrom-Json
    @($raw.EvaluationResults | Where-Object { $_.EvalDecision -eq "allowed" } | ForEach-Object { $_.EvalActionName })
}

$rows = foreach ($fn in $expected.Keys) {
    $role = aws lambda get-function-configuration --function-name "$Stack-$fn" --region $Region --query Role --output text
    $onProducts  = Get-Allowed $role $dynamoActions $productsArn
    $onIncidents = Get-Allowed $role $dynamoActions $incidentsArn
    $elsewhere   = Get-Allowed $role $otherActions "*"

    $ok = (($onProducts -join ",") -eq $expected[$fn]) -and ($onIncidents.Count -eq 0) -and ($elsewhere.Count -eq 0)
    [pscustomobject]@{
        Function    = $fn
        OnProducts  = ($onProducts -join ",")
        OnIncidents = ($onIncidents -join ",")
        Elsewhere   = ($elsewhere -join ",")
        Result      = $(if ($ok) { "PASS" } else { "FAIL" })
    }
}
$rows | Format-Table -AutoSize
if ($rows | Where-Object Result -eq "FAIL") { exit 1 }