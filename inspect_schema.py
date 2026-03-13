import os
import sys
import django
from django.db import connections
from django.conf import settings
from dotenv import load_dotenv

# Load env vars
load_dotenv('/home/cdot/ims-tas/testing-repo-v4/testing-repo-v4/.env')

# Setup Django
sys.path.append('/home/cdot/ims-tas/testing-repo-v4/testing-repo-v4')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'office_suite.settings')
django.setup()

def inspect():
    try:
        db_alias = 'tas_db' if 'tas_db' in settings.DATABASES else 'default'
        print(f"Using Database Alias: {db_alias}")
        
        conn = connections[db_alias]
        # Check if it is postgres
        vendor = conn.vendor
        print(f"Database Vendor: {vendor}")
        
        with conn.cursor() as cursor:
            # 1. List Tables
            print("\n--- Tables in Schema 'ims' ---")
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'ims'
                ORDER BY table_name;
            """)
            tables = [row[0] for row in cursor.fetchall()]
            print(tables)
            
            # 2. Inspect Columns for each table
            for table in tables:
                print(f"\n--- Columns in {table} ---")
                cursor.execute(f"""
                    SELECT column_name, data_type 
                    FROM information_schema.columns 
                    WHERE table_schema = 'ims' AND table_name = '{table}'
                    ORDER BY ordinal_position;
                """)
                columns = cursor.fetchall()
                for col in columns:
                    print(f"{col[0]}: {col[1]}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    inspect()
