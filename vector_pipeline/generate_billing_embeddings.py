import os
import pandas as pd
import boto3
import json
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import argparse

load_dotenv()

def process_single_row(row_data):
    """Process a single row to generate embedding - for threading"""
    index, row = row_data
    
    try:
        # Use existing content or create new content
        if 'content' in row and pd.notna(row['content']):
            content = row['content']
        else:
            # Create text content for embedding
            content_parts = []
            
            if pd.notna(row.get('cpt_code')):
                content_parts.append(f"CPT Code: {row['cpt_code']}")
            
            if pd.notna(row.get('medical_description')):
                content_parts.append(f"Description: {row['medical_description']}")
            
            if pd.notna(row.get('medical_use')):
                content_parts.append(f"Medical Use: {row['medical_use']}")
            
            if pd.notna(row.get('clinical_context')):
                content_parts.append(f"Clinical Context: {row['clinical_context']}")
            
            if pd.notna(row.get('fee_nonrural')):
                content_parts.append(f"Fee: ${row['fee_nonrural']}")
            
            if pd.notna(row.get('billing_limits')):
                content_parts.append(f"Limits: {row['billing_limits']}")
            
            content = " | ".join(content_parts)
        
        if not content.strip():
            return None
        
        # Generate embedding with retry logic
        max_retries = 3
        for attempt in range(max_retries):
            try:
                embedding = get_titan_text_embedding(content)
                break
            except Exception as e:
                if attempt == max_retries - 1:
                    raise e
                time.sleep(0.5 * (attempt + 1))  # Exponential backoff
        
        # Create row following ACR pattern
        dataset_row = {
            'id': f"billing_{row.get('cpt_code', index)}_{index}",
            'source': 'respiratory_billing_data',
            'content': content,
            'document_type': 'billing_code',
            'category': 'medical_billing',
            'embedding_text': str(embedding),
            # Preserve original billing data
            'cpt_code': row.get('cpt_code', ''),
            'modifier1': row.get('modifier1', ''),
            'modifier2': row.get('modifier2', ''),
            'fee_nonrural': row.get('fee_nonrural', ''),
            'fee_rural': row.get('fee_rural', ''),
            'prior_auth_required': row.get('prior_auth_required', ''),
            'status': row.get('status', ''),
            'billing_limits': row.get('billing_limits', ''),
            'medical_description': row.get('medical_description', ''),
            'medical_use': row.get('medical_use', ''),
            'clinical_context': row.get('clinical_context', '')
        }
        
        return dataset_row
        
    except Exception as e:
        print(f"❌ Error processing row {index}: {e}")
        return None
def get_titan_text_embedding(text):
    """Generate embedding using Bedrock Titan Text"""
    bedrock_client = boto3.client('bedrock-runtime', region_name='us-west-2')
    
    payload = {
        "inputText": text[:8000],  # Titan text limit
        "dimensions": 1024,
        "normalize": True
    }
    
    response = bedrock_client.invoke_model(
        modelId="amazon.titan-embed-text-v2:0",
        body=json.dumps(payload)
    )
    
    return json.loads(response['body'].read())['embedding']

def process_respiratory_fee_schedule(filepath, filename):
    """Process respiratory care fee schedule from Excel files"""
    try:
        df = pd.read_excel(filepath, sheet_name='Respiratory Care')
        vectors = []
        
        # Process data rows (skip headers, start from row 5)
        for idx in range(5, len(df)):
            row = df.iloc[idx]
            
            # Extract healthcare billing attributes
            status = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ""
            cpt_code = str(row.iloc[1]).strip() if pd.notna(row.iloc[1]) else ""
            modifier1 = str(row.iloc[2]).strip() if pd.notna(row.iloc[2]) else ""
            modifier2 = str(row.iloc[3]).strip() if pd.notna(row.iloc[3]) else ""
            fee_nonrural = str(row.iloc[4]).strip() if pd.notna(row.iloc[4]) else ""
            fee_rural = str(row.iloc[5]).strip() if pd.notna(row.iloc[5]) else ""
            pa_required = str(row.iloc[8]).strip() if pd.notna(row.iloc[8]) else ""
            comments = str(row.iloc[9]).strip() if pd.notna(row.iloc[9]) else ""
            
            # Skip empty rows
            if not cpt_code or cpt_code == 'nan':
                continue
            
            # Create content for embedding
            content_parts = [f"CPT Code: {cpt_code}"]
            if modifier1: content_parts.append(f"Modifier: {modifier1}")
            if fee_nonrural and fee_nonrural != 'nan':
                content_parts.append(f"Fee: ${fee_nonrural}" if fee_nonrural != 'BR' else "Fee: Bundled Rate")
            if pa_required and pa_required != 'nan': content_parts.append(f"Prior Authorization: {pa_required}")
            if status and status != 'nan': content_parts.append(f"Status: {status}")
            if comments and comments != 'nan': content_parts.append(f"Notes: {comments}")
            
            content = f"Respiratory Care Billing: {' | '.join(content_parts)}"
            
            vectors.append({
                'cpt_code': cpt_code,
                'modifier1': modifier1 if modifier1 else '',
                'modifier2': modifier2 if modifier2 else '',
                'fee_nonrural': fee_nonrural if fee_nonrural and fee_nonrural != 'nan' else '',
                'fee_rural': fee_rural if fee_rural and fee_rural != 'nan' else '',
                'prior_auth_required': pa_required if pa_required and pa_required != 'nan' else '',
                'status': status if status and status != 'nan' else '',
                'billing_limits': comments if comments and comments != 'nan' else '',
                'medical_description': '',
                'medical_use': '',
                'clinical_context': '',
                'content': content
            })
        
        return vectors
    except Exception as e:
        print(f"❌ Error processing {filepath}: {e}")
        return []

def generate_billing_dataset(category):
    """Generate billing dataset with embeddings from category directory"""
    
    category_dir = f"medical_documents/clinical_billing/{category}"
    
    if not os.path.exists(category_dir):
        print(f"❌ Category directory not found: {category_dir}")
        return None
    
    print(f"📊 Processing files from: {category_dir}")
    
    # Parse Excel files from category directory
    print("📊 Parsing Excel files from category directory...")
    all_vectors = []
    
    for filename in os.listdir(category_dir):
        if filename.endswith('.xlsx'):
            filepath = os.path.join(category_dir, filename)
            print(f"Processing: {filename}")
            vectors = process_respiratory_fee_schedule(filepath, filename)
            all_vectors.extend(vectors)
    
    if not all_vectors:
        print("❌ No billing data extracted from Excel files")
        return None
    
    df = pd.DataFrame(all_vectors)
    print(f"✅ Extracted {len(df)} billing records from Excel files")
    
    print(f"📊 Processing {len(df)} billing records with threading...")
    
    # Prepare data for threading
    row_data = [(index, row) for index, row in df.iterrows()]
    
    # Use ThreadPoolExecutor for concurrent API calls
    max_workers = min(10, len(row_data))  # Limit concurrent requests to avoid rate limiting
    print(f"🚀 Using {max_workers} threads for parallel embedding generation")
    
    dataset_rows = []
    completed = 0
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_row = {executor.submit(process_single_row, row): row for row in row_data}
        
        # Process completed tasks
        for future in as_completed(future_to_row):
            result = future.result()
            if result is not None:
                dataset_rows.append(result)
            
            completed += 1
            if completed % 50 == 0:
                print(f"✅ Processed {completed}/{len(row_data)} billing codes")
    
    # Create DataFrame and save to generated_embeddings directory
    output_df = pd.DataFrame(dataset_rows)
    output_path = f"medical_documents/clinical_billing/{category}_dataset.csv"
    
    output_df.to_csv(output_path, index=False)
    print(f"✅ Billing dataset saved: {len(output_df)} records to {output_path}")
    return output_df

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Generate billing embeddings for specified category')
    parser.add_argument('--category', required=True, help='Billing category directory name (e.g., respiratory_care)')
    
    args = parser.parse_args()
    print(f"🚀 Starting concurrent billing embeddings generation for {args.category}...")
    generate_billing_dataset(args.category)
