#!/bin/bash

set -e

echo "🧹 Healthcare AI Agents - Cleanup"
echo "=================================="

INFRA_STACK_NAME="HealthcareAIAgentsInfra"
REGION=$(aws configure get region)

echo "🗑️ Cleaning up AgentCore resources..."

# Delete AgentCore agent runtime
if [ -f ".bedrock_agentcore.yaml" ]; then
    echo "🔍 Found .bedrock_agentcore.yaml, extracting agent info..."
    
    # Extract agent ARN from config (if available)
    AGENT_ARN=$(grep "agent_arn:" .bedrock_agentcore.yaml | head -1 | cut -d' ' -f6)
    
    if [ ! -z "$AGENT_ARN" ]; then
        echo "🗑️ Deleting AgentCore runtime: $AGENT_ARN"
        # Note: AgentCore doesn't have a direct delete command, so we'll clean up manually
        echo "⚠️ Please manually delete the AgentCore runtime from AWS Console if needed"
    fi
    
    echo "🗑️ Removing .bedrock_agentcore.yaml"
    rm .bedrock_agentcore.yaml
fi

# Delete CloudFormation stack
echo "🗑️ Deleting CloudFormation stack: $INFRA_STACK_NAME"
aws cloudformation delete-stack \
    --stack-name "$INFRA_STACK_NAME" \
    --region "$REGION"

echo "⏳ Waiting for stack deletion to complete..."
aws cloudformation wait stack-delete-complete \
    --stack-name "$INFRA_STACK_NAME" \
    --region "$REGION"

echo "✅ Cleanup complete!"
echo ""
echo "📋 Manual cleanup (if needed):"
echo "- Check AWS Console for any remaining AgentCore resources"
echo "- Verify S3 buckets are cleaned up"
echo "- Check CloudWatch logs for any remaining log groups"
