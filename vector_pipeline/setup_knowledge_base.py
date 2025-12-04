#!/usr/bin/env python3
"""
Setup Knowledge Base with S3 Data Source and BDA Parsing
Creates KB and data source, then starts ingestion job.
"""

import boto3
import time

def get_stack_outputs():
    cfn = boto3.client('cloudformation', region_name='us-east-1')
    response = cfn.describe_stacks(StackName='HealthcareAIAgentsInfra')
    outputs = {o['OutputKey']: o['OutputValue'] for o in response['Stacks'][0]['Outputs']}
    return outputs

def create_knowledge_base(bedrock_agent, outputs):
    kb_name = 'acr-guidelines-kb'
    
    storage_configuration = {
        'type': 'OPENSEARCH_SERVERLESS',
        'opensearchServerlessConfiguration': {
            'collectionArn': outputs['OpenSearchCollectionArn'],
            'vectorIndexName': 'acr-guidelines-index',
            'fieldMapping': {
                'vectorField': 'vector',
                'textField': 'text',
                'metadataField': 'text-metadata'
            }
        }
    }
    
    knowledge_base_configuration = {
        'type': 'VECTOR',
        'vectorKnowledgeBaseConfiguration': {
            'embeddingModelArn': 'arn:aws:bedrock:us-east-1::foundation-model/amazon.titan-embed-text-v2:0',
            'embeddingModelConfiguration': {
                'bedrockEmbeddingModelConfiguration': {
                    'dimensions': 1024
                }
            }
        }
    }
    
    # Check if KB exists
    kb_list = bedrock_agent.list_knowledge_bases()
    existing_kb = next((kb for kb in kb_list['knowledgeBaseSummaries'] if kb['name'] == kb_name), None)
    
    if existing_kb:
        print(f"✅ Using existing Knowledge Base: {existing_kb['knowledgeBaseId']}")
        return existing_kb['knowledgeBaseId']
    
    print(f"🚀 Creating Knowledge Base: {kb_name}")
    response = bedrock_agent.create_knowledge_base(
        name=kb_name,
        description='ACR radiology guidelines for clinical decision support',
        roleArn=outputs['KnowledgeBaseRoleArn'],
        knowledgeBaseConfiguration=knowledge_base_configuration,
        storageConfiguration=storage_configuration
    )
    
    kb_id = response['knowledgeBase']['knowledgeBaseId']
    
    # Wait for KB to be active
    print("⏳ Waiting for Knowledge Base to be active...")
    while True:
        kb = bedrock_agent.get_knowledge_base(knowledgeBaseId=kb_id)
        status = kb['knowledgeBase']['status']
        if status == 'ACTIVE':
            break
        time.sleep(5)
    
    print(f"✅ Knowledge Base created: {kb_id}")
    return kb_id

def create_data_source(bedrock_agent, kb_id, bucket_name):
    ds_name = 'acr-guidelines-s3-source'
    
    # Check if data source exists
    ds_list = bedrock_agent.list_data_sources(knowledgeBaseId=kb_id)
    existing_ds = next((ds for ds in ds_list['dataSourceSummaries'] if ds['name'] == ds_name), None)
    
    if existing_ds:
        print(f"✅ Using existing Data Source: {existing_ds['dataSourceId']}")
        return existing_ds['dataSourceId']
    
    print(f"🚀 Creating Data Source with advanced parsing: {ds_name}")
    response = bedrock_agent.create_data_source(
        knowledgeBaseId=kb_id,
        name=ds_name,
        description='ACR guidelines PDFs with foundation model parsing',
        dataSourceConfiguration={
            'type': 'S3',
            's3Configuration': {
                'bucketArn': f'arn:aws:s3:::{bucket_name}',
                'inclusionPrefixes': ['acr-guidelines/']
            }
        },
        vectorIngestionConfiguration={
            'parsingConfiguration': {
                'parsingStrategy': 'BEDROCK_FOUNDATION_MODEL',
                'bedrockFoundationModelConfiguration': {
                    'modelArn': 'arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-sonnet-4-5-v2:0'
                }
            }
        }
    )
    
    ds_id = response['dataSource']['dataSourceId']
    
    # Wait for data source to be available
    print("⏳ Waiting for Data Source to be available...")
    while True:
        ds = bedrock_agent.get_data_source(knowledgeBaseId=kb_id, dataSourceId=ds_id)
        status = ds['dataSource']['status']
        if status == 'AVAILABLE':
            break
        time.sleep(5)
    
    print(f"✅ Data Source created: {ds_id}")
    return ds_id

def start_ingestion_job(bedrock_agent, kb_id, ds_id):
    print(f"\n🚀 Starting ingestion job...")
    response = bedrock_agent.start_ingestion_job(
        knowledgeBaseId=kb_id,
        dataSourceId=ds_id
    )
    
    job_id = response['ingestionJob']['ingestionJobId']
    print(f"✅ Ingestion job started: {job_id}")
    
    # Monitor job
    print("⏳ Monitoring ingestion job...")
    while True:
        job = bedrock_agent.get_ingestion_job(
            knowledgeBaseId=kb_id,
            dataSourceId=ds_id,
            ingestionJobId=job_id
        )
        status = job['ingestionJob']['status']
        print(f"   Status: {status}")
        
        if status == 'COMPLETE':
            stats = job['ingestionJob']['statistics']
            print(f"\n✅ Ingestion complete!")
            print(f"   Documents scanned: {stats.get('numberOfDocumentsScanned', 0)}")
            print(f"   Documents indexed: {stats.get('numberOfNewDocumentsIndexed', 0)}")
            print(f"   Documents failed: {stats.get('numberOfDocumentsFailed', 0)}")
            break
        elif status == 'FAILED':
            print(f"❌ Ingestion failed")
            break
        
        time.sleep(10)
    
    return job_id

def main():
    print("📋 Getting stack outputs...")
    outputs = get_stack_outputs()
    bucket_name = outputs['ACRGuidelinesBucketName']
    
    bedrock_agent = boto3.client('bedrock-agent', region_name='us-east-1')
    
    # Create Knowledge Base
    kb_id = create_knowledge_base(bedrock_agent, outputs)
    
    # Create Data Source
    ds_id = create_data_source(bedrock_agent, kb_id, bucket_name)
    
    # Start Ingestion
    job_id = start_ingestion_job(bedrock_agent, kb_id, ds_id)
    
    print(f"\n✅ Setup complete!")
    print(f"   Knowledge Base ID: {kb_id}")
    print(f"   Data Source ID: {ds_id}")
    print(f"   Ingestion Job ID: {job_id}")

if __name__ == "__main__":
    main()
