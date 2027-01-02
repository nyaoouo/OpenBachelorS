from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from struct import error as StructError, pack_into, unpack_from

from .gacha_history import IndexPrefix
from .stock_base import PAYLOAD_OFFSET, field, read_index, string, target, uint, vector_slots


class ResourceIndexError(ValueError):
    pass


@dataclass(frozen=True)
class BundleRoute:
    name: str
    cacheable: bool = False
    scc: int | None = None
    direct: tuple[str, ...] = ()
    closure: tuple[str, ...] = ()


@dataclass(frozen=True)
class AssetRoute:
    address: str
    bundle: str
    asset: str | None = None
    path: str | None = None


@dataclass(frozen=True)
class ResourceIndex:
    raw: bytes
    count: int
    bundles: dict[str, BundleRoute]
    addresses: dict[str, AssetRoute]
    bundle_offsets: tuple[int, ...]
    address_offsets: tuple[int, ...]


def _check_schema(data, position, slots):
    vtable = position - unpack_from("<i", data, position)[0]
    size, = unpack_from("<H", data, vtable)
    if vtable < 0 or size < 4 or size % 2 or size > 4 + 2 * slots:
        raise ResourceIndexError("Unsupported resource index table schema")


def _dependency_names(data, position, slot, names):
    return tuple(names[uint(data, entry)] for entry in vector_slots(data, field(data, position, slot)))


@lru_cache(maxsize=1)
def read_resource_index(raw):
    data = raw[PAYLOAD_OFFSET:]
    try:
        _check_schema(data, target(data, 0), 3)
        count, bundle_offsets, address_offsets = read_index(data)
        names = [string(data, field(data, offset, 0)) for offset in bundle_offsets]
        bundles = {}
        for name, offset in zip(names, bundle_offsets):
            _check_schema(data, offset, 5)
            cacheable = field(data, offset, 1)
            if not name or name in bundles:
                raise ResourceIndexError(f"Invalid or duplicate bundle name in resource index: {name}")
            bundles[name] = BundleRoute(
                name, cacheable is not None and bool(data[cacheable]), uint(data, field(data, offset, 2)),
                _dependency_names(data, offset, 3, names), _dependency_names(data, offset, 4, names),
            )
        addresses = {}
        for offset in address_offsets:
            _check_schema(data, offset, 4)
            address = string(data, field(data, offset, 0))
            if not address or address in addresses:
                raise ResourceIndexError(f"Invalid or duplicate asset address in resource index: {address}")
            addresses[address] = AssetRoute(
                address, names[uint(data, field(data, offset, 1))],
                string(data, field(data, offset, 2)), string(data, field(data, offset, 3)),
            )
    except (IndexError, StructError, UnicodeError) as error:
        raise ResourceIndexError("Malformed resource index") from error
    return ResourceIndex(raw, count, bundles, addresses, tuple(bundle_offsets), tuple(address_offsets))


def validate_routes(bundles, addresses):
    for name, bundle in bundles.items():
        if not isinstance(bundle, BundleRoute) or bundle.name != name:
            raise ResourceIndexError(f"Bundle index route does not match its key: {name}")
        if type(bundle.cacheable) is not bool or (
            bundle.scc is not None and (type(bundle.scc) is not int or not 0 <= bundle.scc < 2 ** 32)
        ):
            raise ResourceIndexError(f"Invalid bundle index properties: {name}")
        for dependencies in (bundle.direct, bundle.closure):
            if len(dependencies) != len(set(dependencies)):
                raise ResourceIndexError(f"Duplicate dependencies for bundle {name}")
            for dependency in dependencies:
                if dependency not in bundles:
                    raise ResourceIndexError(f"Bundle {name} refers to missing dependency {dependency}")
    for address, route in addresses.items():
        if not isinstance(route, AssetRoute) or route.address != address or not address:
            raise ResourceIndexError(f"Asset index route does not match its key: {address}")
        if route.bundle not in bundles:
            raise ResourceIndexError(f"Asset {address} refers to missing bundle {route.bundle}")


def _bundle_row(prefix, route, numbers, scc):
    # The native client expects a dependency vector even for a bundle with no dependencies.
    row = prefix.table(24, 4, 8, 12, 16, 20)
    prefix.link(row + 4, prefix.string(route.name))
    prefix.data[row + 8] = route.cacheable
    pack_into("<I", prefix.data, row + 12, scc)
    for offset, deps in ((16, route.direct), (20, route.closure)):
        prefix.link(row + offset, prefix.vector([numbers[name] for name in deps]))
    return row


def _address_row(prefix, address, numbers):
    row = prefix.table(20, 4, 8, 12 if address.asset is not None else 0, 16 if address.path is not None else 0)
    pack_into("<I", prefix.data, row + 8, numbers[address.bundle])
    for offset, value in ((4, address.address), (12, address.asset), (16, address.path)):
        if value is not None:
            prefix.link(row + offset, prefix.string(value))
    return row


def _components(original, bundles):
    previous = {name: route.scc for name, route in original.bundles.items()}
    components = {name: route.scc if route.scc is not None else previous.get(name) for name, route in bundles.items()}
    highest = max((*previous.values(), *(value for value in components.values() if value is not None)), default=-1)
    for name, scc in components.items():
        if scc is None:
            highest += 1
            if highest >= 2 ** 32:
                raise ResourceIndexError(f"Resource index component overflow for {name}")
            components[name] = highest
    return components


def _validate_components(bundles, components):
    finishing_order, seen = [], set()
    parents = defaultdict(list)
    for name, bundle in bundles.items():
        for dependency in bundle.direct:
            parents[dependency].append(name)
        stack = [(name, False)]
        while stack:
            name, finished = stack.pop()
            if finished:
                finishing_order.append(name)
            elif name not in seen:
                seen.add(name)
                stack.append((name, True))
                stack.extend((dependency, False) for dependency in bundles[name].direct if dependency not in seen)

    for root in reversed(finishing_order):
        stack = [root]
        while stack:
            name = stack.pop()
            if name not in seen:
                continue
            seen.remove(name)
            if components[name] != components[root]:
                raise ResourceIndexError(f"Bundle dependency cycle crosses index components: {root}, {name}")
            stack.extend(parents.get(name, ()))


def write_resource_index(original, bundles, addresses):
    validate_routes(bundles, addresses)
    if bundles == original.bundles and addresses == original.addresses:
        return original.raw

    numbers = {name: i for i, name in enumerate(bundles)}
    old_numbers = {name: i for i, name in enumerate(original.bundles)}
    old_addresses = dict(zip(original.addresses, original.address_offsets))
    components = _components(original, bundles)
    if bundles != original.bundles:
        _validate_components(bundles, components)

    prefix = IndexPrefix()
    root = prefix.table(16, 4, 8, 12)
    prefix.link(0, root)
    pack_into("<I", prefix.data, root + 4, original.count)
    bundle_vector = prefix.vector([0] * len(bundles))
    address_vector = prefix.vector([0] * len(addresses))
    prefix.link(root + 8, bundle_vector)
    prefix.link(root + 12, address_vector)
    reused = []
    for number, (name, bundle) in enumerate(bundles.items()):
        slot = bundle_vector + 4 * (number + 1)
        existing = original.bundles.get(name)
        if bundle == existing and all(numbers[dep] == old_numbers[dep] for dep in bundle.direct + bundle.closure):
            reused.append((slot, original.bundle_offsets[old_numbers[name]]))
            continue
        prefix.link(slot, _bundle_row(prefix, bundle, numbers, components[name]))

    for number, (key, address) in enumerate(addresses.items()):
        slot = address_vector + 4 * (number + 1)
        if address == original.addresses.get(key) and numbers[address.bundle] == old_numbers[address.bundle]:
            reused.append((slot, old_addresses[key]))
        else:
            prefix.link(slot, _address_row(prefix, address, numbers))

    # Unchanged rows still point into the original FlatBuffer, including their vtables and vectors.
    prefix.data.extend(bytes(-len(prefix.data) % 8))
    for slot, offset in reused:
        prefix.link(slot, len(prefix.data) + offset)
    substrate = original.raw[PAYLOAD_OFFSET:] if reused else b""
    return original.raw[:PAYLOAD_OFFSET] + bytes(prefix.data) + substrate
