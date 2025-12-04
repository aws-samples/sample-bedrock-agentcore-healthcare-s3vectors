#!/bin/bash

set -e
set -o pipefail

# Change to script directory 
cd "$(dirname "${BASH_SOURCE[0]}")"

# ----- AWS Authentication Check -----
echo "Checking AWS Authentication..."

# Check if user is authenticated
if ! aws sts get-caller-identity >/dev/null 2>&1; then
    echo "ERROR: AWS authentication required. Please use one of the following methods:"
    echo ""
    echo "Option 1 - AWS SSO (Recommended):"
    echo "  aws configure sso"
    echo "  aws sso login"
    echo ""
    echo "Option 2 - Assume Role:"
    echo "  aws sts assume-role --role-arn arn:aws:iam::ACCOUNT-ID:role/ROLE-NAME --role-session-name healthcare-session"
    echo "  # Then export the returned credentials as environment variables"
    echo ""
    echo "Option 3 - Use existing role credentials:"
    echo "  export AWS_ROLE_ARN=arn:aws:iam::ACCOUNT-ID:role/ROLE-NAME"
    echo "  export AWS_WEB_IDENTITY_TOKEN_FILE=/path/to/token"
    echo ""
    exit 1
fi

# ----- Config -----
INFRA_STACK_NAME=${1:-HealthcareAIAgentsInfra}
INFRA_TEMPLATE_FILE="infrastructure.yaml"
REGION=$(aws configure get region)
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

if [ $? -ne 0 ] || [ -z "$ACCOUNT_ID" ] || [ "$ACCOUNT_ID" = "None" ]; then
    echo "ERROR: Failed to get AWS Account ID. Please check your AWS authentication."
    exit 1
fi

echo "Healthcare AI Agents Infrastructure Deployment"
echo "Region: $REGION"
echo "Account: $ACCOUNT_ID"
echo "Stack: $INFRA_STACK_NAME"

# ----- Deploy CloudFormation -----
deploy_stack() {
  set +e

  local stack_name=$1
  local template_file=$2

  echo "Deploying CloudFormation stack: $stack_name"

  output=$(aws cloudformation deploy \
    --stack-name "$stack_name" \
    --template-file "$template_file" \
    --capabilities CAPABILITY_NAMED_IAM \
    --region "$REGION" 2>&1)

  exit_code=$?

  echo "$output"

  if [ $exit_code -ne 0 ]; then
    if echo "$output" | grep -qi "No changes to deploy"; then
      echo "INFO: No updates for stack $stack_name, continuing..."
      return 0
    else
      echo "ERROR: Error deploying stack $stack_name:"
      echo "$output"
      return $exit_code
    fi
  else
    echo "SUCCESS: Stack $stack_name deployed successfully."
    return 0
  fi
}

# ----- Deploy Infrastructure -----
echo "Starting deployment of healthcare infrastructure stack..."
deploy_stack "$INFRA_STACK_NAME" "$INFRA_TEMPLATE_FILE"
infra_exit_code=$?

if [ $infra_exit_code -ne 0 ]; then
    echo "ERROR: Infrastructure deployment failed!"
    exit 1
fi

# ----- Get Role ARN -----
echo "Fetching Healthcare AgentCore Role ARN..."
ROLE_ARN=$(aws cloudformation describe-stacks \
    --stack-name "$INFRA_STACK_NAME" \
    --region "$REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`HealthcareAgentCoreRoleArn`].OutputValue' \
    --output text)

if [ -z "$ROLE_ARN" ]; then
    echo "ERROR: Failed to get Role ARN from CloudFormation stack"
    exit 1
fi

echo "Infrastructure deployment complete!"
echo ""
echo "Healthcare AgentCore Role ARN: $ROLE_ARN"
echo ""

# ----- S3 Vector Index Creation -----
echo "Step 4: Creating S3 Vector Indexes..."
cd vector_pipeline
python create_s3_vector_indexes.py
cd ..

# ----- Data Fetching -----
echo ""
echo "Step 5: Fetching Billing Information..."
cd medical_documents/clinical_billing
python billing_info_fetcher.py --category "Respiratory Care"
cd ../..

# ----- Generate Embeddings -----
echo ""
echo "Step 6: Generating Embeddings..."

echo "  Generating ACR embeddings..."
cd vector_pipeline
python generate_acr_embeddings.py
cd ..

echo "  Generating billing embeddings..."
python vector_pipeline/generate_billing_embeddings.py --category respiratory_care

echo "  Generating FHIR embeddings..."
cd vector_pipeline
python generate_fhir_embeddings.py
cd ..

# ----- Ingest Vectors -----
echo ""
echo "Step 7: Ingesting Vectors to S3..."

echo "  Ingesting ACR vectors..."
cd vector_pipeline
python ingest_acr_vectors.py
cd ..

echo "  Ingesting FHIR vectors..."
cd vector_pipeline
python ingest_fhir_vectors.py
cd ..

echo "  Ingesting billing vectors..."
python vector_pipeline/ingest_medical_billing_vectors.py --category respiratory_care

echo ""
echo "Complete Healthcare AI Pipeline Deployment Finished!"
