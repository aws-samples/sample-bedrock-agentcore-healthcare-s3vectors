#!/usr/bin/env python3
"""
Create S3 Vector Indexes for Healthcare AI Agents
Creates all required S3 vector buckets and indexes for the healthcare system.
"""

import boto3
import sys

# Configuration for all vector stores
VECTOR_CONFIGS = [
    {
        "bucket": "medical-acr-guidelines-bucket",
        "index": "acr-guidelines-index",
        "description": "ACR Guidelines"
    },
    {
        "bucket": "medical-fhir-data-bucket", 
        "index": "fhir-data-index",
        "description": "FHIR Patient Data"
    },
    {
        "bucket": "medical-respiratory-billing-bucket",
        "index": "respiratory-billing-index", 
        "description": "Respiratory Billing"
    }
]

def create_s3_vector_infrastructure():
    """Create all S3 vector buckets and indexes"""
    
    # Initialize S3 Vectors client
    session = boto3.session.Session()
    region = session.region_name
    s3vectors = session.client("s3vectors", region_name=region)
    
    print(f"🚀 Creating S3 Vector Infrastructure in region: {region}")
    print("=" * 60)
    
    for config in VECTOR_CONFIGS:
        bucket_name = config["bucket"]
        index_name = config["index"]
        description = config["description"]
        
        print(f"\n📊 Setting up {description}...")
        
        # Create bucket
        try:
            s3vectors.create_vector_bucket(vectorBucketName=bucket_name)
            print(f"✅ Created bucket: {bucket_name}")
        except s3vectors.exceptions.ConflictException:
            print(f"ℹ️  Bucket already exists: {bucket_name}")
        except Exception as e:
            print(f"❌ Error creating bucket {bucket_name}: {e}")
            continue
            
        # Create index
        try:
            s3vectors.create_index(
                vectorBucketName=bucket_name,
                indexName=index_name,
                dataType='float32',
                dimension=1024,
                distanceMetric='cosine',
            )
            print(f"✅ Created index: {index_name}")
        except s3vectors.exceptions.ConflictException:
            print(f"ℹ️  Index already exists: {index_name}")
        except Exception as e:
            print(f"❌ Error creating index {index_name}: {e}")
            continue
            
    print("\n" + "=" * 60)
    print("✅ S3 Vector Infrastructure setup complete!")

if __name__ == "__main__":
    try:
        create_s3_vector_infrastructure()
    except Exception as e:
        print(f"❌ Failed to create S3 vector infrastructure: {e}")
        sys.exit(1)
