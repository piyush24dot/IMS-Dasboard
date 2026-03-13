import os
import django
from django.conf import settings
import logging

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'office_suite.settings')
django.setup()

# Configure logger to output to console for this script
logging.basicConfig(level=logging.INFO)

from core.analytics import AnalyticsService

def check_vt_values():
    print("Testing AnalyticsService.execute_dynamic_query...")
    
    # Simulate a query that should return results
    filters = [{'field': 'pod_name', 'value': 'tas-0'}]
    
    try:
        results = AnalyticsService.execute_dynamic_query(filters)
        print(f"\nReturned {len(results)} rows.")
        if results:
            print(f"First Row Keys: {results[0].keys()}")
            print(f"First Row Data: {results[0]}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_vt_values()
