#!/bin/bash
# One-time YouTube API setup for jknowlesaroni@gmail.com
GCLOUD=~/google-cloud-sdk/bin/gcloud
PROJECT=charged-shuttle-486920-f2

echo "1. Adding jknowlesaroni to project..."
$GCLOUD projects add-iam-policy-binding "$PROJECT" \
    --member="user:jknowlesaroni@gmail.com" \
    --role="roles/serviceusage.serviceUsageConsumer"

echo ""
echo "2. Setting quota project..."
$GCLOUD auth application-default set-quota-project "$PROJECT"

echo ""
echo "Done. YouTube upload should work now."
