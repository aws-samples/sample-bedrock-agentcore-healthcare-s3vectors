import boto3
import pandas as pd
import json
import ast
import time
import os
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

# Configuration
S3_VECTOR_BUCKET_NAME = "medical-respiratory-billing-bucket"
S3_VECTOR_INDEX_NAME = "respiratory-billing-index"
NUM_VECTORS_PER_PUT = 10
NUM_STATUS_PRINT = 50

# Thread-local storage for S3 clients
thread_local = threading.local()

def get_s3vectors_client():
    """Get thread-local S3 vectors client"""
    if not hasattr(thread_local, 's3vectors'):
        session = boto3.session.Session()
        region = session.region_name
        thread_local.s3vectors = session.client("s3vectors", region_name=region)
    return thread_local.s3vectors

# Initialize S3 Vectors client (following existing pattern)
session = boto3.session.Session()
region = session.region_name
s3vectors = session.client("s3vectors", region_name=region)

# Create bucket and index (following existing pattern)
try:
    s3vectors.create_vector_bucket(vectorBucketName=S3_VECTOR_BUCKET_NAME)
    print(f"Created bucket: {S3_VECTOR_BUCKET_NAME}")
except s3vectors.exceptions.ConflictException:
    print(f"Bucket already exists: {S3_VECTOR_BUCKET_NAME}")

try:
    s3vectors.create_index(
        vectorBucketName=S3_VECTOR_BUCKET_NAME,
        indexName=S3_VECTOR_INDEX_NAME,
        dataType='float32',
        dimension=1024,
        distanceMetric='cosine',
    )
    print(f"Created index: {S3_VECTOR_INDEX_NAME}")
except s3vectors.exceptions.ConflictException:
    print(f"Index already exists: {S3_VECTOR_INDEX_NAME}")

def process_batch(batch_data):
    """Process a batch of vectors - for multithreading"""
    batch_vectors, batch_id = batch_data
    s3vectors_client = get_s3vectors_client()
    
    try:
        response = s3vectors_client.put_vectors(
            vectorBucketName=S3_VECTOR_BUCKET_NAME,   
            indexName=S3_VECTOR_INDEX_NAME,
            vectors=batch_vectors
        )
        return len(batch_vectors), None
    except Exception as e:
        # If batch fails, try one by one
        success_count = 0
        for vector in batch_vectors:
            try:
                s3vectors_client.put_vectors(
                    vectorBucketName=S3_VECTOR_BUCKET_NAME,   
                    indexName=S3_VECTOR_INDEX_NAME,
                    vectors=[vector]
                )
                success_count += 1
            except Exception as single_error:
                print(f"Error ingesting single vector: {single_error}")
        return success_count, str(e)

def create_vector_object(row):
    """Helper function to create a vector object from a row"""
    try:
        # Parse embedding - handle both string and list formats
        if isinstance(row['embedding_text'], str):
            embedding = ast.literal_eval(row['embedding_text'])
        else:
            embedding = row['embedding_text']
        
        # Skip rows where embedding is invalid
        if not embedding or len(embedding) == 0:
            return None

        return {
            "key": str(row['id']),
            "data": {"float32": embedding},
            "metadata": {
                "source": str(row['source']) if pd.notna(row['source']) else "unknown",
                "content": str(row['content'])[:500] if pd.notna(row['content']) else "unknown",
                "document_type": str(row['document_type']) if pd.notna(row['document_type']) else "unknown",
                "category": str(row['category']) if pd.notna(row['category']) else "unknown",
                "cpt_code": str(row['cpt_code']) if pd.notna(row['cpt_code']) else "",
                "modifier1": str(row['modifier1']) if pd.notna(row['modifier1']) else "",
                "modifier2": str(row['modifier2']) if pd.notna(row['modifier2']) else "",
                "fee_nonrural": str(row['fee_nonrural']) if pd.notna(row['fee_nonrural']) else "",
                "fee_rural": str(row['fee_rural']) if pd.notna(row['fee_rural']) else "",
                "prior_auth_required": str(row['prior_auth_required']) if pd.notna(row['prior_auth_required']) else "",
                "status": str(row['status']) if pd.notna(row['status']) else "",
                "billing_limits": str(row['billing_limits']) if pd.notna(row['billing_limits']) else "",
                "medical_description": str(row['medical_description'])[:500] if pd.notna(row['medical_description']) else "",
                "medical_use": str(row['medical_use'])[:500] if pd.notna(row['medical_use']) else "",
                "clinical_context": str(row['clinical_context'])[:500] if pd.notna(row['clinical_context']) else ""
            }
        }
    except Exception as e:
        print(f"Error creating vector object for row {row.name}: {e}")
        return None

def ingest_dataset(category):
    """Ingest medical billing dataset with multithreading"""
    billing_dataset_filename = f"medical_documents/clinical_billing/{category}_dataset.csv"
    
    if not os.path.exists(billing_dataset_filename):
        print(f"Medical billing dataset not found: {billing_dataset_filename}")
        return 0
    
    # Read the dataset from csv
    dataset = pd.read_csv(billing_dataset_filename)
    print(f"Starting medical billing ingestion with multithreading...")
    print(f"Dataset shape: {dataset.shape}")
    
    start_time = time.time()
    total_rows = len(dataset)
    
    # Prepare batches
    batches = []
    batch_vectors = []
    batch_id = 0

    # Process the dataset and create batches
    for index, row in dataset.iterrows():
        vector_obj = create_vector_object(row)

        if vector_obj is None:
            print(f"Skipping row {index} - no embedding available")
            continue

        batch_vectors.append(vector_obj)

        # When we reach the batch size, add to batches list
        if len(batch_vectors) >= NUM_VECTORS_PER_PUT:
            batches.append((batch_vectors.copy(), batch_id))
            batch_vectors = []
            batch_id += 1

    # Add remaining vectors as final batch
    if batch_vectors:
        batches.append((batch_vectors, batch_id))

    print(f"Created {len(batches)} batches for processing")
    
    # Process batches with multithreading
    ingested_count = 0
    max_workers = min(5, len(batches))  # Limit concurrent requests
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all batch tasks
        future_to_batch = {executor.submit(process_batch, batch): batch for batch in batches}
        
        # Process completed tasks
        for future in as_completed(future_to_batch):
            success_count, error = future.result()
            ingested_count += success_count
            
            if error:
                print(f"Batch processing had issues: {error}")
            
            # Print progress
            if ingested_count % NUM_STATUS_PRINT < NUM_VECTORS_PER_PUT:
                current_time = time.time()
                elapsed_time_minutes = (current_time - start_time) / 60
                progress_percentage = ingested_count / total_rows * 100
                print(f"Progress: {ingested_count} vectors ingested ({progress_percentage:.2f}%) - Time elapsed: {elapsed_time_minutes:.2f} minutes")

    elapsed_time = time.time() - start_time
    print(f"Medical billing ingestion complete: {ingested_count}/{total_rows} vectors in {elapsed_time:.2f}s")
    return ingested_count

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Ingest medical billing vectors for specified category')
    parser.add_argument('--category', required=True, help='Billing category (e.g., respiratory_care, billing)')
    
    args = parser.parse_args()
    print(f"🚀 Starting ingestion for category: {args.category}")
    
    total_ingested = ingest_dataset(args.category)
    print(f"\nTotal vectors ingested: {total_ingested}")
