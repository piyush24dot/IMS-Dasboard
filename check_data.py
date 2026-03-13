
import os
import django
from django.db import connections

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "office_suite.settings")
django.setup()

db_alias = 'tas_db' if 'tas_db' in connections else 'default'
print(f"Using DB Alias: {db_alias}")
print(f"DB Engine: {connections[db_alias].settings_dict['ENGINE']}")

with connections[db_alias].cursor() as cursor:
    try:
        cursor.execute('SELECT count(*) FROM "SUBS_INFO"')
        total = cursor.fetchone()[0]
        print(f"Total Subscribers: {total}")
        
        cursor.execute('SELECT count(*) FROM "SUBS_REGISTRATION"')
        reg_rows = cursor.fetchone()[0]
        print(f"Registration Rows: {reg_rows}")
        
        cursor.execute('SELECT count(*) FROM "SUBS_REGISTRATION" WHERE last_reg_time IS NOT NULL AND last_reg_time != \'\'')
        valid_times = cursor.fetchone()[0]
        print(f"Rows with Valid Time: {valid_times}")
        
    except Exception as e:
        print("Error querying data:", e)
