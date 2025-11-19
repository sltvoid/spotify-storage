#!/bin/bash
# Helper script to deploy to Kubernetes

set -e

echo "========================================="
echo "Spotify Storage - Kubernetes Setup"
echo "========================================="
echo ""

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    echo "Error: kubectl is not installed or not in PATH"
    exit 1
fi

echo "Step 1: Creating namespace..."
kubectl apply -f k8s/namespace.yaml

echo ""
echo "Step 2: Creating secrets..."
echo "Please enter your credentials:"
echo ""

read -p "Spotify Client ID: " SPOTIFY_CLIENT_ID
read -sp "Spotify Client Secret: " SPOTIFY_CLIENT_SECRET
echo ""
read -sp "Database Password: " DB_PASSWORD
echo ""

kubectl create secret generic spotify-storage-secret \
  --from-literal=spotify-client-id="$SPOTIFY_CLIENT_ID" \
  --from-literal=spotify-client-secret="$SPOTIFY_CLIENT_SECRET" \
  --from-literal=db-password="$DB_PASSWORD" \
  -n spotify-storage \
  --dry-run=client -o yaml | kubectl apply -f -

echo ""
echo "Step 3: Applying ConfigMap..."
kubectl apply -f k8s/configmap.yaml

echo ""
echo "Step 4: Creating PersistentVolumeClaim..."
kubectl apply -f k8s/pvc.yaml

echo ""
echo "Step 5: Deploying application..."
kubectl apply -f k8s/deployment.yaml

echo ""
echo "========================================="
echo "Deployment complete!"
echo "========================================="
echo ""
echo "Check status with:"
echo "  kubectl get pods -n spotify-storage"
echo ""
echo "View logs with:"
echo "  kubectl logs -f deployment/spotify-storage -n spotify-storage"
echo ""
