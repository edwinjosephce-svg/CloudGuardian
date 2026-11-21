param([string]$AdminToken, [string]$UserToken)
. "$PSScriptRoot\api.ps1"

$results = @()
function Assert-Case($name, $expected, $r) {
    $script:results += [pscustomobject]@{
        Test     = $name
        Expected = $expected
        Actual   = $r.Status
        Result   = $(if ($r.Status -eq $expected) { "PASS" } else { "FAIL" })
    }
}

$product = @{ name = "Laptop"; category = "Electronics"; price = 49999.5; quantity = 5 }

Assert-Case "health, no token"      200 (Invoke-Api GET "/health")
Assert-Case "list, no token"        401 (Invoke-Api GET "/products")
Assert-Case "list, garbage token"   401 (Invoke-Api GET "/products" -Token "garbage")
Assert-Case "list, user"            200 (Invoke-Api GET "/products" -Token $UserToken)
Assert-Case "create, user"          403 (Invoke-Api POST "/products" -Token $UserToken -Body $product)

$created = Invoke-Api POST "/products" -Token $AdminToken -Body $product
Assert-Case "create, admin"         201 $created
$id = $created.Body.productId
if (-not $id) { $results | Format-Table -AutoSize; Write-Host "Create failed, stopping."; exit 1 }

Assert-Case "get, user"             200 (Invoke-Api GET "/products/$id" -Token $UserToken)
Assert-Case "update, user"          403 (Invoke-Api PATCH "/products/$id" -Token $UserToken -Body @{ quantity = 1 })
Assert-Case "delete, user"          403 (Invoke-Api DELETE "/products/$id" -Token $UserToken)
Assert-Case "update, admin"         200 (Invoke-Api PATCH "/products/$id" -Token $AdminToken -Body @{ quantity = 9 })
Assert-Case "create invalid, admin" 400 (Invoke-Api POST "/products" -Token $AdminToken -Body @{ name = ""; price = -5 })
Assert-Case "delete, admin"         200 (Invoke-Api DELETE "/products/$id" -Token $AdminToken)
Assert-Case "get deleted, admin"    404 (Invoke-Api GET "/products/$id" -Token $AdminToken)

$results | Format-Table -AutoSize