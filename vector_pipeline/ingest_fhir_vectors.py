import boto3
import pandas as pd
import json
import ast
import time
import os

# Configuration
S3_VECTOR_BUCKET_NAME = "medical-fhir-data-bucket"
S3_VECTOR_INDEX_NAME = "fhir-data-index"
NUM_VECTORS_PER_PUT = 10
NUM_STATUS_PRINT = 50

# File paths
fhir_dataset_filename = "../generated_embeddings/fhir_dataset.csv"

# Initialize S3 Vectors client (following fashion products pattern)
session = boto3.session.Session()
region = session.region_name
s3vectors = session.client("s3vectors", region_name=region)

# Create bucket and index (following fashion products pattern)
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

def create_vector_object(row):
    """Helper function to create a vector object from a row (following fashion products pattern)"""
    embedding = ast.literal_eval(row['embedding_text'])
    
    # Skip rows where embedding is invalid
    if not embedding or len(embedding) == 0:
        return None

    return {
        "key": str(row['id']),
        "data": {"float32": embedding},
        "metadata": {
            "source": str(row['source']) if pd.notna(row['source']) else "unknown",
            "content": str(row['content'])[:500] if pd.notna(row['content']) else "unknown",  # Truncate for metadata
            "document_type": str(row['document_type']) if pd.notna(row['document_type']) else "unknown",
            "category": str(row['category']) if pd.notna(row['category']) else "unknown"
        }
    }

def ingest_dataset():
    """Ingest FHIR dataset"""
    if not os.path.exists(fhir_dataset_filename):
        print(f"FHIR dataset not found: {fhir_dataset_filename}")
        return 0
    
    # Read the dataset from csv
    dataset = pd.read_csv(fhir_dataset_filename)
    print(f"Starting FHIR ingestion...")
    print(f"Dataset shape: {dataset.shape}")
    
    start_time = time.time()
    ingested_count = 0
    total_rows = len(dataset)
    batch_vectors = []

    # Process the dataset in batches (following fashion products pattern)
    for index, row in dataset.iterrows():
        vector_obj = create_vector_object(row)

        if vector_obj is None:
            print(f"Skipping row {index} - no embedding available")
            continue

        batch_vectors.append(vector_obj)

        # When we reach the batch size or the end of the dataset, process the batch
        if len(batch_vectors) >= NUM_VECTORS_PER_PUT or index == len(dataset) - 1:
            try:
                response = s3vectors.put_vectors(
                    vectorBucketName=S3_VECTOR_BUCKET_NAME,   
                    indexName=S3_VECTOR_INDEX_NAME,
                    vectors=batch_vectors
                )

                # Increment the counter for successful ingestion
                ingested_count += len(batch_vectors)

                # Print status every NUM_STATUS_PRINT ingested vectors
                if ingested_count % NUM_STATUS_PRINT < NUM_VECTORS_PER_PUT:
                    current_time = time.time()
                    elapsed_time_minutes = (current_time - start_time) / 60
                    progress_percentage = ingested_count / total_rows * 100
                    print(f"Progress: {ingested_count} vectors ingested ({progress_percentage:.2f}%) - Time elapsed: {elapsed_time_minutes:.2f} minutes")

            except Exception as e:
                # If batch fails, try one by one to identify problematic vectors
                print(f"Batch ingestion failed: {str(e)}. Trying one by one...")
                for vector in batch_vectors:
                    try:
                        s3vectors.put_vectors(
                            vectorBucketName=S3_VECTOR_BUCKET_NAME,   
                            indexName=S3_VECTOR_INDEX_NAME,
                            vectors=[vector]
                        )
                        ingested_count += 1
                    except Exception as e:
                        print(f"Error ingesting a vector: {str(e)}")

            # Reset the batch
            batch_vectors = []

    elapsed_time = time.time() - start_time
    print(f"FHIR ingestion complete: {ingested_count}/{total_rows} vectors in {elapsed_time:.2f}s")
    return ingested_count

if __name__ == "__main__":
    total_ingested = ingest_dataset()
    print(f"\nTotal vectors ingested: {total_ingested}")
