#!/bin/bash
###############################################################################
# IMS Dashboard - Build Release Package
# Creates a distributable tar.gz with image + chart + deploy script
#
# Usage: ./build-release.sh
#   - Prompts for version
#   - Builds Docker image from clean app files
#   - Packages image tar + Helm chart + deploy.sh into release tar.gz
###############################################################################

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
IMAGE_NAME="ims-dashboard"

echo ""
echo "========================================================================"
echo "  IMS Dashboard - Build Release Package"
echo "========================================================================"
echo ""

###############################################################################
# Step 1: Get Version Input
###############################################################################
read -e -p "Enter release version [1.0.0]: " VERSION
VERSION=${VERSION:-1.0.0}

BUILD_DIR="/tmp/ims-dashboard-build-$$"
RELEASE_DIR="/tmp/ims-dashboard-release-${VERSION}"
RELEASE_TAR="${PROJECT_DIR}/ims-dashboard-release-${VERSION}.tar.gz"

echo ""
echo "  Version    : ${VERSION}"
echo "  Image      : ${IMAGE_NAME}:${VERSION}"
echo "  Output     : ims-dashboard-release-${VERSION}.tar.gz"
echo ""
read -p "Proceed with build? [Y/n]: " CONFIRM
CONFIRM=${CONFIRM:-Y}
if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
  echo "Build cancelled."
  exit 0
fi

###############################################################################
# Step 2: Create clean app directory (only essential files)
###############################################################################
echo ""
echo "Step 1/4: Preparing clean app directory..."

rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR/app"

# ── Copy only essential app files ──
# Django project config
cp "$PROJECT_DIR/manage.py"         "$BUILD_DIR/app/"
cp "$PROJECT_DIR/requirements.txt"  "$BUILD_DIR/app/"
cp "$PROJECT_DIR/Dockerfile"        "$BUILD_DIR/app/"

# Django app: core
mkdir -p "$BUILD_DIR/app/core"
cp "$PROJECT_DIR/core/__init__.py"   "$BUILD_DIR/app/core/"
cp "$PROJECT_DIR/core/admin.py"      "$BUILD_DIR/app/core/"
cp "$PROJECT_DIR/core/analytics.py"  "$BUILD_DIR/app/core/"
cp "$PROJECT_DIR/core/apps.py"       "$BUILD_DIR/app/core/"
cp "$PROJECT_DIR/core/forms.py"      "$BUILD_DIR/app/core/"
cp "$PROJECT_DIR/core/models.py"     "$BUILD_DIR/app/core/"
cp "$PROJECT_DIR/core/urls.py"       "$BUILD_DIR/app/core/"
cp "$PROJECT_DIR/core/utils.py"      "$BUILD_DIR/app/core/"
cp "$PROJECT_DIR/core/views.py"      "$BUILD_DIR/app/core/"
cp -r "$PROJECT_DIR/core/migrations" "$BUILD_DIR/app/core/"

# Django project: office_suite
mkdir -p "$BUILD_DIR/app/office_suite"
cp "$PROJECT_DIR/office_suite/__init__.py"  "$BUILD_DIR/app/office_suite/"
cp "$PROJECT_DIR/office_suite/settings.py"  "$BUILD_DIR/app/office_suite/"
cp "$PROJECT_DIR/office_suite/urls.py"      "$BUILD_DIR/app/office_suite/"
cp "$PROJECT_DIR/office_suite/wsgi.py"      "$BUILD_DIR/app/office_suite/"
cp "$PROJECT_DIR/office_suite/asgi.py"      "$BUILD_DIR/app/office_suite/"

# Templates
cp -r "$PROJECT_DIR/templates" "$BUILD_DIR/app/"

# Static files (CSS, JS)
cp -r "$PROJECT_DIR/static" "$BUILD_DIR/app/"

# Create empty db directory for SQLite mount point
mkdir -p "$BUILD_DIR/app/db"
mkdir -p "$BUILD_DIR/app/logs"

# Copy kubectl binary for in-cluster pod monitoring
if command -v kubectl &> /dev/null; then
  cp $(which kubectl) "$BUILD_DIR/app/kubectl"
elif [ -f "/usr/local/bin/kubectl" ]; then
  cp /usr/local/bin/kubectl "$BUILD_DIR/app/kubectl"
else
  echo "  WARNING: kubectl not found locally, downloading..."
  curl -sLO "https://dl.k8s.io/release/v1.28.0/bin/linux/amd64/kubectl"
  chmod +x kubectl
  mv kubectl "$BUILD_DIR/app/kubectl"
fi

echo "  Clean app directory ready ($(find "$BUILD_DIR/app" -type f | wc -l) files)"

###############################################################################
# Step 3: Build Docker Image from clean directory
###############################################################################
echo ""
echo "Step 2/4: Building Docker image..."
cd "$BUILD_DIR/app"
docker build -t "${IMAGE_NAME}:${VERSION}" .
echo "  Image built: ${IMAGE_NAME}:${VERSION}"

###############################################################################
# Step 4: Package Release
###############################################################################
echo ""
echo "Step 3/4: Packaging release..."

rm -rf "$RELEASE_DIR"
mkdir -p "${RELEASE_DIR}/image"
mkdir -p "${RELEASE_DIR}/chart"

# Save Docker image as tar
docker save "${IMAGE_NAME}:${VERSION}" -o "${RELEASE_DIR}/image/${IMAGE_NAME}-${VERSION}.tar"
echo "  Image saved: image/${IMAGE_NAME}-${VERSION}.tar"

# Copy Helm chart
cp -r "${SCRIPT_DIR}/chart/ims-dashboard" "${RELEASE_DIR}/chart/"
echo "  Chart copied: chart/ims-dashboard/"

# Copy deploy script
cp "${SCRIPT_DIR}/deploy.sh" "${RELEASE_DIR}/deploy.sh"
chmod +x "${RELEASE_DIR}/deploy.sh"
echo "  Script copied: deploy.sh"

###############################################################################
# Step 5: Create tar.gz
###############################################################################
echo ""
echo "Step 4/4: Creating release archive..."

cd /tmp
tar -czf "${RELEASE_TAR}" "ims-dashboard-release-${VERSION}/"

# Cleanup
rm -rf "$BUILD_DIR"
rm -rf "$RELEASE_DIR"

FINAL_SIZE=$(du -h "${RELEASE_TAR}" | cut -f1)

echo ""
echo "========================================================================"
echo "  Release package created successfully!"
echo "========================================================================"
echo ""
echo "  File    : ims-dashboard-release-${VERSION}.tar.gz"
echo "  Size    : ${FINAL_SIZE}"
echo "  Version : ${VERSION}"
echo ""
echo "  To deploy on target cluster:"
echo "    1. scp ims-dashboard-release-${VERSION}.tar.gz user@target-node:~/"
echo "    2. tar xzf ims-dashboard-release-${VERSION}.tar.gz"
echo "    3. cd ims-dashboard-release-${VERSION}/"
echo "    4. ./deploy.sh"
echo ""
echo "========================================================================"
