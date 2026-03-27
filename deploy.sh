#!/bin/bash

# SCF Tag Enforcer Deployment Script
#
# This script prepares the deployment package for Tencent Cloud SCF
# Usage: ./deploy.sh

set -e

echo "🚀 Building SCF Tag Enforcer deployment package..."

# Clean up any existing build artifacts
echo "🧹 Cleaning up previous builds..."
rm -rf package/ build/ dist/ *.zip
find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
find . -name "*.pyc" -delete 2>/dev/null || true

# Create package directory for dependencies
echo "📦 Installing dependencies..."
mkdir -p package
pip3 install -r requirements.txt -t package/ --upgrade --no-cache-dir

# Create deployment package - dependencies at root level for SCF
echo "📁 Creating deployment package..."
cd package && zip -r ../scf-tag-enforcer.zip . -x "*.pyc" "*/__pycache__/*" "*.DS_Store" && cd ..
zip -g scf-tag-enforcer.zip index.py
zip -rg scf-tag-enforcer.zip services/ -x "*.pyc" "*/__pycache__/*"

# Display package info
echo "✅ Deployment package created: scf-tag-enforcer.zip"
ls -lh scf-tag-enforcer.zip

echo ""
echo "📋 Next steps:"
echo "1. Upload scf-tag-enforcer.zip to your SCF function"
echo "2. Set handler to: index.main_handler"
echo "3. Configure environment variables (all optional):"
echo "   - ENFORCE_REGIONS=eu-frankfurt,ap-singapore (defaults to all regions)"
echo "   - DEFAULT_TAGS={} (optional JSON override)"
echo "   - ENFORCE_SERVICES= (optional comma-separated filter)"
echo "4. Attach required IAM policy (see policies/enforcer-policy.json)"
echo "5. Configure Timer trigger (e.g. every 6 hours: 0 */6 * * * *)"
echo ""
echo "🎉 Ready for deployment!"
