
# Stand-alone script to test AnalyticsService
import os
import django
import json
from unittest.mock import MagicMock, patch

# Setup Django Environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'office_suite.settings')
django.setup()

from core.analytics import AnalyticsService

def test_query_generation():
    print("--- Testing Analytics Service (Logic Verification) ---")

    # MOCK the database connection to avoid "table not found" errors
    # and to capture the executing SQL for verification.
    with patch('core.analytics.connections') as mock_connections:
        mock_cursor = MagicMock()
        mock_connections.__getitem__.return_value.cursor.return_value.__enter__.return_value = mock_cursor
        
        # Configure mock to return dummy data so the code proceeds
        mock_cursor.description = [('msisdn',), ('cname',), ('subs_type',)]
        mock_cursor.fetchall.return_value = [('919876543210', 'Test User', 'Prepaid')]

        # Test Case 1: Simple Filter (Pod Name)
        print("\n[Test 1] Filter by Pod Name (tas-0)")
        f1 = [{'field': 'pod_name', 'value': 'tas-0', 'op': 'eq'}]
        AnalyticsService.execute_dynamic_query(f1, limit=5)
        
        # Verify SQL
        executed_sql = mock_cursor.execute.call_args[0][0]
        params = mock_cursor.execute.call_args[0][1]
        print(f"Generated SQL: {executed_sql}")
        print(f"Params: {params}")
        
        if 'JOIN "SUBS_REGISTRATION"' in executed_sql and 'r.pod_name' in executed_sql:
            print(">> SUCCESS: Join and Condition correctly applied.")
        else:
            print(">> FAILED: Missing Join or Condition")

        # Test Case 2: Cross-Table Join (Pod + Video Telephony)
        print("\n[Test 2] Filter by Pod (tas-0) AND Video Telephony (True)")
        f2 = [
            {'field': 'pod_name', 'value': 'tas-0'},
            {'field': 'sip_vt', 'value': 'true'}
        ]
        AnalyticsService.execute_dynamic_query(f2, limit=5)
        
        executed_sql_2 = mock_cursor.execute.call_args[0][0]
        print(f"Generated SQL: {executed_sql_2}")
        
        if 'JOIN "SIP_SERVICES"' in executed_sql_2 and 'JOIN "SUBS_REGISTRATION"' in executed_sql_2:
            print(">> SUCCESS: Multiple Joins correctly applied.")
        else:
            print(">> FAILED: Missing Multiple Joins")

if __name__ == "__main__":
    test_query_generation()
