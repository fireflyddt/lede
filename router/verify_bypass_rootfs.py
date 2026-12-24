#!/usr/bin/env python3
"""Check the bypass-router defaults embedded in an extracted LEDE rootfs."""

from pathlib import Path
import shlex
import sys


def parse_uci(path):
    """Parse the option/list subset of UCI used by the checked config files."""
    sections = []
    current = None
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        words = shlex.split(line, comments=True, posix=True)
        if words[0] == "config":
            current = {
                "type": words[1],
                "name": words[2] if len(words) > 2 else None,
                "options": {},
                "lists": {},
                "line": number,
            }
            sections.append(current)
        elif words[0] == "option":
            current["options"][words[1]] = words[2]
        elif words[0] == "list":
            current["lists"].setdefault(words[1], []).append(words[2])
        else:
            raise ValueError(f"{path}:{number}: unexpected UCI statement: {raw}")
    return sections


def require(condition, message):
    if not condition:
        raise SystemExit(f"Bypass-router verification failed: {message}")


def matching(sections, kind, name=None):
    return [
        section
        for section in sections
        if section["type"] == kind and (name is None or section["name"] == name)
    ]


def main():
    require(len(sys.argv) == 2, "usage: verify_bypass_rootfs.py ROOTFS_DIR")
    root = Path(sys.argv[1])
    network = parse_uci(root / "etc/config/network")
    dhcp = parse_uci(root / "etc/config/dhcp")
    firewall = parse_uci(root / "etc/config/firewall")

    interfaces = matching(network, "interface")
    require(
        {section["name"] for section in interfaces} == {"loopback", "lan"},
        "the image must have only loopback and lan interfaces (no WAN)",
    )
    lan = matching(network, "interface", "lan")[0]["options"]
    require(lan.get("proto") == "dhcp", "lan.proto must be dhcp")
    require(lan.get("device") == "br-lan", "lan must use the br-lan device")
    require(
        not {"ipaddr", "netmask", "gateway", "broadcast", "ip6addr", "ip6assign"} & lan.keys(),
        "lan must not carry a fixed address, gateway, or prefix length",
    )

    bridges = [
        section
        for section in matching(network, "device")
        if section["options"].get("name") == "br-lan"
    ]
    require(len(bridges) == 1, "there must be exactly one br-lan device")
    require(bridges[0]["options"].get("type") == "bridge", "br-lan must be a bridge")
    require(
        bridges[0]["lists"].get("ports") == ["eth0"],
        "br-lan must contain only the default LAN port eth0",
    )

    require(len(matching(dhcp, "dnsmasq")) == 1, "the dnsmasq config section is missing")
    dhcp_servers = matching(dhcp, "dhcp")
    require(
        [section["name"] for section in dhcp_servers] == ["lan"],
        "the only DHCP interface config must be lan",
    )
    lan_dhcp = dhcp_servers[0]["options"]
    require(lan_dhcp.get("interface") == "lan", "dhcp.lan must target the lan interface")
    require(lan_dhcp.get("ignore") == "1", "DHCP service on lan must be ignored/disabled")
    require(lan_dhcp.get("dhcpv4") == "disabled", "dhcp.lan.dhcpv4 must be disabled")
    require(lan_dhcp.get("dhcpv6") == "disabled", "dhcp.lan.dhcpv6 must be disabled")
    require(lan_dhcp.get("ra") == "disabled", "router advertisements on lan must be disabled")

    odhcpd = matching(dhcp, "odhcpd", "odhcpd")
    require(len(odhcpd) == 1, "the odhcpd defaults section is missing")
    require(
        odhcpd[0]["options"].get("maindhcp") == "0",
        "odhcpd must not act as the main DHCPv4 server",
    )

    lan_zones = [
        section
        for section in matching(firewall, "zone")
        if section["options"].get("name") == "lan"
    ]
    require(len(lan_zones) == 1, "the firewall lan zone is missing")
    require(
        lan_zones[0]["lists"].get("network") == ["lan"],
        "the firewall lan zone must contain the lan network",
    )
    require(
        lan_zones[0]["options"].get("input") == "ACCEPT",
        "the firewall must allow management access from the main LAN",
    )

    print(
        "Verified bypass defaults: lan.proto=dhcp via br-lan/eth0, no WAN, "
        "DHCPv4/DHCPv6/RA disabled, DNS and LuCI firewall input available."
    )


if __name__ == "__main__":
    main()
