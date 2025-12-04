#!/bin/bash

set -e

echo "Healthcare AI Agents - Complete Deployment"
echo "=============================================="

# Get the role ARN from CloudFormation
INFRA_STACK_NAME="HealthcareAIAgentsInfra"
REGION=$(aws configure get region)

ROLE_ARN=$(aws cloudformation describe-stacks \
    --stack-name "$INFRA_STACK_NAME" \
    --region "$REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`HealthcareAgentCoreRoleArn`].OutputValue' \
    --output text)

echo ""
echo "Step 1: Configuring AgentCore..."

# Remove existing config if present
if [ -f ".bedrock_agentcore.yaml" ]; then
    echo "Removing existing .bedrock_agentcore.yaml"
    rm .bedrock_agentcore.yaml
fi

# Configure AgentCore
agentcore configure \
    --entrypoint lambda_handler.py \
    -er "$ROLE_ARN" \
    --name healthcare_ai_agents \
    --non-interactive

echo ""
echo "Step 2: Launching AgentCore..."

# Launch AgentCore
agentcore launch --auto-update-on-conflict

echo ""
echo "Healthcare AI Agents deployment complete!"
echo ""
echo "Test with:"
echo "agentcore invoke '{\"prompt\": \"What is the billing code and fee for sterile water used in nebulizer treatments?\"}'"
