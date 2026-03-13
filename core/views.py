from django.shortcuts import render, redirect
from django.urls import reverse_lazy, reverse
from django.http import JsonResponse
from django.db import connection
import os
import subprocess
from django.views.generic.edit import FormView, CreateView
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.conf import settings
from .forms import SignUpForm, ForgotPasswordForm, OTPVerifyForm, ResetPasswordForm
from .models import PasswordResetOTP
from .utils import generate_otp
from django.contrib import messages
from django.contrib import messages
import random
import json
import logging
from datetime import datetime, timedelta
from django.db import connections

# Configure custom logger for subscriber queries
logger = logging.getLogger('subscriber_explorer')
logger.setLevel(logging.INFO)

log_file_path = os.path.join(settings.BASE_DIR, 'logs/subscriber_queries.log')
os.makedirs(os.path.dirname(log_file_path), exist_ok=True)
fh = logging.FileHandler(log_file_path)

formatter = logging.Formatter('%(asctime)s - %(message)s')
fh.setFormatter(formatter)
logger.addHandler(fh)

# Create your views here.

class SignUpView(CreateView):
    form_class = SignUpForm
    success_url = reverse_lazy('login')
    template_name = 'registration/signup.html'

def get_kubectl_data(command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            return result.stdout
    except Exception:
        pass
    return None

def fetch_tas_pods_data():
    # Attempt to fetch live data for pods labeled with app=tas
    # We'll use multiple commands to piece together the full picture
    TAS_NS = os.environ.get('TAS_NAMESPACE', 'tas')
    
    # 1. Get Pod Info (status, node, ip)
    pods_raw = get_kubectl_data(['kubectl', 'get', 'pods', '-n', TAS_NS, '-l', 'statefulset.kubernetes.io/pod-name', '-o', 'wide', '--no-headers'])
    
    # 2. Get Metrics (CPU, Memory)
    metrics_raw = get_kubectl_data(['kubectl', 'top', 'pods', '-n', TAS_NS, '-l', 'statefulset.kubernetes.io/pod-name', '--no-headers'])
    
    # 3. Get Node Statuses
    # Output format: NAME, STATUS, ROLES, AGE, VERSION, INTERNAL-IP, EXTERNAL-IP, OS-IMAGE, KERNEL-VERSION, CONTAINER-RUNTIME
    nodes_raw = get_kubectl_data(['kubectl', 'get', 'nodes', '--no-headers'])
    
    node_status_map = {}
    if nodes_raw:
        for line in nodes_raw.strip().split('\n'):
            parts = line.split()
            if len(parts) >= 2:
                node_status_map[parts[0]] = parts[1]

    metrics_map = {}
    if metrics_raw:
        for line in metrics_raw.strip().split('\n'):
            parts = line.split()
            if len(parts) >= 3:
                metrics_map[parts[0]] = {'cpu': parts[1], 'memory': parts[2]}

    processed_pods = []
    
    if pods_raw:
        import re
        for line in pods_raw.strip().split('\n'):
            parts = line.split()
            # kubectl get pods -o wide columns: NAME, READY, STATUS, RESTARTS, AGE, IP, NODE...
            if len(parts) >= 7:
                name = parts[0]
                status = parts[2]
                
                # Parse Restarts and Last Restart
                # Format could be "67" or "67 (13s ago)"
                restarts_raw = parts[3]
                last_restart = "Never"
                restart_count = restarts_raw
                
                # Check for detailed restart info in the full line if parts split incorrectly
                # or if it was joined. Since we split by whitespace, "(13s ago)" might be multiple parts.
                # Let's find the restart index and look ahead.
                full_line = line
                restart_match = re.search(r'(\d+)\s+\((.*?)\)', full_line)
                if restart_match:
                    restart_count = restart_match.group(1)
                    last_restart = restart_match.group(2)
                
                uptime = parts[4] # AGE column
                pod_ip = parts[5]
                node_name = parts[6]
                
                pod_metrics = metrics_map.get(name, {'cpu': '0m', 'memory': '0Mi'})
                node_status = node_status_map.get(node_name, 'Unknown')
                
                # Calculate numeric percentages for gauges
                cpu_val = pod_metrics['cpu']
                cpu_percent = 15 # default
                if 'm' in cpu_val:
                    try:
                        val = int(cpu_val.replace('m', ''))
                        cpu_percent = min(100, max(5, int(val / 10)))
                    except: pass
                
                mem_val = pod_metrics['memory']
                mem_percent = 20 # default
                if 'Mi' in mem_val:
                    try:
                        val = int(mem_val.replace('Mi', ''))
                        mem_percent = min(100, max(5, int(val / 10)))
                    except: pass

                processed_pods.append({
                    "name": name,
                    "status": status,
                    "restarts": restart_count,
                    "last_restart": last_restart,
                    "uptime": uptime,
                    "ip": pod_ip,
                    "node": node_name,
                    "node_status": node_status,
                    "cpu": cpu_val,
                    "cpu_percent": cpu_percent,
                    "memory": mem_val,
                    "mem_percent": mem_percent,
                    "namespace": "tas"
                })
    
    # Fallback to Mock Data if no real pods found (for demo/dev)
    if not processed_pods:
        import random
        processed_pods = [
            {"name": "tas-0", "status": "Running", "restarts": "67", "last_restart": "13s ago", "uptime": "5h18m", "ip": "10.244.1.23", "node": "node-01", "node_status": "Ready", "cpu": f"{random.randint(100, 150)}m", "cpu_percent": random.randint(10, 15), "memory": f"{random.randint(250, 260)}Mi", "mem_percent": random.randint(20, 26), "namespace": "tas"},
            {"name": "tas-1", "status": "Running", "restarts": "67", "last_restart": "58s ago", "uptime": "5h18m", "ip": "10.244.1.24", "node": "node-02", "node_status": "Ready", "cpu": f"{random.randint(400, 500)}m", "cpu_percent": random.randint(40, 50), "memory": f"{random.randint(500, 520)}Mi", "mem_percent": random.randint(48, 52), "namespace": "tas"},
            {"name": "tas-2", "status": "Pending", "restarts": "0", "last_restart": "Never", "uptime": "2m", "ip": "Pending", "node": "-", "node_status": "-", "cpu": "0m", "cpu_percent": 0, "memory": "0Mi", "mem_percent": 0, "namespace": "tas"},
            {"name": "tas-3", "status": "Running", "restarts": "0", "last_restart": "Never", "uptime": "12d", "ip": "10.244.1.25", "node": "node-01", "node_status": "Ready", "cpu": f"{random.randint(80, 100)}m", "cpu_percent": random.randint(8, 10), "memory": "128Mi", "mem_percent": 12, "namespace": "tas"},
        ]
        
    return processed_pods
        
    return processed_pods

@login_required
def home(request):
    pods = fetch_tas_pods_data()
    
    context = {
        "pods": pods,
        "total_pods": len(pods),
        "running_pods": sum(1 for p in pods if p['status'] == 'Running'),
        # Any pod not running is considered an issue/alert for this dashboard
        "failed_pods": sum(1 for p in pods if p['status'] != 'Running'),
        "app_name": "TAS (Telephony Application Server)"
    }
    return render(request, 'core/home.html', context)

@login_required
def pods_view(request):
    pods = fetch_tas_pods_data()
    context = {
        "pods": pods,
        "total_pods": len(pods),
        "running_pods": sum(1 for p in pods if p['status'] == 'Running'),
        "failed_pods": sum(1 for p in pods if p['status'] != 'Running'),
        "active_nav": "pods"
    }
    return render(request, 'core/pods.html', context)

@login_required
def subscribers_view(request):
    query = request.GET.get('q', '').strip()
    recent_searches = request.session.get('recent_searches', [])

    # Phase 2: Mock Subscriber Data
    subscriber = None
    if query:
        # Check if query already exists in recent_searches (and update history)
        recent_searches = [item for item in recent_searches if item.get('query') != query]
        
        # Database Integration (Phase 16)
        subscriber = None
        db_alias = 'tas_db' if 'tas_db' in settings.DATABASES else 'default'
        
        try:
            with connections[db_alias].cursor() as cursor:
                # Call the stored function: SELECT * FROM "GetSubscriberDetails"(%s)
                cursor.execute('SELECT * FROM "GetSubscriberDetails"(%s)', [query])
                row = cursor.fetchone()
                
                if row:
                    # Assuming the function returns a JSON string or the fields in a specific order
                    # For this implementation, we log the raw result
                    logger.info(f"Query: {query} | Result: {row}")
                    
                    # If the result is a JSON string (common for such functions), parse it
                    # Otherwise, map the columns. We'll attempt to parse if it's a string.
                    raw_data = row[0]
                    if isinstance(raw_data, str):
                        try:
                            raw_json = json.loads(raw_data)
                        except json.JSONDecodeError:
                            raw_json = None
                    else:
                        raw_json = raw_data

                    if raw_json and isinstance(raw_json, dict):
                        # Flatten the structure for the existing template context
                        subs_info = raw_json.get('subs_info', {})
                        mmtel_p = raw_json.get('mmtel_profile', {})
                        sip_p = raw_json.get('sip_profile', {})
                        vas_p = raw_json.get('vas_profile', {})
                        camel_p = raw_json.get('camel_profile', {})
                        registrations = raw_json.get('registrations', [])
                        reg = registrations[0] if registrations else {}

                        # Helper for MMTEL target fields
                        def get_mmtel_target(profile, prefix):
                            tgt = profile.get(f'{prefix}_tgt', '')
                            is_deactivated = profile.get(f'{prefix}_rule_deactivated') == 'present'
                            
                            # Active only if NOT deactivated AND target exists
                            if is_deactivated or not tgt:
                                return '', 'INACTIVE'
                            
                            return tgt, 'ACTIVE'

                        cfu_val, cfu_status = get_mmtel_target(mmtel_p, 'cfu')
                        cfb_val, cfb_status = get_mmtel_target(mmtel_p, 'cfb')
                        cfna_val, cfna_status = get_mmtel_target(mmtel_p, 'cfna')
                        cfnr_val, cfnr_status = get_mmtel_target(mmtel_p, 'cfnr')
                        cfnrd_val, cfnrd_status = get_mmtel_target(sip_p, 'cfnrd')

                        # Subscriber type mapping
                        sub_type_val = str(subs_info.get('subs_type', ''))
                        sub_type_map = {
                            '11': 'lte+ prepaid', '12': 'lte+ postpaid', '13': 'lte+ VPN-prepaid', '14': 'lte+ VPN-postpaid',
                            '21': 'army+ prepaid', '22': 'army+ postpaid', '23': 'army+ VPN-prepaid', '24': 'army+ VPN-postpaid',
                            '31': 'FTTH+ prepaid', '32': 'FTTH+ postpaid', '33': 'FTTH+ VPN-prepaid', '34': 'FTTH+ VPN-postpaid',
                            '41': 'LMG+ prepaid', '42': 'LMG+ postpaid', '43': 'LMG+ VPN-prepaid', '44': 'LMG+ VPN-postpaid',
                            '51': 'M2M+prepaid', '52': 'M2M+postpaid'
                        }
                        sub_type_friendly = sub_type_map.get(sub_type_val, sub_type_val if sub_type_val else 'N/A')

                        subscriber = {
                            'cname': subs_info.get('cname', 'Unknown'),
                            'msisdn': subs_info.get('msisdn', query),
                            'imsi': raw_json.get('imsi', 'N/A'),
                            'operator_id': subs_info.get('opr_id') if subs_info.get('opr_id') else 'N/A',
                            'area_code': subs_info.get('area_code') if subs_info.get('area_code') else 'N/A',
                            'country_code': subs_info.get('country_code') if subs_info.get('country_code') else 'N/A',
                            'context_id': raw_json.get('subscriber_id', 'N/A'),
                            'sub_type': sub_type_friendly,
                            'reg_status': reg.get('reg_state', 'NOT REGISTERED'),
                            'last_reg_time': reg.get('last_reg_time', 'N/A'),
                            'pod_node': reg.get('pod_name', 'OFFLINE'),
                            
                            # MMTEL Features
                            'mmtel_features': [
                                {'label': 'Call Forwarding Unconditional (CFU)', 'val': cfu_val, 'status': cfu_status, 'is_forwarding': True},
                                {'label': 'Call Forwarding Busy (CFB)', 'val': cfb_val, 'status': cfb_status, 'is_forwarding': True},
                                {'label': 'Call Forwarding No Answer (CFNA)', 'val': cfna_val, 'status': cfna_status, 'is_forwarding': True},
                                {'label': 'Call Forwarding No Reply (CFNR)', 'val': cfnr_val, 'status': cfnr_status, 'is_forwarding': True},
                                {'label': 'Originating Identification Presentation (OIP)', 'val': '', 'status': 'ACTIVE' if mmtel_p.get('oip') == 'true' else 'INACTIVE'},
                                {'label': 'Originating Identification Restriction (OIR)', 'val': '', 'status': 'ACTIVE' if mmtel_p.get('oir') == 'true' else 'INACTIVE'},
                                {'label': 'Terminating Identification Presentation (TIP)', 'val': '', 'status': 'ACTIVE' if mmtel_p.get('tip') == 'true' else 'INACTIVE'},
                                {'label': 'Terminating Identification Restriction (TIR)', 'val': '', 'status': 'ACTIVE' if mmtel_p.get('tir') == 'true' else 'INACTIVE'},
                                {'label': 'Call Waiting (CW)', 'val': '', 'status': 'ACTIVE' if mmtel_p.get('cw_active') == 'true' else 'INACTIVE'},
                                {'label': 'Conference (CONF)', 'val': '', 'status': 'ACTIVE' if mmtel_p.get('conf_authorized') == 'true' else 'INACTIVE'},
                            ],
                            
                            # SIP Features
                            'sip_features': [
                                {'label': 'Video Telephony (VT)', 'val': '', 'status': 'ACTIVE' if sip_p.get('vt') == '1' else 'INACTIVE'},
                                {'label': 'Incoming Call Barring (ICB)', 'val': '', 'status': 'ACTIVE' if sip_p.get('icb_active') == 'true' else 'INACTIVE'},
                                {'label': 'Blacklist Allow (BL_ALLOW)', 'val': '', 'status': 'ACTIVE' if sip_p.get('bl_allow') == 'true' else 'INACTIVE'},
                                {'label': 'Whitelist Allow (WL_ALLOW)', 'val': '', 'status': 'ACTIVE' if sip_p.get('wl_allow') == 'true' else 'INACTIVE'},
                                {'label': 'PRBT Active', 'val': sip_p.get('prbt_tgt', '') if sip_p.get('prbt_tgt') and sip_p.get('prbt_tgt') != 'present' else '', 'status': 'ACTIVE' if sip_p.get('prbt_active') == 'true' else 'INACTIVE', 'is_forwarding': True},
                                {'label': 'Anonymous Call Rejection (ACR)', 'val': '', 'status': 'INACTIVE' if sip_p.get('acr_rule_deactivated') == 'present' else 'ACTIVE'},
                                {'label': 'Do Not Disturb (DND)', 'val': '', 'status': 'INACTIVE' if sip_p.get('dnd_rule_deactivated') == 'present' else 'ACTIVE'},
                                {'label': 'Calling Name Presentation (CNAP)', 'val': '', 'status': 'ACTIVE' if sip_p.get('cnapt_active') == 'true' else 'INACTIVE'},
                            ],
                            
                            # VAS Features
                            'vas_features': [
                                {'label': 'Missed Call Alert (MCA)', 'val': vas_p.get('mca_number', '') if vas_p.get('mca_number') else '', 'status': 'ACTIVE' if vas_p.get('vas_active') == 'true' else 'INACTIVE', 'is_forwarding': True},
                            ],
                            
                            # CAMEL Features
                            'camel_features': [
                                {'label': 'CAMEL Phases', 'val': camel_p.get('camel_phases', ''), 'status': 'ACTIVE' if camel_p.get('service_key') else 'INACTIVE'},
                                {'label': 'GSM SCF Address', 'val': camel_p.get('gsm_scf_address', ''), 'status': 'PROVISIONED' if camel_p.get('gsm_scf_address') else 'INACTIVE'},
                            ],

                            # IMS ODB Features
                            'odb_features': [
                                {
                                    'label': 'Incoming Barring', 
                                    'val': str(raw_json.get('odb_profile', {}).get('incoming_barring', '')),
                                    'desc': {
                                        '0': 'Barred',
                                        '1': 'Barred when roaming outside HPLMN'
                                    }.get(str(raw_json.get('odb_profile', {}).get('incoming_barring', '')), 'Not Barred'),
                                    'status': 'ACTIVE' if str(raw_json.get('odb_profile', {}).get('incoming_barring', '')) in ['0', '1'] else 'INACTIVE'
                                },
                                
                                {
                                    'label': 'Outgoing Barring', 
                                    'val': str(raw_json.get('odb_profile', {}).get('outgoing_barring', '')),
                                    'desc': {
                                        '0': 'Barred',
                                        '1': 'International Barred',
                                        '2': 'Intl Barred except to Home PLMN',
                                        '3': 'Barred when roaming outside HPLMN'
                                    }.get(str(raw_json.get('odb_profile', {}).get('outgoing_barring', '')), 'Not Barred'),
                                    'status': 'ACTIVE' if str(raw_json.get('odb_profile', {}).get('outgoing_barring', '')) in ['0', '1', '2', '3'] else 'INACTIVE'
                                },
                            ]
                        }
                else:
                    logger.info(f"Query: {query} | Result: NOT FOUND")
        except Exception as e:
            logger.error(f"Database Error during GetSubscriberDetails: {str(e)}")
            
        # Add new entry to history if found
        if subscriber:
            new_entry = {
                'query': query,
                'name': subscriber.get('cname', 'Unknown'),
                'timestamp': datetime.now().strftime("%H:%M")
            }
            recent_searches.insert(0, new_entry)
            recent_searches = recent_searches[:5]
            request.session['recent_searches'] = recent_searches
    
    # Fetch Pods for Filter Dropdown (using existing fallback logic)
    pods_data = fetch_tas_pods_data()
    pod_list = [p['name'] for p in pods_data]

    context = {
        "active_nav": "subscribers",
        "query": query,
        "recent_searches": recent_searches,
        "subscriber": subscriber,
        "pod_list": pod_list
    }
    
    if request.headers.get('HX-Request'):
        return render(request, 'core/partials/subscriber_grid_partial.html', context)
        
    return render(request, 'core/subscribers.html', context)

@login_required
def get_pod_stats_api(request):
    pods = fetch_tas_pods_data()
    return JsonResponse({'pods': pods})

@login_required
def test_db_connection(request):
    """
    API to test database connectivity by listing tables.
    Improved version with direct SQL query for better visibility.
    """
    from django.db import connections
    context = {}
    db_alias = 'tas_db' if 'tas_db' in settings.DATABASES else 'default'
    
    try:
        conn = connections[db_alias]
        schema = os.environ.get('DB_SCHEMA', 'public') if db_alias == 'tas_db' else 'public'
        
        # First try direct SQL query for better detail
        with conn.cursor() as cursor:
            if settings.DATABASES[db_alias]['ENGINE'].endswith('postgresql'):
                cursor.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = %s
                    ORDER BY table_name;
                """, [schema])
                tables = [row[0] for row in cursor.fetchall()]
            else:
                # Fallback for SQLite or others
                tables = conn.introspection.table_names()
        
        db_engine = settings.DATABASES[db_alias]['ENGINE'].split('.')[-1]
        
        context = {
            'status': 'success',
            'message': f'Connected to {db_alias} (schema: {schema}) successfully!',
            'engine': db_engine,
            'tables': tables,
            'table_count': len(tables),
            'schema': schema
        }
    except Exception as e:
        logger.error(f"Database Connection Diagnostic Failed for {db_alias}: {str(e)}", exc_info=True)
        context = {
            'status': 'error',
            'message': f"DB Error: {str(e)}"
        }
    
    return render(request, 'core/partials/db_test_result.html', context)



@login_required
def node_monitor(request):
    try:
        # Run kubectl command
        result = subprocess.run(
            ['kubectl', 'get', 'nodes', '-A', '-o', 'wide'],
            capture_output=True,
            text=True,
            timeout=10
        )
        output = result.stdout if result.returncode == 0 else result.stderr
        
        # If output is empty but return code is 0, provide a helper message
        if not output and result.returncode == 0:
            output = "No nodes found or command returned empty output."
            
    except Exception as e:
        output = f"Error executing kubectl: {str(e)}"

    return render(request, 'core/node_monitor.html', {'output': output})

class ForgotPasswordView(FormView):
    template_name = 'core/forgot_password.html'
    form_class = ForgotPasswordForm
    success_url = reverse_lazy('verify_otp')

    def form_valid(self, form):
        email = form.cleaned_data['email']
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            # Don't reveal user existence, but for this demo we can just fail silently or show generic message
            messages.info(self.request, "If that email exists, we sent an OTP.")
            return super().form_valid(form)

        # Generate and Save OTP
        otp_code = generate_otp()
        PasswordResetOTP.objects.create(user=user, otp_code=otp_code)

        # Send Email
        send_mail(
            'Password Reset OTP',
            f'Your OTP is: {otp_code}',
            'noreply@ims-dashboard.com',
            [email],
            fail_silently=False,
        )
        
        # Store email in session for next step
        self.request.session['reset_email'] = email
        return super().form_valid(form)

class VerifyOTPView(FormView):
    template_name = 'core/verify_otp.html'
    form_class = OTPVerifyForm
    success_url = reverse_lazy('reset_password')

    def form_valid(self, form):
        otp_input = form.cleaned_data['otp_code']
        email = self.request.session.get('reset_email')
        
        if not email:
            return redirect('forgot_password')

        try:
            user = User.objects.get(email=email)
            # Check latest OTP
            otp_obj = PasswordResetOTP.objects.filter(user=user).order_by('-created_at').first()
            
            if otp_obj and otp_obj.otp_code == otp_input and otp_obj.is_valid():
                # OTP Valid
                self.request.session['reset_allowed'] = True
                return super().form_valid(form)
            else:
                form.add_error('otp_code', 'Invalid or expired OTP.')
                return self.form_invalid(form)

        except User.DoesNotExist:
            return redirect('forgot_password')

class ResetPasswordView(FormView):
    template_name = 'core/reset_password.html'
    form_class = ResetPasswordForm
    success_url = reverse_lazy('login')

    def dispatch(self, request, *args, **kwargs):
        if not request.session.get('reset_allowed'):
            return redirect('forgot_password')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        email = self.request.session.get('reset_email')
        user = User.objects.get(email=email)
        
        new_pass = form.cleaned_data['new_password']
        user.set_password(new_pass)
        user.save()
        
        # Clean session
        del self.request.session['reset_email']
        del self.request.session['reset_allowed']
        
        messages.success(self.request, "Password reset successful. Please login.")
        return super().form_valid(form)
@login_required
def analytics_query_builder(request):
    """
    API Endpoint for the Sentence Builder.
    Expects JSON: { "filters": [...] }
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    try:
        data = json.loads(request.body)
        filters = data.get('filters', [])
        page = max(int(data.get('page', 1)), 1)
        page_size = min(int(data.get('page_size', 20)), 200)  # cap at 200
        
        if not filters:
            return JsonResponse({'error': 'No filters provided'}, status=400)
            
        from .analytics import AnalyticsService
        offset = (page - 1) * page_size
        result = AnalyticsService.execute_dynamic_query(filters, limit=page_size, offset=offset)
        rows = result['rows']
        total_count = result['total_count']
        import math
        total_pages = math.ceil(total_count / page_size) if page_size > 0 else 1
        
        return JsonResponse({
            'results': rows,
            'count': len(rows),
            'total_count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': total_pages,
            'agg_by_type': result.get('agg_by_type', []),
            'agg_by_pod': result.get('agg_by_pod', []),
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Analytics API Error: {str(e)}")
        return JsonResponse({'error': 'Internal Server Error'}, status=500)

@login_required
def analytics_view(request):
    from .analytics import AnalyticsService
    stats = AnalyticsService.get_dashboard_stats()
    
    context = {
        "active_nav": "analytics",
        "stats": stats
    }
    return render(request, 'core/analytics.html', context)
