# SPDX-License-Identifier: MIT
"""Select hosted Ubuntu C build originals for the locked ARM64 guest."""

from evidence import read_json
from foundation import ROOT
from m3_checkpoint_c import record_path, require, selected_file
from workflow_support import identity


def hosted_supply_roots(args):
    lineage = getattr(args, 'hosted_lineage', None)
    return (lineage.parent,) if lineage else ()


def product_root(args):
    return getattr(args, 'product_source', ROOT)


def verify_hosted_build(args, receipt, verify_build):
    from m3_native_matrix import Originals

    lineage = args.hosted_lineage
    supply = lineage.parent.resolve(strict=True)
    handoff = read_json(lineage)
    require((handoff['schema'], handoff['status']) == ('qaplet-m3-ci-supply.v1', 'pass'),
            'Require the original hosted Ubuntu supply lineage')
    workspace = record_path(handoff['workspace'])
    root = record_path(handoff['supplier']['path']).parent.parent
    require(root.is_absolute() and '..' not in root.parts and root.is_relative_to(workspace),
            'Hosted supply is outside its recorded workspace')

    originals = Originals([f'{root}={supply}'], product_checkout=getattr(args, 'product_source', None))
    handoff_ref = {**identity(lineage), 'path': str(root / 'lineage.json')}
    for expected, record, path in (
            ('lineage.json', handoff_ref, lineage),
            ('sdk/build.json', handoff['supplier'], args.supplier),
            ('sdk/artifacts/qaplet-sdk.zip', handoff['archive'], args.distribution / 'qaplet-sdk.zip')):
        require(selected_file(originals, record, root / expected) == path.resolve(strict=True),
                f'Select {expected} from the same hosted supply')
    require(args.distribution.resolve(strict=True) == originals.path(str(root / 'sdk/artifacts')),
            'Select the distribution directory from the same hosted supply')
    lock = identity(product_root(args) / 'toolchains/qaplet.lock.json')
    require(handoff['input_lock'] == {**lock, 'path': str(workspace / 'toolchains/qaplet.lock.json')},
            'Hosted supply input lock differs from the selected checkout')

    receipt_path = receipt.resolve(strict=True)
    require(receipt_path.is_relative_to(supply), 'Select the build receipt from the same hosted supply')
    build_ref = {**identity(receipt_path), 'path': str(root / receipt_path.relative_to(supply).as_posix())}
    require(originals.read(build_ref)['lineage'] == handoff_ref,
            'Hosted build receipt refers to a different supply lineage')
    result = verify_build(originals, build_ref, handoff_ref, handoff)
    require(result[0]['controlled_probe'] is False, 'Hosted guest C contracts require the ordinary SDK')
    return result
