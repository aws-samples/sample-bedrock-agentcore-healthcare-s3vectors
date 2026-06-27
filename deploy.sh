#!/bin/bash
set -e

echo "Healthcare AI Agents - Full AgentCore Deployment"
echo "=================================================="
echo ""

# Configuration
REGION="${AWS_DEFAULT_REGION:-us-east-1}"
COGNITO_STACK="healthcare-ai-cognito-auth"

echo "Region: $REGION"
echo ""

# Step 1: Get Cognito outputs for agent configuration
echo "Step 1: Fetching Cognito configuration..."
COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks \
    --stack-name "$COGNITO_STACK" \
    --region "$REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`UserPoolId`].OutputValue' \
    --output text 2>/dev/null || echo "")

COGNITO_CLIENT_ID=$(aws cloudformation describe-stacks \
    --stack-name "$COGNITO_STACK" \
    --region "$REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`UserPoolClientId`].OutputValue' \
    --output text 2>/dev/null || echo "")

if [ -n "$COGNITO_USER_POOL_ID" ]; then
    echo "  Cognito User Pool: $COGNITO_USER_POOL_ID"
    echo "  Cognito Client ID: $COGNITO_CLIENT_ID"
else
    echo "  ⚠️  Cognito stack not found. Deploy cognito-auth.yaml first."
    echo "  Continuing without Cognito..."
fi

# Step 2: Get Memory ID
echo ""
echo "Step 2: Checking AgentCore Memory..."
MEMORY_ID="${MEMORY_ID:-healthcare_ai_agents_memory-JyyFM65oo7}"
echo "  Memory ID: $MEMORY_ID"

# Step 3: Configure AgentCore
echo ""
echo "Step 3: Configuring AgentCore Runtime..."

if [ -f ".bedrock_agentcore.yaml" ]; then
    echo "  Removing existing .bedrock_agentcore.yaml"
    rm .bedrock_agentcore.yaml
fi

agentcore configure \
    --entrypoint lambda_handler.py \
    --name healthcare_ai_agents \
    --non-interactive

# Step 4: Set environment variables for the runtime
echo ""
echo "Step 4: Setting runtime environment variables..."
cat > .env.runtime << EOF
MEMORY_ID=${MEMORY_ID}
USE_LONG_TERM_MEMORY=true
AWS_DEFAULT_REGION=${REGION}
FHIR_VECTOR_BUCKET=medical-fhir-data-bucket
FHIR_VECTOR_INDEX=fhir-data-index
BILLING_VECTOR_BUCKET=medical-respiratory-billing-bucket
BILLING_VECTOR_INDEX=respiratory-billing-index
COGNITO_USER_POOL_ID=${COGNITO_USER_POOL_ID}
COGNITO_CLIENT_ID=${COGNITO_CLIENT_ID}
EOF
echo "  Runtime env written to .env.runtime"

# Step 5: Launch AgentCore
echo ""
echo "Step 5: Launching AgentCore Runtime..."
agentcore launch --auto-update-on-conflict

echo ""
echo "=================================================="
echo "✅ Deployment complete!"
echo ""
echo "Resources deployed:"
echo "  - AgentCore Runtime (with Memory, Code Interpreter)"
echo "  - Cognito Auth: $COGNITO_USER_POOL_ID"
echo "  - Memory: $MEMORY_ID"
echo "  - S3 Vectors: FHIR + Billing indexes"
echo ""
echo "Test with:"
echo "  agentcore invoke '{\"prompt\": \"What is CPT code A4616?\", \"actorId\": \"test-user\", \"sessionId\": \"test-001\"}'"
echo ""
echo "Streamlit (local mode):"
echo "  export AGENT_MODE=local"
echo "  export MEMORY_ID=$MEMORY_ID"
echo "  export COGNITO_USER_POOL_ID=$COGNITO_USER_POOL_ID"
echo "  export COGNITO_CLIENT_ID=$COGNITO_CLIENT_ID"
echo "  cd streamlit_app && streamlit run strands_medical_app.py"
