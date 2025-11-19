#!/bin/bash
# Helper script to build and tag Docker image

set -e

# Default values
IMAGE_NAME="spotify-storage"
IMAGE_TAG="latest"
REGISTRY=""

# Parse arguments
while [[ $# -gt 0 ]]; do
  case $1 in
    -r|--registry)
      REGISTRY="$2"
      shift 2
      ;;
    -t|--tag)
      IMAGE_TAG="$2"
      shift 2
      ;;
    *)
      echo "Unknown option: $1"
      echo "Usage: $0 [-r|--registry REGISTRY] [-t|--tag TAG]"
      exit 1
      ;;
  esac
done

# Construct full image name
if [ -n "$REGISTRY" ]; then
  FULL_IMAGE_NAME="${REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}"
else
  FULL_IMAGE_NAME="${IMAGE_NAME}:${IMAGE_TAG}"
fi

echo "========================================="
echo "Building Docker Image"
echo "========================================="
echo "Image: $FULL_IMAGE_NAME"
echo ""

# Build the image
docker build -t "$FULL_IMAGE_NAME" .

echo ""
echo "========================================="
echo "Build complete!"
echo "========================================="
echo ""
echo "Image: $FULL_IMAGE_NAME"
echo ""
echo "To push to registry:"
echo "  docker push $FULL_IMAGE_NAME"
echo ""
echo "To run locally:"
echo "  docker run --env-file .env $FULL_IMAGE_NAME"
echo ""
