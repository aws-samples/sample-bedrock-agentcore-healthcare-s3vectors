#!/bin/bash

# Medical Strands AgentCore Streamlit App Launcher
echo "🏥 Starting Medical Strands AgentCore Knowledge Base App..."

# Navigate to project root for CSV files
cd "$(dirname "$0")/.."

# Activate virtual environment
source /Users/achintan/Desktop/ProServe/blog/venv/bin/activate

# Set AWS region if not set
export AWS_DEFAULT_REGION=${AWS_DEFAULT_REGION:-us-east-1}

# Set Python path to include strands_agentcore
export PYTHONPATH="${PYTHONPATH}:$(pwd)/strands_agentcore"

# Launch Strands AgentCore Streamlit app
echo "🚀 Launching Strands AgentCore app on http://localhost:8501"
streamlit run streamlit_app/strands_medical_app.py --server.port 8501 --server.address localhost

echo "✅ App stopped"
