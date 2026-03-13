import json
from django.db import connections, settings
from core.views import logger

def test_django_lookup(msisdn):
    print(f"Testing lookup in Django for: {msisdn}")
    db_alias = 'tas_db' if 'tas_db' in settings.DATABASES else 'default'
    print(f"Using DB Alias: {db_alias}")
    
    try:
        with connections[db_alias].cursor() as cursor:
            # Check function
            cursor.execute("SELECT proname FROM pg_proc WHERE proname = 'GetSubscriberDetails';")
            print(f"Function found: {cursor.fetchone()}")

            # Call function
            print(f"Calling GetSubscriberDetails('{msisdn}')...")
            cursor.execute('SELECT * FROM "GetSubscriberDetails"(%s)', [msisdn])
            row = cursor.fetchone()
            
            if row:
                print("Result found!")
                print(f"Raw Row: {row}")
                try:
                    raw_data = row[0]
                    if isinstance(raw_data, str):
                        data = json.loads(raw_data)
                        print(f"Parsed JSON: {json.dumps(data, indent=2)}")
                    else:
                        print(f"Data type: {type(raw_data)}")
                        print(f"Data: {raw_data}")
                except Exception as e:
                    print(f"Parsing/Printing error: {e}")
            else:
                print("Result: NOT FOUND")
    except Exception as e:
        print(f"Database Error: {e}")

if __name__ == "__main__":
    test_django_lookup("919876600011")
