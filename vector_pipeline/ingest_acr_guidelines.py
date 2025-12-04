#!/usr/bin/env python3
"""
Ingest ACR Guidelines into Knowledge Base
Uploads PDFs to S3 and triggers Knowledge Base ingestion job.
"""

import boto3
import os
import sys
from pathlib import Path

# Get stack outputs
def get_stack_outputs():
    cfn = boto3.client('cloudformation', region_name='us-east-1')
    response = cfn.describe_stacks(StackName='HealthcareAIAgentsKB')
    outputs = {o['OutputKey']: o['OutputValue'] for o in response['Stacks'][0]['Outputs']}
    return outputs

def upload_pdfs_to_s3(local_dir, bucket_name):
    """Upload all PDFs from local directory to S3"""
    s3 = boto3.client('s3', region_name='us-east-1')
    pdf_files = list(Path(local_dir).glob('*.pdf'))
    
    if not pdf_files:
        print(f"❌ No PDF files found in {local_dir}")
        return []
    
    uploaded = []
    for pdf_file in pdf_files:
        key = f"acr-guidelines/{pdf_file.name}"
        print(f"📤 Uploading {pdf_file.name}...")
        s3.upload_file(str(pdf_file), bucket_name, key)
        uploaded.append(key)
        print(f"✅ Uploaded to s3://{bucket_name}/{key}")
    
    return uploaded

def start_ingestion_job(kb_id, ds_id):
    """Start Knowledge Base ingestion job"""
    bedrock_agent = boto3.client('bedrock-agent', region_name='us-east-1')
    
    print(f"\n🚀 Starting ingestion job...")
    response = bedrock_agent.start_ingestion_job(
        knowledgeBaseId=kb_id,
        dataSourceId=ds_id
    )
    
    job_id = response['ingestionJob']['ingestionJobId']
    print(f"✅ Ingestion job started: {job_id}")
    return job_id

def main():
    # Get CloudFormation outputs
    print("📋 Getting stack outputs...")
    outputs = get_stack_outputs()
    bucket_name = outputs['ACRGuidelinesBucketName']
    
    # Upload PDFs
    script_dir = Path(__file__).parent
    local_dir = script_dir.parent / 'medical_documents' / 'acr_guidelines'
    print(f"\n📁 Uploading PDFs from {local_dir}...")
    uploaded = upload_pdfs_to_s3(local_dir, bucket_name)
    
    if not uploaded:
        sys.exit(1)
    
    print(f"\n✅ Uploaded {len(uploaded)} files")
    print("\n📝 Next steps:")
    print("   1. Create Knowledge Base in Bedrock console")
    print(f"   2. Configure S3 data source: s3://{bucket_name}/acr-guidelines/")
    print("   3. Enable BDA parsing in data source configuration")
    print("   4. Start sync job from console or use start_ingestion_job()")

if __name__ == "__main__":
    main()
