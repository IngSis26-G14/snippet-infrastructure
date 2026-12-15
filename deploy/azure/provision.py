"""Plan a dedicated resource group locally. Only --apply contacts Azure."""
import argparse
from ipaddress import IPv4Address
from pathlib import Path
import re
import subprocess
from uuid import UUID


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("environment", choices=["dev", "prod"])
    parser.add_argument("--subscription", type=UUID, required=True)
    parser.add_argument("--location", required=True)
    parser.add_argument("--ssh-ip", type=IPv4Address, required=True)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--size", default="Standard_B2ms")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch("[a-z0-9]+", args.location) or not re.fullmatch("Standard_[A-Za-z0-9_]+", args.size):
        parser.error("Invalid region or size")
    if not args.ssh_ip.is_global or args.ssh_ip.is_multicast:
        parser.error("Supply the single public IPv4 address used for administration")
    key = args.public_key.read_text().strip().split()
    if len(key) < 2 or key[0] not in ("ssh-ed25519", "ssh-rsa") or not re.fullmatch("[A-Za-z0-9+/]+=*", key[1]):
        parser.error("Use an OpenSSH public key")
    env = args.environment
    group = f"rg-snippet-{env}"
    print(f"{group}: {args.size}, {args.location}, 64 GiB Standard SSD, static IPv4, SSH /32 and web ports")
    if not args.apply:
        print("Plan only. No Azure calls.")
        return

    def az(*command):
        return subprocess.check_output(
            ["az", *command, "--subscription", str(args.subscription), "--only-show-errors", "-o", "tsv"],
            text=True,
        ).strip()

    if az("account", "show", "--query", "name") != "Azure for Students":
        raise SystemExit("Expected Azure for Students. Check subscription and display name.")
    if az("group", "exists", "-n", group) == "true":
        for field, expected in [("tags.application", "snippet-searcher"), ("tags.environment", env),
                                ("location", args.location)]:
            if az("group", "show", "-n", group, "--query", field) != expected:
                raise SystemExit("Refusing to reuse an unrelated resource group")
    else:
        az("group", "create", "-n", group, "-l", args.location, "--tags",
           "application=snippet-searcher", "environment=" + env, "--query", "name")
    address = az("deployment", "group", "create", "-g", group, "--mode", "Incremental",
                 "--template-file", str(Path(__file__).with_name("manager.bicep")), "--parameters",
                 f"environmentName={env}", f"adminPublicKey={' '.join(key[:2])}",
                 f"sshSource={args.ssh_ip}/32", f"vmSize={args.size}",
                 "--query", "properties.outputs.publicIp.value")
    print(f"{env} public IP {IPv4Address(address)}")


if __name__ == "__main__":
    main()
