#!/usr/bin/env bash
# Run as root on a dedicated Ubuntu 24.04 Azure VM.
set -euo pipefail
[[ $EUID == 0 && ${1:-} =~ ^(dev|prod)$ ]] || { echo "Usage: sudo bash host.sh dev|prod" >&2; exit 2; }
env_name=$1
. /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 && $(dpkg --print-architecture) == amd64 ]]
[[ $(hostname -s) == "snippet-$env_name" ]] || { echo "Wrong manager hostname" >&2; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl git certbot openssl python3
if ! command -v docker >/dev/null; then
  install -d -m 0755 /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod 0644 /etc/apt/keyrings/docker.asc
  printf '%s\n' 'deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable' > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker certbot.timer
docker compose version
case $(docker info --format '{{.Swarm.LocalNodeState}}') in
  inactive)
    private=$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++)if($i=="src")print $(i+1)}')
    [[ -n $private ]]
    docker swarm init --advertise-addr "$private" >/dev/null
    ;;
  active) ;;
  *) echo "Check existing Swarm state" >&2; exit 1 ;;
esac
[[ $(docker node ls -q | wc -l) -eq 1 ]]
current=$(docker node inspect "$(docker info --format '{{.Swarm.NodeID}}')" --format '{{with .Spec.Labels}}{{index . "snippet.environment"}}{{end}}')
[[ -z $current || $current == "$env_name" ]] || { echo "Wrong Swarm environment" >&2; exit 1; }
docker node update --label-add "snippet.environment=$env_name" "$(docker info --format '{{.Swarm.NodeID}}')"
install -d -m 0755 /var/www/acme
if ! id snippet-runner >/dev/null 2>&1; then
  useradd --create-home --shell /bin/bash snippet-runner
fi
usermod -aG docker snippet-runner
docker node ls
