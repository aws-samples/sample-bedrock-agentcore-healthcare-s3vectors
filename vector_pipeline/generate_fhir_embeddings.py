import os
import pandas as pd
import boto3
import json
from dotenv import load_dotenv

load_dotenv()

def get_titan_text_embedding(text):
    """Generate embedding using Bedrock Titan Text"""
    bedrock_client = boto3.client('bedrock-runtime', region_name='us-west-2')
    
    payload = {
        "inputText": text[:8000],  # Titan text limit
    }
    
    response = bedrock_client.invoke_model(
        modelId="amazon.titan-embed-text-v2:0",
        body=json.dumps(payload)
    )
    
    return json.loads(response['body'].read())['embedding']

def extract_fhir_content(fhir_data):
    """Extract meaningful clinical content from FHIR JSON"""
    content_parts = []
    
    if isinstance(fhir_data, dict):
        # Extract patient demographics
        if 'entry' in fhir_data:
            for entry in fhir_data['entry']:
                resource = entry.get('resource', {})
                
                # Patient demographics
                if resource.get('resourceType') == 'Patient':
                    if 'gender' in resource:
                        content_parts.append(f"Gender: {resource['gender']}")
                    if 'birthDate' in resource:
                        content_parts.append(f"Birth Date: {resource['birthDate']}")
                    if 'name' in resource:
                        for name in resource['name']:
                            if 'given' in name and 'family' in name:
                                content_parts.append(f"Name: {' '.join(name['given'])} {name['family']}")
                
                # Conditions/Diagnoses
                elif resource.get('resourceType') == 'Condition':
                    if 'code' in resource and 'coding' in resource['code']:
                        for coding in resource['code']['coding']:
                            if 'display' in coding:
                                content_parts.append(f"Condition: {coding['display']}")
                
                # Medications
                elif resource.get('resourceType') == 'MedicationRequest':
                    if 'medicationCodeableConcept' in resource:
                        for coding in resource['medicationCodeableConcept'].get('coding', []):
                            if 'display' in coding:
                                content_parts.append(f"Medication: {coding['display']}")
                
                # Encounters
                elif resource.get('resourceType') == 'Encounter':
                    if 'type' in resource:
                        for enc_type in resource['type']:
                            for coding in enc_type.get('coding', []):
                                if 'display' in coding:
                                    content_parts.append(f"Encounter: {coding['display']}")
        
        # Handle non-bundle FHIR resources
        elif 'patient_encounter' in fhir_data:
            # Handle fake_patient_encounter.json format
            encounter = fhir_data['patient_encounter']
            
            # Demographics
            if 'patient_demographics' in encounter:
                demo = encounter['patient_demographics']
                content_parts.append(f"Age: {demo.get('age', 'Unknown')}")
                content_parts.append(f"Gender: {demo.get('gender', 'Unknown')}")
            
            # Clinical information
            if 'clinical_information' in encounter:
                clinical = encounter['clinical_information']
                if 'chief_complaint' in clinical:
                    content_parts.append(f"Chief Complaint: {clinical['chief_complaint']}")
                if 'history_of_present_illness' in clinical:
                    content_parts.append(f"History: {clinical['history_of_present_illness']}")
                if 'medications' in clinical:
                    content_parts.append(f"Medications: {clinical['medications']}")
            
            # Services provided
            if 'services_provided' in encounter:
                services = encounter['services_provided']
                for service_key, service_data in services.items():
                    if isinstance(service_data, dict) and 'description' in service_data:
                        content_parts.append(f"Service: {service_data['description']}")
    
    # Return meaningful content or fallback to JSON snippet
    if content_parts:
        return ' '.join(content_parts)
    else:
        # Fallback to first 500 chars of JSON
        return json.dumps(fhir_data)[:500]

def generate_fhir_dataset():
    """Generate FHIR dataset with embeddings"""
    fhir_files = [
        "../medical_documents/fhir_patient_data/epsdt_patient_encounter_fhir.json",
        "../medical_documents/fhir_patient_data/fhir_encounter_bundle.json",
        "../medical_documents/fhir_patient_data/epsdt_patient_encounter_denied_fhir.json",
        "../medical_documents/fhir_patient_data/fake_patient_encounter.json",
        "../medical_documents/fhir_patient_data/fhir_prior_auth_bundle.json"
    ]
    
    dataset_rows = []
    
    for file_path in fhir_files:
        if os.path.exists(file_path):
            print(f"Processing: {file_path}")
            
            with open(file_path, 'r') as f:
                fhir_data = json.load(f)
            
            # Extract content
            content = extract_fhir_content(fhir_data)
            
            # Generate embedding
            embedding = get_titan_text_embedding(content)
            
            # Create row
            row = {
                'id': os.path.basename(file_path).replace('.json', ''),
                'source': os.path.basename(file_path),
                'content': content,
                'document_type': 'fhir_data',
                'category': 'clinical_data',
                'embedding_text': str(embedding)
            }
            
            dataset_rows.append(row)
            print(f"Generated embedding for {file_path}")
    
    # Create DataFrame and save
    df = pd.DataFrame(dataset_rows)
    df.to_csv('../generated_embeddings/fhir_dataset.csv', index=False)
    print(f"FHIR dataset saved: {len(df)} documents")
    return df

def generate_billing_dataset():
    """Generate billing guides dataset"""
    billing_file = "../medical_documents/clinical_billing/hca_billing_guides_structured.json"
    
    dataset_rows = []
    
    if os.path.exists(billing_file):
        print(f"Processing: {billing_file}")
        
        with open(billing_file, 'r') as f:
            billing_data = json.load(f)
        
        # Process billing entries
        if isinstance(billing_data, list):
            for i, entry in enumerate(billing_data):
                content = json.dumps(entry)[:2000]
                
                # Generate embedding
                embedding = get_titan_text_embedding(content)
                
                row = {
                    'id': f"billing_guide_{i}",
                    'source': "hca_billing_guides_structured.json",
                    'content': content,
                    'document_type': 'billing_guide',
                    'category': 'clinical_billing',
                    'embedding_text': str(embedding)
                }
                
                dataset_rows.append(row)
        
        print(f"Generated {len(dataset_rows)} billing guide embeddings")
    
    # Create DataFrame and save
    df = pd.DataFrame(dataset_rows)
    df.to_csv('../generated_embeddings/billing_dataset.csv', index=False)
    print(f"Billing dataset saved: {len(df)} entries")
    return df

if __name__ == "__main__":
    generate_fhir_dataset()
    generate_billing_dataset()
