# Healthcare AI Agents with S3 Vectors

## Overview

This multi-agent healthcare system demonstrates AI-powered clinical decision support using Amazon S3 Vectors for semantic search across medical knowledge bases. The solution integrates three healthcare data sources—ACR radiology guidelines, synthetic FHIR patient records, and Washington State respiratory care billing data—deployed on **Amazon Bedrock AgentCore** using the Strands Agents framework.

The system showcases **all 8 AgentCore platform components**: Runtime, Memory, Gateway, Identity, Policy (Cedar), Code Interpreter, Observability, and Evaluations — providing a complete reference architecture for production multi-agent healthcare applications.

![Healthcare AI Agents Architecture](generated-diagrams/architecture-v2.png)


## Architecture

This solution uses Amazon Bedrock AgentCore to orchestrate multiple specialized healthcare agents that execute multistep clinical tasks across medical data sources. The system employs the "Agent as Tools" pattern from Strands Agents framework for coordinated decision-making.

### AgentCore Platform Components

| # | Component | Integration | Purpose |
|---|---|---|---|
| 1 | **Runtime** | `deploy.sh` / `.bedrock_agentcore.yaml` | Serverless hosting with session isolation |
| 2 | **Memory** | `strands_agentcore/memory_manager.py` | STM (multi-turn) + LTM (cross-session patient facts) |
| 3 | **Gateway** | `gateway/tools/` | MCP endpoints with Cedar policy enforcement |
| 4 | **Identity** | `cognito-auth.yaml` + `agent_client.py` | Cognito User Pool → JWT → AgentCore workload identity |
| 5 | **Policy (Cedar)** | `gateway/policies/healthcare.cedar` | Role-based tool access (4 roles × 6 tools) |
| 6 | **Code Interpreter** | `tools/code_interpreter/` | Sandboxed billing cost calculations |
| 7 | **Observability** | `strands_agentcore/observability.py` | OTEL spans for agent/tool/memory tracing |
| 8 | **Evaluations** | `evaluations/` | 12-case clinical accuracy test suite |

### Multi-Agent System

**Medical Supervisor Orchestrator**
- Implements "Agents as Tools" pattern for coordination
- Routes queries to specialized agents: `acr_guidelines_agent`, `patient_similarity_agent`, `medical_billing_agent`
- Synthesizes responses from multiple data sources
- Memory-aware: loads STM context per session, stores facts to LTM

**ACR Guidelines Agent**
- Tools: `search_medical_guidelines`, `validate_radiology_report`
- Searches ACR guidelines and validates radiology reports against ACR standards
- Data sources: Bedrock Knowledge Base (OpenSearch Serverless)

**Patient Similarity Agent**
- Tools: `find_similar_patients`
- Analyzes FHIR patient data for demographic and clinical similarity
- Vector-based patient cohort identification via S3 Vectors

**Medical Billing Agent**
- Tools: `query_medical_billing`, `calculate_supply_costs`, `check_authorization_requirements`
- Queries CPT codes, fee schedules, and coverage limits via S3 Vectors
- Uses Code Interpreter for cost calculations
- Identifies prior authorization requirements

### Identity & Authorization Flow

```
Clinician → Cognito Login → JWT (sub, groups, role)
    ↓
AgentCore Identity → Validate JWT → Extract actor_id
    ↓
AgentCore Runtime → Memory (STM/LTM keyed by actor_id)
    ↓
Cedar Policy → Check role→tool permissions before execution
```

**Roles & Tool Access (Cedar enforced):**
| Role | Allowed Tools |
|------|--------------|
| Radiologist | `search_medical_guidelines`, `validate_radiology_report` |
| Billing Specialist | `query_medical_billing`, `calculate_supply_costs`, `check_authorization_requirements` |
| Clinician | `search_medical_guidelines`, `find_similar_patients`, `query_medical_billing` |
| Admin | All 6 tools |


## Data Sources

This solution uses synthetic and publicly available medical data for demonstration purposes. **All data has been carefully curated to ensure no real patient information is included.**

### ACR Guidelines Database
- **Files**: `ACR_Chest.pdf`, `NormalChest.pdf`
- **Content**: Official ACR Appropriateness Criteria for routine chest imaging and normal chest X-ray educational material
- **Source**: [ACR Appropriateness Criteria](https://www.acr.org/Clinical-Resources/ACR-Appropriateness-Criteria), [Normal Chest X-ray](https://www.kenhub.com/en/library/anatomy/normal-chest-x-ray)
- **Categories**: Imaging protocols, appropriateness criteria, quality standards, safety guidelines

### FHIR Patient Database
- **Files**: 5 synthetic FHIR R4 patient encounter JSON files
- **Content**: Fictional patient demographics, conditions, medications, and encounter data
- **Components**: Patient demographics, clinical encounters, medications, conditions, observations

Sample FHIR structure:
```json
{
  "resourceType": "Patient",
  "id": "patient-001",
  "name": [{"family": "Martinez", "given": ["Emma", "Rose"]}],
  "gender": "female",
  "birthDate": "2015-08-22",
  "encounter": {
    "type": "Well child visit",
    "condition": "Routine child health examination without abnormal findings"
  }
}
```

### Respiratory Billing Database
- **File**: `hca_billing_guides_structured.json` (466 billing items)
- **Content**: Washington State HCA respiratory care billing codes, fees, and coverage information
- **Source**: [Washington State HCA](https://www.hca.wa.gov/billers-providers-partners/prior-authorization-claims-and-billing/provider-billing-guides-and-fee-schedules) (Extracted: January 5, 2025)
- **Components**: CPT codes, fee schedules, coverage limits, prior authorization requirements

Sample billing data:
| CPT Code | Description | Fee | Coverage | Limits |
|:---------|:------------|:----|:---------|:-------|
| A4216 | Sterile water, metered dose dispenser | $0.41 | Limited | 100 every 30 days |
| A4217 | Water, sterile, for irrigation | $3.36 | Limited | 50 every 30 days |

**⚠️ Disclaimer**: This solution uses synthetic data for demonstration purposes only. For production healthcare applications, ensure compliance with HIPAA, GDPR, and other applicable healthcare data regulations.



## Deployment

### Prerequisites

**Required AWS Services:**
- Amazon Bedrock (Claude Sonnet 4.5)
- Amazon S3 (vector storage)
- Amazon Titan Embeddings v2
- IAM roles with appropriate permissions

**Development Environment:**
- Python 3.11+
- AWS CLI configured
- Git

### Setup

```bash
# Clone repository
git clone git@ssh.code.aws.dev:proserve/achintan/healthcare-ai-agents-s3vectors.git
cd healthcare-ai-agents-s3vectors

# Configure AWS credentials (choose one method)

# Option 1: AWS SSO
aws configure sso
# Follow prompts to authenticate via SSO portal

# Option 2: Assume IAM Role
aws sts assume-role \
  --role-arn arn:aws:iam::ACCOUNT_ID:role/ROLE_NAME \
  --role-session-name healthcare-ai-session

# Export temporary credentials from assume-role output
export AWS_ACCESS_KEY_ID=<AccessKeyId>
export AWS_SECRET_ACCESS_KEY=<SecretAccessKey>
export AWS_SESSION_TOKEN=<SessionToken>

# Verify AWS credentials
aws sts get-caller-identity

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Two-Stage Deployment

**Stage 1: Infrastructure & Knowledge Base**

Deploy CloudFormation stack with all infrastructure:

```bash
aws cloudformation create-stack \
  --stack-name HealthcareAIAgentsInfra \
  --template-body file://infrastructure.yaml \
  --capabilities CAPABILITY_NAMED_IAM \
  --region us-east-1

# Wait for completion
aws cloudformation wait stack-create-complete \
  --stack-name HealthcareAIAgentsInfra \
  --region us-east-1
```

This creates:
- AgentCore IAM role with Knowledge Base permissions
- OpenSearch Serverless collection for ACR guidelines
- S3 bucket for ACR guidelines (with auto-cleanup Lambda)
- Knowledge Base IAM role
- Lambda for OpenSearch index creation

**Stage 2: Create S3 Vector Indexes**

For FHIR patient data and medical billing:

```bash
# Fetch billing data from Washington State HCA
cd medical_documents/clinical_billing
python billing_info_fetcher.py --category "Respiratory Care"
cd ../..

# Create S3 Vector indexes
python vector_pipeline/create_s3_vector_indexes.py

# Generate and ingest FHIR embeddings
python vector_pipeline/generate_fhir_embeddings.py
python vector_pipeline/ingest_fhir_vectors.py

# Generate and ingest billing embeddings
python vector_pipeline/generate_billing_embeddings.py --category respiratory_care
python vector_pipeline/ingest_medical_billing_vectors.py --category respiratory_care
```

**Note**: The above scripts create S3 Vector buckets and indexes with the default names:
- FHIR data: `medical-fhir-data-bucket` / `fhir-data-index`
- Billing data: `medical-respiratory-billing-bucket` / `respiratory-billing-index`

**Stage 3: Ingest ACR Guidelines**

Upload ACR PDFs and create Knowledge Base:

```bash
# Upload ACR guidelines to S3
python vector_pipeline/ingest_acr_guidelines.py

# Create Knowledge Base and start ingestion
python vector_pipeline/setup_knowledge_base.py
```

This will:
1. Upload ACR guideline PDFs to S3
2. Create Bedrock Knowledge Base with OpenSearch backend
3. Configure S3 data source with foundation model parsing (BDA)
4. Start ingestion job and wait for completion

**Stage 4: Configure Data Source Environment Variables**

After creating the Knowledge Base and S3 Vector indexes, configure the environment variables for the agents:

```bash
# Get Knowledge Base ID (from setup_knowledge_base.py output or list available KBs)
export KNOWLEDGE_BASE_ID=$(aws bedrock-agent list-knowledge-bases --region us-east-1 --query 'knowledgeBaseSummaries[?contains(name, `acr-guidelines`)].knowledgeBaseId' --output text)

# Configure S3 Vector data sources (these should match your created buckets and indexes)
export FHIR_VECTOR_BUCKET=medical-fhir-data-bucket
export FHIR_VECTOR_INDEX=fhir-data-index
export BILLING_VECTOR_BUCKET=medical-respiratory-billing-bucket  
export BILLING_VECTOR_INDEX=respiratory-billing-index

# Verify configuration
echo "Knowledge Base ID: $KNOWLEDGE_BASE_ID"
echo "FHIR Vector Bucket: $FHIR_VECTOR_BUCKET"
echo "Billing Vector Bucket: $BILLING_VECTOR_BUCKET"
```

**Stage 5: AgentCore Runtime**

Run `./deploy.sh` to:
1. Extract IAM role ARN from CloudFormation
2. Package agent code and dependencies
3. Deploy multi-agent system to Amazon Bedrock AgentCore
4. Configure lambda_handler.py as runtime entrypoint

```bash
./deploy.sh
```

### Testing

```bash
# Test medical billing
agentcore invoke '{"prompt": "What is the billing code for sterile water in nebulizer treatments?"}'

# Test patient similarity
agentcore invoke '{"prompt": "Find similar patients for a 65-year-old male with diabetes"}'

# Test clinical decision support
agentcore invoke '{"prompt": "Recommend imaging protocol for pediatric respiratory symptoms"}'
```

**Stage 6: User Interface**

The Streamlit web application supports two deployment modes:

**Mode 1: Local Development (Strands Agents)**

Run agents locally using the Strands framework:

```bash
# Set local mode and configure data sources
export AGENT_MODE=local
export KNOWLEDGE_BASE_ID=<your-knowledge-base-id>
export FHIR_VECTOR_BUCKET=medical-fhir-data-bucket
export FHIR_VECTOR_INDEX=fhir-data-index
export BILLING_VECTOR_BUCKET=medical-respiratory-billing-bucket
export BILLING_VECTOR_INDEX=respiratory-billing-index

# Launch Streamlit app
cd streamlit_app
streamlit run strands_medical_app.py
```

Access at: `http://localhost:8501/`

**Mode 2: Production (AgentCore Runtime)**

Connect to deployed AgentCore runtime:

```bash
# Set AgentCore mode
export AGENT_MODE=agentcore
export AGENTCORE_ARN=arn:aws:bedrock-agentcore:region:account:runtime/healthcare_ai_agents-byR4sz6E24
export AWS_DEFAULT_REGION=us-east-1

# Launch Streamlit app
cd streamlit_app
streamlit run strands_medical_app.py
```

Access at: `http://localhost:8501/`

**Application Features:**
- Interactive chat interface for natural language queries
- Agent selection for targeted analysis
- Result visualization with charts and tables
- Session management with conversation history



## Example Usage

### Clinical Decision Support

**Query**: "What are the ACR appropriateness criteria for routine chest X-ray on hospital admission for patients without cardiopulmonary symptoms?"

**Agent Response Flow**:
1. Medical Supervisor routes query to ACR Guidelines Agent
2. ACR Guidelines Agent searches ACR guidelines using Knowledge Base
3. Returns evidence-based imaging protocol recommendations

**Expected Output**: ACR guideline recommendations indicating routine chest X-rays are usually not appropriate for asymptomatic patients on admission

### Patient Similarity Analysis

**Query**: "Find patients similar to a 65-year-old male with diabetes and hypertension"

**Agent Response Flow**:
1. Medical Supervisor routes query to Patient Similarity Agent
2. Patient Similarity Agent searches FHIR database using vector similarity
3. Returns matching patients with demographic and clinical similarity scores

**Expected Output**: List of similar patients with conditions, medications, and similarity metrics

### Medical Billing Lookup

**Query**: "What is the billing code and cost for sterile water used in nebulizer treatments?"

**Agent Response Flow**:
1. Medical Supervisor routes query to Medical Billing Agent
2. Medical Billing Agent searches respiratory billing database
3. Returns CPT codes, fees, coverage limits, and prior authorization requirements

**Expected Output**: CPT code A4216, fee $0.41, coverage limit 100 every 30 days

### Multi-Agent Query

**Query**: "I was diagnosed with COPD. What supplies will I need and what will they cost?"

**Agent Response Flow**:
1. Medical Supervisor coordinates multiple agents
2. ACR Guidelines Agent retrieves COPD treatment guidelines
3. Medical Billing Agent calculates supply costs (nebulizer, oxygen, medications)
4. Medical Supervisor synthesizes comprehensive response with clinical recommendations and cost breakdown

**Expected Output**: COPD supply list with CPT codes, monthly costs, prior authorization requirements, and clinical usage guidance


## Security

### AgentCore Security
- **IAM-Based Authentication**: CloudFormation-managed IAM roles with least-privilege permissions
- **Workload Identity**: Each agent runtime has unique workload identity
- **Network Isolation**: Agents run in isolated runtime environments
- **Secure Communication**: Agents communicate through AgentCore's secure runtime with TLS encryption

### Data Protection
- **Encryption in Transit**: TLS encryption for all agent communications
- **Encryption at Rest**: S3 Vectors and CloudWatch logs encrypted
- **Access Control**: Fine-grained IAM permissions for each agent
- **Audit Logging**: Complete audit trail in CloudWatch

### Data Compliance
- **Synthetic Data**: Uses de-identified and synthetic medical records only
- **No PHI**: No Protected Health Information in dataset
- **Development Purpose**: Designed for demonstration and development

**Security Best Practices:**
- No hardcoded credentials or secrets
- Principle of least privilege for all IAM roles
- Secure credential management through AWS services

## License

This project is licensed under the MIT License. The open-source packages used in this project are under their respective licenses.

Users of medical datasets must abide by HIPAA regulations and ensure proper de-identification of patient data.

## Citation

This healthcare AI agents implementation builds upon AWS best practices for medical AI and follows established patterns from the AWS Healthcare and Life Sciences solutions library.

---

*This healthcare AI solution demonstrates the power of multi-agent systems in clinical decision support, combining the latest advances in generative AI with established medical knowledge bases and standards.* 🏥✨
