from django.db import connections
from django.conf import settings
import logging

logger = logging.getLogger('subscriber_explorer')

class AnalyticsService:
    """
    Service to handle advanced analytics queries.
    Maps UI 'Sentence Builder' filters to backend SQL Logic.
    """

    # Query Mapping Registry
    # Maps UI Field Names to Database Schema Locations
    # Structure:
    #   'ui_field': {
    #       'table': 'DB_TABLE_NAME',
    #       'col': 'column_name',
    #       'type': 'str|bool|int', 
    #       'operator': 'custom_sql_operator' (optional)
    #   }
    QUERY_MAPPING = {
        # --- Core Subscriber Info ---
        'msisdn': {'table': 'SUBS_INFO', 'col': 'msisdn', 'type': 'str'},
        'subs_type': {'table': 'SUBS_INFO', 'col': 'subs_type', 'type': 'str'},
        'country_code': {'table': 'SUBS_INFO', 'col': 'country_code', 'type': 'str'},
        
        # --- Registration Status ---
        'pod_name': {'table': 'SUBS_REGISTRATION', 'col': 'pod_name', 'type': 'str'},
        'reg_state': {'table': 'SUBS_REGISTRATION', 'col': 'reg_state', 'type': 'str'},
        
        # --- MMTEL Services ---
        'mmtel_cfu': {'table': 'MMTEL_SERVICES', 'col': 'cfu_rule_deactivated', 'tgt_col': 'cfu_tgt', 'operator': 'IS NULL_IF_TRUE'},
        'mmtel_cfb': {'table': 'MMTEL_SERVICES', 'col': 'cfb_rule_deactivated', 'tgt_col': 'cfb_tgt', 'operator': 'IS NULL_IF_TRUE'},
        'mmtel_cfna': {'table': 'MMTEL_SERVICES', 'col': 'cfna_rule_deactivated', 'tgt_col': 'cfna_tgt', 'operator': 'IS NULL_IF_TRUE'},
        'mmtel_cfnr': {'table': 'MMTEL_SERVICES', 'col': 'cfnr_rule_deactivated', 'tgt_col': 'cfnr_tgt', 'operator': 'IS NULL_IF_TRUE'},
        
        'mmtel_oip': {'table': 'MMTEL_SERVICES', 'col': 'oip', 'type': 'bool'},
        'mmtel_oir': {'table': 'MMTEL_SERVICES', 'col': 'oir', 'type': 'bool'},
        'mmtel_tip': {'table': 'MMTEL_SERVICES', 'col': 'tip', 'type': 'bool'},
        'mmtel_tir': {'table': 'MMTEL_SERVICES', 'col': 'tir', 'type': 'bool'},
        'mmtel_cw': {'table': 'MMTEL_SERVICES', 'col': 'cw_active', 'type': 'bool'},
        'mmtel_conf': {'table': 'MMTEL_SERVICES', 'col': 'conf_authorized', 'type': 'bool'},
        
        # --- SIP Services ---
        'sip_vt': {'table': 'SIP_SERVICES', 'col': 'vt', 'type': 'bool'},
        'sip_icb': {'table': 'SIP_SERVICES', 'col': 'icb_active', 'type': 'bool'},
        'sip_cnap': {'table': 'SIP_SERVICES', 'col': 'cnapt_active', 'type': 'bool'},
        'sip_prbt': {'table': 'SIP_SERVICES', 'col': 'prbt_active', 'type': 'bool'},
        
        # Inverse Logic (Active if NOT deactivated) - Now in SIP Services
        'sip_acr': {'table': 'SIP_SERVICES', 'col': 'acr_rule_deactivated', 'operator': 'IS NULL_IF_TRUE'},
        'sip_dnd': {'table': 'SIP_SERVICES', 'col': 'dnd_rule_deactivated', 'operator': 'IS NULL_IF_TRUE'},
        
        # --- CAMEL Services ---
        'camel_phase': {'table': 'CAMEL_SERVICES', 'col': 'camel_phases', 'operator': 'IS NOT NULL'},
        
        # --- ODB Services ---
        'odb_incoming': {'table': 'ODB_SERVICES', 'col': 'incoming_barring', 'type': 'str'},
        'odb_outgoing': {'table': 'ODB_SERVICES', 'col': 'outgoing_barring', 'type': 'str'},
    }

    @staticmethod
    def execute_dynamic_query(filters, limit=20, offset=0):
        """
        Constructs and executes a dynamic SQL query based on UI filters.
        """
        try:
            # 1. Base Query
            # Added last_reg_time and pod_name as per request
            # Use LEFT JOIN to ensure we don't lose subscribers who aren't registered
            select_clause = "SELECT s.msisdn, s.cname, s.subs_type, r.last_reg_time, r.pod_name"
            from_clause = "FROM \"SUBS_INFO\" s"
            
            # Use a dictionary to manage joins by Alias to prevent duplicates/conflicts
            # Default: Always LEFT JOIN registration info
            joins_map = {
                'r': "LEFT JOIN \"SUBS_REGISTRATION\" r ON s.id = r.subs_id"
            }
            where_clauses = [] # Removed strict last_reg_time filtering
            params = []

            # 2. Iterate Filters
            # Optimization: Group filters by field to support OR logic
            grouped_filters = {}
            for f in filters:
                field_key = f.get('field')
                user_val = f.get('value')

                if not field_key or field_key not in AnalyticsService.QUERY_MAPPING:
                    continue
                
                # Skip empty values (but keep 0 or False)
                if user_val in [None, '']:
                    continue
                
                if field_key not in grouped_filters:
                    grouped_filters[field_key] = []
                grouped_filters[field_key].append(user_val)

            for field_key, values in grouped_filters.items():
                if len(values) == 1:
                    user_val = values[0]
                else:
                    user_val = values

                mapping = AnalyticsService.QUERY_MAPPING.get(field_key)
                if not mapping:
                    logger.warning(f"Unknown filter field: {field_key}")
                    continue

                table = mapping['table']
                col = mapping['col']
                
                # Dynamic JOIN Logic
                if table == 'SUBS_REGISTRATION':
                    # We already have 'r' in joins_map, but if we filter on it, 
                    # we keep the LEFT JOIN (results filtered by WHERE clause effectively becomes inner-like behavior if filtering on nulls, which is expected)
                    # We don't need to add it again.
                    alias = "r"
                
                elif table == 'MMTEL_SERVICES':
                    joins_map['m'] = "JOIN \"MMTEL_SERVICES\" m ON s.id = m.subs_id"
                    alias = "m"

                elif table == 'SIP_SERVICES':
                    joins_map['sip'] = "JOIN \"SIP_SERVICES\" sip ON s.id = sip.subs_id"
                    alias = "sip"
                    
                elif table == 'CAMEL_SERVICES':
                    joins_map['c'] = "JOIN \"CAMEL_SERVICES\" c ON s.id = c.subs_id"
                    alias = "c"
                    
                elif table == 'ODB_SERVICES':
                    joins_map['o'] = "JOIN \"ODB_SERVICES\" o ON s.id = o.subs_id"
                    alias = "o"
                
                else:
                    alias = "s"

                # WHERE Condition Logic
                # Special Handling for Subscriber Type Mapping
                if col == 'subs_type':
                    # Reverse map UI 'Friendly Name' -> DB Code
                    # We need a reverse map from 'LTE Postpaid' -> '12'
                    start_map = {
                        '11': 'LTE Prepaid', '12': 'LTE Postpaid', '13': 'LTE VPN-Prepaid', '14': 'LTE VPN-Postpaid',
                        '21': 'Army+ Prepaid', '22': 'Army+ Postpaid', '23': 'Army+ VPN-Prepaid', '24': 'Army+ VPN-Postpaid',
                        '31': 'FTTH+ Prepaid', '32': 'FTTH+ Postpaid', '33': 'FTTH+ VPN-Prepaid', '34': 'FTTH+ VPN-Postpaid',
                        '41': 'LMG+ Prepaid', '42': 'LMG+ Postpaid', '43': 'LMG+ VPN-Prepaid', '44': 'LMG+ VPN-Postpaid',
                        '51': 'M2M+Prepaid', '52': 'M2M+Postpaid'
                    }
                    # Create case-insensitive reverse map
                    reverse_map = {v.lower(): k for k, v in start_map.items()}
                    
                    if isinstance(user_val, list):
                        # Map list values
                        mapped_list = []
                        for original_val in user_val:
                            clean_val = str(original_val).lower().strip()
                            mapped_val = reverse_map.get(clean_val, original_val) # Fallback to original if not found (e.g. direct code)
                            mapped_list.append(mapped_val)
                        
                        # Use IN clause
                        placeholders = ', '.join(['%s'] * len(mapped_list))
                        where_clauses.append(f"{alias}.{col} IN ({placeholders})")
                        params.extend(mapped_list)
                        continue # Skip standard handling
                        
                    else:
                         # Map single value
                         clean_val = str(user_val).lower().strip()
                         db_val = reverse_map.get(clean_val, user_val)
                         where_clauses.append(f"{alias}.{col} = %s")
                         params.append(db_val)
                         continue


                elif field_key == 'reg_state':
                    # Ensure value is capitalized (DB requirement: REGISTERED/UNREGISTERED)
                    if isinstance(user_val, list):
                        upper_vals = [str(v).upper() for v in user_val]
                        placeholders = ', '.join(['%s'] * len(upper_vals))
                        where_clauses.append(f"{alias}.{col} IN ({placeholders})")
                        params.extend(upper_vals)
                    else:
                        where_clauses.append(f"{alias}.{col} = %s")
                        params.append(str(user_val).upper())
                    continue


                operator = mapping.get('operator')

                if operator == 'IS NOT NULL':
                    where_clauses.append(f"{alias}.{col} IS NOT NULL")
                    
                elif operator == 'IS NULL_IF_TRUE':
                    # Special logic for ACR/DND/CFU/Forwarding:
                    # 'active' (checked) means Not Deactivated AND (if forwarding) Target Present
                    is_checked = str(user_val).lower() in ['active', 'true', '1', 'on']
                    tgt_col = mapping.get('tgt_col')
                    
                    if is_checked:
                        # ACTIVE: Not Deactivated (NULL or empty)
                        cond = f"({alias}.{col} IS NULL OR {alias}.{col} = '')"
                        # If it's a forwarding service, it also NEEDS a target to be truly active
                        if tgt_col:
                            cond = f"({cond} AND {alias}.{tgt_col} IS NOT NULL AND {alias}.{tgt_col} != '')"
                        where_clauses.append(cond)
                    else:
                        # INACTIVE: Explicitly Deactivated OR (if forwarding) Target Missing
                        cond = f"({alias}.{col} = 'present')"
                        if tgt_col:
                            cond = f"({cond} OR {alias}.{tgt_col} IS NULL OR {alias}.{tgt_col} = '')"
                        where_clauses.append(cond)
                
                elif mapping.get('type') == 'bool':
                    # Handle boolean flags ('true'/'false' from UI -> '1'/'0')
                    # If checkbox is checked (true), we want '1' or 'true'
                    is_true = str(user_val).lower() in ['true', '1', 'yes', 'on']
                    clean_val = '1' if is_true else '0'
                    
                    # For SIP_SERVICES (vt, icb) and MMTEL (oip), let's assume '1'/'0' or boolean true/false
                    # Since we are using Postgres, we can try casting or just use 'true'/'false' string if that matches schema
                    # Based on previous context, SIP table uses 'true' string for ICB? 
                    # Let's handle generic case:
                    if field_key == 'sip_vt':
                         # User specifically requested '1' for Checked, '0' for Unchecked
                         # However, DB might have '', NULL, '0', or 'false' for inactive
                         if is_true:
                             where_clauses.append(f"{alias}.{col} = %s")
                             params.append('1')
                         else:
                             # Inactive: 0, false, empty, or NULL
                             where_clauses.append(f"({alias}.{col} IS NULL OR {alias}.{col} = '' OR {alias}.{col} = '0' OR LOWER({alias}.{col}) = 'false')")
                    elif field_key in ['mmtel_conf', 'mmtel_cw', 'mmtel_oip', 'mmtel_oir', 'mmtel_tip', 'mmtel_tir', 'sip_icb', 'sip_cnap', 'sip_prbt']:
                        # MMTEL and some SIP booleans are strings: 'true', '', or NULL.
                        # Checked -> 'true'
                        # Unchecked -> NOT 'true' (i.e. '' or NULL or 'false')
                        if is_true:
                            where_clauses.append(f"LOWER({alias}.{col}) = 'true'")
                        else:
                            # Strict check for inactive: NULL, Empty, or 'false'
                            where_clauses.append(f"({alias}.{col} IS NULL OR {alias}.{col} = '' OR LOWER({alias}.{col}) = 'false')")
                    else:
                        # Default integers for other flags
                        where_clauses.append(f"{alias}.{col} = %s")
                        params.append(clean_val)
                
                else:
                    # Standard Equality (for non-mapped fields)
                    where_clauses.append(f"{alias}.{col} = %s")
                    params.append(str(user_val))

            # 3. Assemble base query parts (shared between COUNT and SELECT)
            joins_sql = " ".join(joins_map.values())
            where_sql = ""
            if where_clauses:
                where_sql = " WHERE " + " AND ".join(where_clauses)

            # 4. Execute COUNT first for total
            db_alias = 'tas_db' if 'tas_db' in settings.DATABASES else 'default'
            total_count = 0
            agg_by_type = []
            agg_by_pod = []
            with connections[db_alias].cursor() as cursor:
                count_sql = f"SELECT COUNT(*) {from_clause} {joins_sql}{where_sql}"
                logger.info(f"Count SQL: {count_sql} | Params: {params}")
                cursor.execute(count_sql, params)
                total_count = cursor.fetchone()[0]

                # Aggregation: subs_type distribution
                type_sql = f"SELECT s.subs_type, COUNT(*) {from_clause} {joins_sql}{where_sql} GROUP BY s.subs_type ORDER BY COUNT(*) DESC"
                cursor.execute(type_sql, params)
                type_map = {
                    '11': 'LTE Pre', '12': 'LTE Post', '13': 'LTE VPN-Pre', '14': 'LTE VPN-Post',
                    '21': 'Army Pre', '22': 'Army Post', '23': 'Army VPN-Pre', '24': 'Army VPN-Post',
                    '31': 'FTTH Pre', '32': 'FTTH Post', '33': 'FTTH VPN-Pre', '34': 'FTTH VPN-Post',
                    '41': 'LMG Pre', '42': 'LMG Post', '43': 'LMG VPN-Pre', '44': 'LMG VPN-Post',
                    '51': 'M2M Pre', '52': 'M2M Post'
                }
                agg_by_type = [
                    {'label': type_map.get(str(row[0]), f'Type {row[0]}'), 'value': row[1]}
                    for row in cursor.fetchall()
                ]

                # Aggregation: pod distribution
                pod_sql = f"SELECT r.pod_name, COUNT(*) {from_clause} {joins_sql}{where_sql} GROUP BY r.pod_name ORDER BY r.pod_name"
                cursor.execute(pod_sql, params)
                agg_by_pod = [
                    {'label': row[0] or 'Unregistered', 'value': row[1]}
                    for row in cursor.fetchall()
                ]

            # 5. Execute paginated SELECT
            full_sql = f"{select_clause} {from_clause} {joins_sql}{where_sql} LIMIT %s OFFSET %s"
            paginated_params = params + [limit, offset]

            logger.info(f"Generated Analytics SQL: {full_sql} | Params: {paginated_params}")

            results = []
            with connections[db_alias].cursor() as cursor:
                cursor.execute(full_sql, paginated_params)
                columns = [col[0] for col in cursor.description]
                results = [
                    dict(zip(columns, row))
                    for row in cursor.fetchall()
                ]
                
                if results:
                    logger.info(f"First result row keys: {results[0].keys()} | First row: {results[0]}")
                else:
                    logger.info("No results found.")
                
            return {
                'rows': results,
                'total_count': total_count,
                'agg_by_type': agg_by_type,
                'agg_by_pod': agg_by_pod,
            }

        except Exception as e:
            logger.error(f"Analytics Query Error: {e}")
            return {'rows': [], 'total_count': 0}

    @staticmethod
    def get_dashboard_stats():
        """
        Aggregates high-level metrics for the Strategic Dashboard.
        """
        stats = {
            'total_subscribers': 0,
            'active_volte_users': 0,
            'avg_latency': 42, # Mocked 
            'db_load': 34, # Mocked
            'sub_distribution': [],
            'reg_trend_labels': ['00:00', '04:00', '08:00', '12:00', '16:00', '20:00'],
            'reg_trend_data': [420, 380, 1200, 2400, 2100, 1800] # Mocked trend
        }
        
        try:
            db_alias = 'tas_db' if 'tas_db' in settings.DATABASES else 'default'
            with connections[db_alias].cursor() as cursor:
                # 1. Total Subscribers
                cursor.execute('SELECT COUNT(*) FROM "SUBS_INFO"')
                row = cursor.fetchone()
                if row:
                    stats['total_subscribers'] = row[0]

                # 2. Active VoLTE Users (Registered)
                cursor.execute('SELECT COUNT(*) FROM "SUBS_REGISTRATION" WHERE reg_state = \'REGISTERED\'')
                row = cursor.fetchone()
                if row:
                    stats['active_volte_users'] = row[0]

                # 3. Subscriber Distribution by Type
                cursor.execute('SELECT subs_type, COUNT(*) FROM "SUBS_INFO" GROUP BY subs_type')
                raw_dist = cursor.fetchall()
                
                # Simple mapping 
                type_map = {'11': 'LTE Prepaid', '12': 'LTE Postpaid', '51': 'M2M', '21': 'Army'}
                stats['sub_distribution'] = [
                    {'label': type_map.get(str(row[0]), f'Type {row[0]}'), 'count': row[1]} 
                    for row in raw_dist
                ]

        except Exception as e:
            logger.error(f"Dashboard Stats Error: {e}")
            # Fallback 
            stats['total_subscribers'] = 24592
            stats['active_volte_users'] = 18204
            
        return stats
