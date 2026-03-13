import os
import json
import psycopg2
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_lookup(msisdn):
    print(f"Testing lookup for: {msisdn}")
    try:
        conn = psycopg2.connect(
            dbname=os.getenv('DB_NAME'),
            user=os.getenv('DB_USER'),
            password=os.getenv('DB_PASSWORD'),
            host=os.getenv('DB_HOST'),
            port=os.getenv('DB_PORT'),
            options=f"-c search_path={os.getenv('DB_SCHEMA', 'ims')}"
        )
        cursor = conn.cursor()
        
        # Test 1: Check if function exists
        print("\n--- Checking function signature ---")
        cursor.execute("""
            SELECT proname, proargtypes 
            FROM pg_proc 
            WHERE proname = 'GetSubscriberDetails';
        """)
        funcs = cursor.fetchall()
        print(f"Found functions: {funcs}")

        # Test 2: Call function with msisdn
        print(f"\n--- Calling GetSubscriberDetails('{msisdn}') ---")
        cursor.execute('SELECT * FROM "GetSubscriberDetails"(%s)', [msisdn])
        row = cursor.fetchone()
        
        if row:
            print("Result found!")
            print(f"Raw Row: {row}")
            try:
                data = json.loads(row[0]) if isinstance(row[0], str) else row[0]
                print(f"Parsed JSON: {json.dumps(data, indent=2)}")
            except Exception as e:
                print(f"JSON Parsing Error: {e}")
        else:
            print("Result: NOT FOUND")

        # Test 3: Check raw tables if NOT FOUND
        if not row:
            print("\n--- Checking raw SUBS_INFO table ---")
            cursor.execute("SELECT * FROM \"SUBS_INFO\" WHERE msisdn = %s", [msisdn])
            raw_row = cursor.fetchone()
            if raw_row:
                print(f"Found in raw table: {raw_row}")
                print("Suggestion: The stored function might have an internal filter or join that is failing.")
            else:
                print("Not found in raw SUBS_INFO table either.")

        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    # Testing both known failing and the one user provided
    test_lookup("919876600011")
