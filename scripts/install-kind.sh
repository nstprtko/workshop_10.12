#!/usr/bin/env bash
# Installs kind v0.33.0 into /usr/local/bin, creates the cluster from kubernetes/kind-config.yaml
# (unless a cluster named kind exists), then builds both images and loads them into the cluster.
# Writes /usr/local/bin/kind, files in /tmp, ~/.kube/config, the Docker images and the kind node.
# Writes nothing into your repo. Safe to run twice.
set -euo pipefail

[ "$(uname -m)" = x86_64 ] || { echo "This script is for x86_64"; exit 1; }

root="$(git rev-parse --show-toplevel)" || { echo "Run this inside your repo (a Codespace of it)."; exit 1; }
cd "${root}"
[ -f kubernetes/kind-config.yaml ] || { echo "kubernetes/kind-config.yaml is missing: copy it as in the Meeting 11 block of the README."; exit 1; }
for dockerfile in services/tasks-api/Dockerfile services/title-normalizer/Dockerfile; do
  [ -f "${dockerfile}" ] || { echo "${dockerfile} is missing: copy it as in the Meeting 4 and Meeting 7 blocks of the README."; exit 1; }
done

V=v0.33.0
SHA=aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d

echo "== 1/6 install kind"
curl -fsSL -o /tmp/kind "https://github.com/kubernetes-sigs/kind/releases/download/${V}/kind-linux-amd64"
echo "${SHA}  /tmp/kind" | sha256sum -c -
sudo install -m 0755 /tmp/kind /usr/local/bin/kind
kind version

echo "== 2/6 create the cluster from kubernetes/kind-config.yaml (skipped when a cluster named kind exists)"
clusters="$(kind get clusters)"
if grep -qx kind <<<"${clusters}"; then
  echo "cluster kind exists, skipped"
else
  kind create cluster --config kubernetes/kind-config.yaml --wait 5m
fi

echo "== 3/6 build tasks-api:local"
docker build -t tasks-api:local services/tasks-api

echo "== 4/6 build title-normalizer:local"
docker build -t title-normalizer:local services/title-normalizer

echo "== 5/6 save both images to /tmp"
docker image save --platform linux/amd64 --output /tmp/tasks-api.tar tasks-api:local
docker image save --platform linux/amd64 --output /tmp/title-normalizer.tar title-normalizer:local

echo "== 6/6 load both images into the cluster"
kind load image-archive /tmp/tasks-api.tar
kind load image-archive /tmp/title-normalizer.tar

kubectl get nodes
