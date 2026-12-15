# Data processing pipeline
import json
from typing import List, Dict

def process_records(raw_data: str) -> List[Dict]:
    """Parse JSON and transform records."""
    data = json.loads(raw_data)
    results = []
    
    for record in data:
        processed = {
            'id': record['id'],
            'name': record['name'].upper(),
            'amount': float(record['price']) * 1.1,  # 10% markup
            'active': record.get('active', True)
        }
        results.append(processed)
    
    return results

def filter_active(records: List[Dict]) -> List[Dict]:
    """Filter to active records only."""
    return [r for r in records if r['active']]

def calculate_total(records: List[Dict]) -> float:
    """Sum all amounts."""
    total = 0
    for record in records:
        total = total + record['amount']
    return total
