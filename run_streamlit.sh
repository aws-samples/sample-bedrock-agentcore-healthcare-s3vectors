#!/bin/bash
# Healthcare AI Agents - Start Streamlit App (AgentCore Mode)
# Usage: ./run_streamlit.sh

# Kill any existing streamlit on port 8501
lsof -ti:8501 | xargs kill -9 2>/dev/null

cd /Users/achintan/Desktop/ProServe/blog/aws-samples-publication/healthcare-ai-agents-s3vectors
source venv/bin/activate

export AWS_PROFILE=achintan
export AGENT_MODE=agentcore
export AGENTCORE_ARN=arn:aws:bedrock-agentcore:us-east-1:624338669538:runtime/healthcare_ai_agents-byR4sz6E24
export AWS_DEFAULT_REGION=us-east-1
export COGNITO_USER_POOL_ID=us-east-1_qJJlX6Fdz
export COGNITO_CLIENT_ID=491jnsg8o6d5ju611btr1hhb0r
export MEMORY_ID=healthcare_ai_agents_mem-Xi3R7LBbsF
export KNOWLEDGE_BASE_ID=GH3NVO7VB1
export FHIR_VECTOR_BUCKET=medical-fhir-data-bucket
export FHIR_VECTOR_INDEX=fhir-data-index
export BILLING_VECTOR_BUCKET=medical-respiratory-billing-bucket
export BILLING_VECTOR_INDEX=respiratory-billing-index

echo "Starting Healthcare AI Agents (AgentCore mode)..."
echo "URL: http://localhost:8501"
echo ""
echo "Login credentials:"
echo "  Radiologist: dr.radiology@hospital.example / Radiology2026!"
echo "  Billing:     billing@hospital.example / Billing2026!"
echo "  Clinician:   dr.clinician@hospital.example / Clinician2026!"
echo "  Admin:       admin@hospital.example / Admin2026!"
echo ""

streamlit run streamlit_app/strands_medical_app.py --server.port 8501
