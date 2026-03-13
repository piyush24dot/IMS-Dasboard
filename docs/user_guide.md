# IMS-Dashboard User Guide

Welcome to the Telephony Application Server (TAS) Dashboard (IMS-Dashboard)! This guide will help you navigate the application, monitor system health, explore subscriber details, and generate analytics.

## Table of Contents
1. [Getting Started](#getting-started)
2. [Dashboard (Home)](#dashboard)
3. [Pods Monitoring](#pods-monitoring)
4. [Node Monitor](#node-monitor)
5. [Subscriber Explorer](#subscriber-explorer)
6. [Analytics & Query Builder](#analytics)
7. [Database Testing](#database-testing)

---

## 1. Getting Started

### Accessing the System
1. **Sign Up / Login:** Navigate to the main portal. If you do not have an account, click **Sign Up** to create one. Otherwise, enter your credentials to log in.
2. **Forgot Password:** If you forget your password, click the "Forgot Password" link, enter your email, and you will receive an OTP. Enter the OTP to reset your password.

---

## 2. Dashboard (Home)

**Navigation:** Click **Home** or the application logo.

The Dashboard provides a high-level overview of the Telephony Application Server (TAS) pod health.
*   **Total Pods:** Total count of TAS pods running in the cluster.
*   **Running Pods:** Pods currently functioning nominally.
*   **Failed / Alert Pods:** Pods that are in a non-running state (e.g., CrashLoopBackOff, Pending). 

*Tip: Check this page daily to ensure the system is operating optimally.*

---

## 3. Pods Monitoring

**Navigation:** Select **Pods** from the navigation menu.

This page displays detailed Kubernetes metrics for the TAS application:
*   **Pod Data:** View Status, Restarts, Uptime, IP Address, and the Node where the pod is hosted.
*   **Resource Usage:** CPU and Memory utilization are displayed, complete with percentage gauges to easily identify resource hogs.

**Usage Example:**  
If a pod's memory hits 90% (e.g., `tas-1` uses `500Mi`), you may want to investigate it for memory leaks or high traffic load.

---

## 4. Node Monitor

**Navigation:** Select **Node Monitor** from the menu.

The Node Monitor provides raw visibility into the underlying Kubernetes cluster nodes (similar to running `kubectl get nodes -o wide`).
*   Check node status (Ready/NotReady), Kubernetes version, internal/external IPs, and container runtime details.

---

## 5. Subscriber Explorer

**Navigation:** Select **Subscribers** from the navigation menu.

The Subscriber Explorer allows operators to lookup comprehensive telecom profiles for an individual subscriber.

### How to use:
1.  Enter an **MSISDN** (Mobile Station International Subscriber Directory Number) in the search bar.  
    *Example: `919876543210`*
2.  Press **Search** (or hit Enter).
3.  The system queries the `tas_db` database using the `GetSubscriberDetails` function and returns a 360-degree view.

### Viewable Data Categories:
*   **Basic Info:** CNAME, MSISDN, IMSI, Operator ID, Subscriber Type (e.g., `lte+ postpaid`), Registration Status, and the Serving Pod.
*   **MMTEL Features:** Call Forwarding configurations (CFU, CFB, CFNA, CFNR), Caller ID settings (OIP/OIR, TIP/TIR), Call Waiting, and Conferencing details.
*   **SIP Features:** Video Telephony, Incoming Call Barring, Blacklist/Whitelist, PRBT, and Do Not Disturb (DND).
*   **VAS Features:** Missed Call Alerts (MCA).
*   **CAMEL & ODB Features:** Outgoing/Incoming Call Barring and CAMEL phase provisioning.

*Note: Your last 5 recent searches are saved automatically for quick access.*

---

## 6. Analytics & Query Builder

**Navigation:** Select **Analytics** from the navigation menu.

Get deep insights into system usage and subscriber distribution. 
*   **Dashboard Stats:** View high-level metrics generated across the application.
*   **Dynamic Query Builder:** Construct complex queries using a "Sentence Builder" UI without writing SQL manually.

**Usage Example:**  
1.  Add a filter for **Subscriber Type** = `lte+ postpaid`.  
2.  Add a secondary filter for **Status** = `Running`.  
3.  Click **Execute**.  
The table will load up to 200 matching records and provide aggregated views (such as count by pod or count by type).

---

## 7. Database Testing

If you are experiencing connection issues or want to verify schema access:
*   Access the Database Test API (usually accessed by admins or via diagnostics UI).
*   It tests connectivity to the `tas_db` and lists the active tables on the schema (e.g., `public`).

---
*Created automatically for application onboarding.*
