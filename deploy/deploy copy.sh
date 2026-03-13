#!/bin/bash
###############################################################################
# IMS Dashboard - Deployment Script
# Following conventions from ims_pod_deployment.sh
###############################################################################

set -e

HELM_CHART_DIR=../helm_charts

# ── Hardcoded Constants ──
REGISTRY="docker-registry:5000"
REGISTRY_USER="cpims"
REGISTRY_PASS="cp@1234"
IMAGE_NAME="ims-dashboard"

DB_PORT="5432"
DB_NAME="ims"
DB_USER="tas"
DB_PASSWORD="Cp@12345"
DB_SCHEMA="ims"

NAMESPACE="ims-dashboard"
TAS_NAMESPACE="tas"
NODE_PORT=30080
APP_WORKERS=3

# ── Logging ──
mkdir -p logs
current_time=$(date "+%Y-%m-%d_%H-%M-%S")
LOG_FILE="logs/deploy-${current_time}.log"
exec 3>&1 4>&2 1> >(tee -a "$LOG_FILE") 2>&1

function show_progress {
  ( while true; do echo -n ".."; sleep 1; done ) &
  PROGRESS_PID=$!
}

function hide_progress {
  kill $PROGRESS_PID 2>/dev/null
  echo
}

###############################################################################
# Extract Master IP
###############################################################################
master_ip=($(kubectl get nodes --selector='node-role.kubernetes.io/master' -o jsonpath='{$.items[*].status.addresses[?(@.type=="InternalIP")].address}'))
# Fallback for newer K8s versions
if [ -z "${master_ip[0]}" ]; then
  master_ip=($(kubectl get nodes --selector='node-role.kubernetes.io/control-plane' -o jsonpath='{$.items[*].status.addresses[?(@.type=="InternalIP")].address}'))
fi

###############################################################################
# Step 0: Banner
###############################################################################
echo ""
echo "------------------------------------------------------------------------"
echo "  IMS Dashboard - Deployment Script"
echo "------------------------------------------------------------------------"
echo ""
echo "  Registry  : ${REGISTRY}"
echo "  Namespace : ${NAMESPACE}"
echo "  NodePort  : ${NODE_PORT}"
echo "  Master IP : ${master_ip[0]}"
echo ""

###############################################################################
# Step 1: User Input (only DB Host)
###############################################################################
read -e -p "Enter Database Host (HAProxy VIP) [192.168.179.75]: " DB_HOST
DB_HOST=${DB_HOST:-192.168.179.75}

read -e -p "Enter External IP for Dashboard Access (optional): " EXTERNAL_IP

echo ""
echo "Configuration:"
echo "  DB Host: ${DB_HOST}"
echo "  DB Name: ${DB_NAME} (schema: ${DB_SCHEMA})"
echo "  External IP: ${EXTERNAL_IP:-None}"
echo ""
read -p "Proceed with deployment? [Y/n]: " CONFIRM
CONFIRM=${CONFIRM:-Y}
if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
  echo "Deployment cancelled."
  exit 0
fi

###############################################################################
# Step 2: Locate Release Artifacts
###############################################################################
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

IMAGE_DIR="${SCRIPT_DIR}/image"
SRC_CHART_DIR="${SCRIPT_DIR}/chart/ims-dashboard"

if [ ! -d "$IMAGE_DIR" ]; then
  echo "ERROR: image/ directory not found in ${SCRIPT_DIR}"
  exit 1
fi

if [ ! -d "$SRC_CHART_DIR" ]; then
  echo "ERROR: chart/ims-dashboard/ directory not found in ${SCRIPT_DIR}"
  exit 1
fi

IMAGE_TAR=$(ls ${IMAGE_DIR}/*.tar 2>/dev/null | head -1)
if [ -z "$IMAGE_TAR" ]; then
  echo "ERROR: No .tar image file found in ${IMAGE_DIR}/"
  exit 1
fi

# Extract version from tar filename (e.g., ims-dashboard-1.0.0.tar -> 1.0.0)
IMAGE_TAG=$(basename "$IMAGE_TAR" .tar | sed "s/${IMAGE_NAME}-//")
echo "Image version: ${IMAGE_TAG}"

###############################################################################
# Step 3: Load and Push Docker Image (via Master Node)
###############################################################################
echo ""
echo "Step 1/4: Transferring image to Master Node (${master_ip[0]})..."
IMAGE_BASENAME=$(basename "$IMAGE_TAR")

sftp -i /home/cdotims/.ssh/id_rsa -oStrictHostKeychecking=No cdotims@${master_ip[0]}:/home/cdotims/ <<EOF
put $IMAGE_TAR
exit
EOF

if [[ $? -ne 0 ]]; then
  echo "SFTP upload failed. Exiting."
  exit 1
fi

echo "Step 2/4: Loading, tagging, and pushing image from Master Node..."

ssh -o "StrictHostKeychecking=No" -i /home/cdotims/.ssh/id_rsa cdotims@${master_ip[0]} <<EOF
  echo "Loading image in Docker..."
  data=\$(sudo docker load -i /home/cdotims/$IMAGE_BASENAME)
  IFS=":"; load_image=(\$data)
  
  load_image[1]=\${load_image[1]//[[:space:]]/}
  load_image[2]=\${load_image[2]//[[:space:]]/}
  
  if [ -z "\${load_image[1]}" ]; then
    load_image[1]="${IMAGE_NAME}"
    load_image[2]="${IMAGE_TAG}"
  fi

  echo "Uploading Docker Image \${load_image[1]}:\${load_image[2]} "
  
  sudo docker tag \${load_image[1]}:\${load_image[2]} docker-registry:5000/\${load_image[1]}:\${load_image[2]}
  sudo docker push docker-registry:5000/\${load_image[1]}:\${load_image[2]}

  sudo docker rmi docker-registry:5000/\${load_image[1]}:\${load_image[2]}
  sudo docker rmi \${load_image[1]}:\${load_image[2]}
  rm -f /home/cdotims/$IMAGE_BASENAME
EOF

###############################################################################
# Step 4: Create Registry Secret
###############################################################################
echo ""
echo "Step 3/4: Setting up Kubernetes resources..."

# Create namespace if not exists
kubectl get namespace "$NAMESPACE" > /dev/null 2>&1 || kubectl create namespace "$NAMESPACE"

# Create registry pull secret
kubectl create secret docker-registry reg-cred-secret \
  --docker-server="${REGISTRY}" \
  --docker-username="${REGISTRY_USER}" \
  --docker-password="${REGISTRY_PASS}" \
  --namespace="${NAMESPACE}" \
  --dry-run=client -o yaml | kubectl apply -f -

###############################################################################
# Step 5: Install Helm Chart
###############################################################################
echo "Step 4/4: Installing Helm chart..."

# --- PV Pre-install Management (Match ims_pod_deployment.sh "Keep Data" option) ---
# If a previous deployment existed, its Persistent Volume (PV) is likely set to 'Retain'.
# To allow the new Helm install to perfectly re-adopt this data, we patch the PV 
# to remove the old claim reference UID.
SEARCH_STRING="(^|\s)${NAMESPACE}/ims-dashboard-sqlite-pvc"
count=$(kubectl get pv | grep -E "\$SEARCH_STRING" | wc -l)

if [[ $count -gt 0 ]]; then
  echo "  Found existing SQLite Persistent Volume. Patching to retain data for new deployment..."
  kubectl get pv | grep -E "\$SEARCH_STRING" | awk '{print \$1}' | while read pvcid; do
    kubectl patch pv "\$pvcid" -p '{"spec":{"claimRef":{"uid":null}}}' > /dev/null 2>&1
  done
fi
# -----------------------------------------------------------------------------

# Uninstall previous release if exists
helm uninstall ims-dashboard --namespace "$NAMESPACE" --wait 2>/dev/null || true

# Copy chart to common helm_charts directory (like ims_pod_deployment.sh)
mkdir -p $HELM_CHART_DIR
helm_dir_name="$HELM_CHART_DIR/ims-dashboard-${IMAGE_TAG}"

temp_dir_name=${helm_dir_name}"_bak"
if [[ -d "$temp_dir_name" ]]; then
  rm -fr $temp_dir_name > /dev/null
fi
if [[ -d "$helm_dir_name" ]]; then
  mv $helm_dir_name ${helm_dir_name}"_bak"
fi

cp -r "$SRC_CHART_DIR" "$helm_dir_name"
echo "  Helm Chart copied to $helm_dir_name"

# 1. Build the base command as an array (safer than a string)
HELM_OPTS=(
  install ims-dashboard "$helm_dir_name"
  --namespace "$NAMESPACE"
  --create-namespace
  --set db.host="${DB_HOST}"
  --set image.tag="${IMAGE_TAG}"
)

# 2. Add External IP if present
if [ -n "$EXTERNAL_IP" ]; then
  # Note: The braces must be escaped or quoted correctly
  HELM_OPTS+=("--set" "service.externalIPs={$EXTERNAL_IP}")
fi

# 3. Execute the command
helm "${HELM_OPTS[@]}"


###############################################################################
# Step 6: Wait for Pod Ready
###############################################################################
echo ""
echo "Waiting for pod to be ready..."
kubectl rollout status deployment/ims-dashboard --namespace "$NAMESPACE" --timeout=120s

###############################################################################
# Step 7: Print Access Info
###############################################################################
NODE_IP=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')
NODE_PORT=$(kubectl get svc ims-dashboard-svc -n "$NAMESPACE" -o jsonpath='{.spec.ports[0].nodePort}' || echo "30080")
EXT_IP=$(kubectl get svc ims-dashboard-svc -n "$NAMESPACE" -o jsonpath='{.spec.externalIPs[0]}' 2>/dev/null)

if [ -n "$EXT_IP" ]; then
  IP_TO_USE="$EXT_IP"
else
  IP_TO_USE="$NODE_IP"
fi

echo ""
echo "========================================================================"
echo "  IMS Dashboard deployed successfully!"
echo "========================================================================"
echo ""
echo "  Access URL : http://${IP_TO_USE}:${NODE_PORT}"
echo "  Namespace  : ${NAMESPACE}"
echo "  DB Host    : ${DB_HOST}"
echo "  Log File   : ${LOG_FILE}"
echo ""
echo "  kubectl commands:"
echo "    kubectl get pods -n ${NAMESPACE}"
echo "    kubectl logs -f deployment/ims-dashboard -n ${NAMESPACE}"
echo ""
echo "========================================================================"
