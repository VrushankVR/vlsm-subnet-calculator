"""
vlsm.py — Core VLSM (Variable Length Subnet Masking) Calculation Engine

Handles all IP address math, subnet allocation, and VLSM logic.
No external dependencies — pure Python standard library.
"""

import ipaddress
import math
from dataclasses import dataclass, asdict
from typing import List, Optional


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class SubnetResult:
    """Represents a single allocated subnet."""
    name: str                   # Friendly label provided by user
    hosts_required: int         # Hosts the user asked for
    hosts_usable: int           # Usable host count in assigned block
    network_address: str        # e.g. "192.168.1.0"
    broadcast_address: str
    subnet_mask: str            # e.g. "255.255.255.128"
    cidr_notation: str          # e.g. "192.168.1.0/25"
    first_host: str
    last_host: str
    prefix_length: int          # e.g. 25
    wildcard_mask: str          # e.g. "0.0.0.127"
    block_size: int             # Total IPs in the block (2^n)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class VLSMResult:
    """Full result of a VLSM calculation run."""
    base_network: str
    prefix_length: int
    total_addresses: int
    subnets: List[SubnetResult]
    unallocated_blocks: List[str]
    addresses_allocated: int
    addresses_remaining: int
    success: bool
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "base_network": self.base_network,
            "prefix_length": self.prefix_length,
            "total_addresses": self.total_addresses,
            "subnets": [s.to_dict() for s in self.subnets],
            "unallocated_blocks": self.unallocated_blocks,
            "addresses_allocated": self.addresses_allocated,
            "addresses_remaining": self.addresses_remaining,
            "success": self.success,
            "error": self.error,
        }


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def _prefix_for_hosts(hosts_needed: int) -> int:
    """
    Return the smallest prefix length that can accommodate `hosts_needed`
    usable hosts.

    Usable hosts = 2^(32 - prefix) - 2  (network + broadcast reserved)
    Special case: /31 has 2 usable (point-to-point), /32 has 1.
    """
    if hosts_needed < 0:
        raise ValueError(f"Host count cannot be negative: {hosts_needed}")

    # Handle special cases
    if hosts_needed <= 0:
        hosts_needed = 1

    if hosts_needed == 1:
        return 32  # /32 for a single host
    if hosts_needed == 2:
        return 31  # /31 for point-to-point links

    # General case: need at least hosts_needed + 2 addresses
    host_bits = math.ceil(math.log2(hosts_needed + 2))
    prefix = 32 - host_bits
    return max(0, min(32, prefix))


def _usable_hosts(prefix: int) -> int:
    """Return usable host count for a given prefix length."""
    if prefix == 32:
        return 1
    if prefix == 31:
        return 2
    return (2 ** (32 - prefix)) - 2


def _block_size(prefix: int) -> int:
    return 2 ** (32 - prefix)


def _wildcard_mask(network: ipaddress.IPv4Network) -> str:
    return str(ipaddress.IPv4Address(
        int(network.hostmask)
    ))


# ---------------------------------------------------------------------------
# Main VLSM allocator
# ---------------------------------------------------------------------------

def calculate_vlsm(
    base_network_str: str,
    subnets: List[dict],  # [{"name": str, "hosts": int}, ...]
) -> VLSMResult:
    """
    Perform VLSM allocation on `base_network_str` for the given subnet list.

    Algorithm:
      1. Parse and validate the base network.
      2. Sort subnets largest-first (greedy — minimises wasted space).
      3. Walk through the address space, assigning the first fitting block.
      4. Collect any unallocated remainder blocks.

    Returns a VLSMResult with full details for each subnet.
    """

    # ---- 1. Parse base network ------------------------------------------------
    try:
        base_net = ipaddress.IPv4Network(base_network_str, strict=False)
    except ValueError as exc:
        return VLSMResult(
            base_network=base_network_str,
            prefix_length=0,
            total_addresses=0,
            subnets=[],
            unallocated_blocks=[],
            addresses_allocated=0,
            addresses_remaining=0,
            success=False,
            error=f"Invalid base network: {exc}",
        )

    # ---- 2. Validate subnet requests ------------------------------------------
    if not subnets:
        return VLSMResult(
            base_network=str(base_net.network_address),
            prefix_length=base_net.prefixlen,
            total_addresses=base_net.num_addresses,
            subnets=[],
            unallocated_blocks=[str(base_net)],
            addresses_allocated=0,
            addresses_remaining=base_net.num_addresses,
            success=True,
        )

    cleaned: List[dict] = []
    for idx, s in enumerate(subnets):
        name = str(s.get("name", f"Subnet-{idx + 1}")).strip() or f"Subnet-{idx + 1}"
        try:
            hosts = int(s.get("hosts", 0))
        except (ValueError, TypeError):
            return VLSMResult(
                base_network=str(base_net.network_address),
                prefix_length=base_net.prefixlen,
                total_addresses=base_net.num_addresses,
                subnets=[],
                unallocated_blocks=[],
                addresses_allocated=0,
                addresses_remaining=0,
                success=False,
                error=f"Subnet '{name}' has an invalid host count.",
            )
        if hosts < 1:
            return VLSMResult(
                base_network=str(base_net.network_address),
                prefix_length=base_net.prefixlen,
                total_addresses=base_net.num_addresses,
                subnets=[],
                unallocated_blocks=[],
                addresses_allocated=0,
                addresses_remaining=0,
                success=False,
                error=f"Subnet '{name}' requires at least 1 host.",
            )
        if hosts > 4294967293:
            return VLSMResult(
                base_network=str(base_net.network_address),
                prefix_length=base_net.prefixlen,
                total_addresses=base_net.num_addresses,
                subnets=[],
                unallocated_blocks=[],
                addresses_allocated=0,
                addresses_remaining=0,
                success=False,
                error=f"Subnet '{name}' requires too many hosts ({hosts}).",
            )
        cleaned.append({"name": name, "hosts": hosts})

    # ---- 3. Sort largest first -------------------------------------------------
    sorted_subnets = sorted(cleaned, key=lambda x: x["hosts"], reverse=True)

    # ---- 4. Check if the total space is sufficient ----------------------------
    total_needed = sum(_block_size(_prefix_for_hosts(s["hosts"])) for s in sorted_subnets)
    if total_needed > base_net.num_addresses:
        return VLSMResult(
            base_network=str(base_net.network_address),
            prefix_length=base_net.prefixlen,
            total_addresses=base_net.num_addresses,
            subnets=[],
            unallocated_blocks=[],
            addresses_allocated=0,
            addresses_remaining=base_net.num_addresses,
            success=False,
            error=(
                f"Not enough address space. "
                f"Need {total_needed} addresses but base network only has "
                f"{base_net.num_addresses}."
            ),
        )

    # ---- 5. Allocate ----------------------------------------------------------
    # We track the "current pointer" as an integer (the next available network address).
    current_addr = int(base_net.network_address)
    base_end = int(base_net.broadcast_address)

    allocated: List[SubnetResult] = []
    # Keep a name→original-order mapping so we can re-sort results at the end.
    name_order = {s["name"]: idx for idx, s in enumerate(cleaned)}

    for subnet_req in sorted_subnets:
        prefix = _prefix_for_hosts(subnet_req["hosts"])
        block = _block_size(prefix)

        # Align current_addr to the next block boundary
        if current_addr % block != 0:
            current_addr += block - (current_addr % block)

        subnet_base_addr = ipaddress.IPv4Address(current_addr)
        try:
            allocated_net = ipaddress.IPv4Network(
                f"{subnet_base_addr}/{prefix}", strict=True
            )
        except ValueError:
            # Shouldn't happen after alignment, but guard anyway
            return VLSMResult(
                base_network=str(base_net.network_address),
                prefix_length=base_net.prefixlen,
                total_addresses=base_net.num_addresses,
                subnets=[],
                unallocated_blocks=[],
                addresses_allocated=0,
                addresses_remaining=base_net.num_addresses,
                success=False,
                error="Internal alignment error — please report this bug.",
            )

        if int(allocated_net.broadcast_address) > base_end:
            return VLSMResult(
                base_network=str(base_net.network_address),
                prefix_length=base_net.prefixlen,
                total_addresses=base_net.num_addresses,
                subnets=[],
                unallocated_blocks=[],
                addresses_allocated=0,
                addresses_remaining=base_net.num_addresses,
                success=False,
                error=(
                    f"Address space exhausted while allocating subnet "
                    f"'{subnet_req['name']}' (needs {subnet_req['hosts']} hosts)."
                ),
            )

        # Determine first/last host
        hosts_list = list(allocated_net.hosts())
        if prefix == 32:
            first_host = str(allocated_net.network_address)
            last_host = str(allocated_net.network_address)
        elif prefix == 31:
            first_host = str(allocated_net.network_address)
            last_host = str(allocated_net.broadcast_address)
        else:
            first_host = str(hosts_list[0]) if hosts_list else "N/A"
            last_host = str(hosts_list[-1]) if hosts_list else "N/A"

        result = SubnetResult(
            name=subnet_req["name"],
            hosts_required=subnet_req["hosts"],
            hosts_usable=_usable_hosts(prefix),
            network_address=str(allocated_net.network_address),
            broadcast_address=str(allocated_net.broadcast_address),
            subnet_mask=str(allocated_net.netmask),
            cidr_notation=str(allocated_net),
            first_host=first_host,
            last_host=last_host,
            prefix_length=prefix,
            wildcard_mask=_wildcard_mask(allocated_net),
            block_size=block,
        )
        allocated.append(result)
        current_addr += block

    # ---- 6. Collect unallocated remainder -------------------------------------
    unallocated = []
    if current_addr <= base_end:
        remainder_start = ipaddress.IPv4Address(current_addr)
        try:
            remaining_nets = list(
                ipaddress.summarize_address_range(remainder_start, ipaddress.IPv4Address(base_end))
            )
            unallocated = [str(n) for n in remaining_nets]
        except Exception:
            pass

    # Re-sort results to match the original input order
    allocated.sort(key=lambda r: name_order.get(r.name, 9999))

    addresses_allocated = sum(s.block_size for s in allocated)
    addresses_remaining = base_net.num_addresses - addresses_allocated

    return VLSMResult(
        base_network=str(base_net.network_address),
        prefix_length=base_net.prefixlen,
        total_addresses=base_net.num_addresses,
        subnets=allocated,
        unallocated_blocks=unallocated,
        addresses_allocated=addresses_allocated,
        addresses_remaining=addresses_remaining,
        success=True,
    )


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def _cli():
    """Simple interactive CLI for quick testing."""
    print("=" * 60)
    print("  VLSM Subnet Calculator — CLI Mode")
    print("=" * 60)

    base = input("\nEnter base network (e.g. 192.168.10.0/24): ").strip()
    print("\nEnter subnets (name and required hosts). Type 'done' when finished.")

    subnets = []
    idx = 1
    while True:
        raw = input(f"  Subnet {idx} name (or 'done'): ").strip()
        if raw.lower() in ("done", ""):
            break
        hosts_raw = input(f"  Hosts required for '{raw}': ").strip()
        try:
            subnets.append({"name": raw, "hosts": int(hosts_raw)})
            idx += 1
        except ValueError:
            print("  [!] Invalid host count, skipping.")

    if not subnets:
        print("\nNo subnets provided. Exiting.")
        return

    result = calculate_vlsm(base, subnets)

    if not result.success:
        print(f"\n[ERROR] {result.error}")
        return

    print(f"\n{'=' * 60}")
    print(f"  Base Network : {result.base_network}/{result.prefix_length}")
    print(f"  Total Addrs  : {result.total_addresses}")
    print(f"  Allocated    : {result.addresses_allocated}")
    print(f"  Remaining    : {result.addresses_remaining}")
    print(f"{'=' * 60}")

    hdr = f"{'Name':<18} {'CIDR':<22} {'Mask':<18} {'Usable':>8} {'First Host':<16} {'Last Host':<16}"
    print(f"\n{hdr}")
    print("-" * len(hdr))
    for s in result.subnets:
        print(
            f"{s.name:<18} {s.cidr_notation:<22} {s.subnet_mask:<18} "
            f"{s.hosts_usable:>8} {s.first_host:<16} {s.last_host:<16}"
        )

    if result.unallocated_blocks:
        print(f"\nUnallocated blocks:")
        for b in result.unallocated_blocks:
            print(f"  {b}")

    print()


if __name__ == "__main__":
    _cli()
