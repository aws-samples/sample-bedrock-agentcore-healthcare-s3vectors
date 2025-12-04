#!/usr/bin/env python3
import json
import os
import requests
import pandas as pd
import argparse

def extract_billing_data(category):
    """Extract billing data for specified category from HCA billing JSON"""
    
    billing_file = "hca_billing_guides_structured.json"
    
    if not os.path.exists(billing_file):
        print(f"❌ File not found: {billing_file}")
        return
    
    with open(billing_file, 'r') as f:
        billing_data = json.load(f)
    
    # Find specified category
    category_data = billing_data['categories'].get(category)
    
    if not category_data:
        print(f"❌ Category '{category}' not found")
        print(f"Available categories: {list(billing_data['categories'].keys())}")
        return
    
    print(f"📋 Found {category} with {category_data.get('count', 0)} items")
    
    items = category_data.get('items', [])
    downloaded_files = []
    
    # Create safe filename prefix
    safe_category = category.lower().replace(' ', '_').replace('-', '_')
    
    for i, item in enumerate(items, 1):
        title = item.get('title', 'Unknown')
        url = item.get('url', '')
        
        print(f"\n{i}. {title}")
        print(f"   URL: {url}")
        
        # Download the file
        if url:
            filename = f"{safe_category}_{i}_{os.path.basename(url)}"
            category_dir = os.path.join(safe_category)
            filepath = os.path.join(category_dir, filename)
            
            os.makedirs(category_dir, exist_ok=True)
            
            try:
                print(f"   📥 Downloading: {filename}")
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                
                print(f"   ✅ Downloaded: {len(response.content)} bytes")
                downloaded_files.append({
                    'title': title,
                    'filename': filename,
                    'filepath': filepath,
                    'url': url,
                    'size': len(response.content)
                })
                
            except Exception as e:
                print(f"   ❌ Download failed: {e}")
    
    # Save download log
    if downloaded_files:
        log_df = pd.DataFrame(downloaded_files)
        log_file = f"{safe_category}_downloads.csv"
        log_df.to_csv(log_file, index=False)
        print(f"\n📊 Download log saved: {log_file}")
    
    return downloaded_files

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Download billing files for specified category')
    parser.add_argument('--category', required=True, help='Billing category to download (e.g., "Respiratory Care")')
    
    args = parser.parse_args()
    extract_billing_data(args.category)
