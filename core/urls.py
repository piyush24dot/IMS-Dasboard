from django.urls import path
from .views import (
    SignUpView, home, ForgotPasswordView, VerifyOTPView, 
    ResetPasswordView, node_monitor, get_pod_stats_api,
    pods_view, subscribers_view, test_db_connection,
    analytics_query_builder, analytics_view
)

urlpatterns = [
    path('signup/', SignUpView.as_view(), name='signup'),
    path('', home, name='home'),
    path('pods/', pods_view, name='pods'),
    path('subscribers/', subscribers_view, name='subscribers'),
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot_password'),
    path('verify-otp/', VerifyOTPView.as_view(), name='verify_otp'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset_password'),
    path('node-monitor/', node_monitor, name='node_monitor'),
    path('api/stats/', get_pod_stats_api, name='pod_stats_api'),
    path('api/test-db/', test_db_connection, name='test_db_connection'),
    path('api/analytics/query', analytics_query_builder, name='analytics_query_builder'),
    path('analytics/', analytics_view, name='analytics'),
    path('healthz/', lambda request: __import__('django.http', fromlist=['JsonResponse']).JsonResponse({'status': 'ok'}), name='healthz'),
]
