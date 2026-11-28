# Day 24 delete-and-recreate notes

Before deleting the `cloudguardian-dev` stack, stop its CloudTrail trail so it stops writing, then empty the trail bucket. CloudFormation can only delete an empty S3 bucket. Run these commands when ready to delete the stack.

```powershell
$stack = "cloudguardian-dev"
$region = "ap-south-1"
$bucket = aws cloudformation describe-stacks --stack-name $stack --region $region --query "Stacks[0].Outputs[?OutputKey=='TrailBucketName'].OutputValue" --output text
if ($LASTEXITCODE -ne 0 -or -not $bucket -or $bucket -eq "None") { throw "Trail bucket output unavailable" }

aws cloudtrail stop-logging --name "$stack-trail" --region $region
if ($LASTEXITCODE -ne 0) { throw "Could not stop CloudTrail logging" }

aws s3 rm "s3://$bucket" --recursive --region $region
if ($LASTEXITCODE -ne 0) { throw "Could not empty the trail bucket" }
```
