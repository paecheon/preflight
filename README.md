# Preflight

Live on Gno.land mainnet: https://gno.land/r/g1ccpd4x46qhs5jtg66h5r5uwrpnrs9790j6maxy/preflight

Check a Gno package before a permanent mainnet deploy, then record what you checked on chain.

**A pass is not a security audit.** Checks are heuristics, and on-chain reports are self-reported.

## Use

    python3 cli/preflight.py path/to/package --rpc https://rpc.gno.land:443

Checks: module path, path availability, `gno.land/` imports on the target chain, unsupported
features, risky patterns, tests, `Render`. Prints a source hash and a rough storage deposit.
For gas, simulate with `gnokey ... -simulate only`.

## Test

    (cd cli && python3 test_preflight.py)
    (cd realm && gno test . && gno lint .)

## Deploy the realm

Set `module` in `realm/gnomod.toml` to `gno.land/r/YOUR_ADDRESS/preflight`, then:

    gnokey maketx addpkg -pkgpath gno.land/r/YOUR_ADDRESS/preflight -pkgdir realm \
      -gas-fee 20000ugnot -gas-wanted 20000000 \
      -chainid onyx-1 -remote https://rpc.onyx.testnets.gno.land:443 -broadcast YOUR_KEY

## Publish a report

Use the values on the `report args` line:

    gnokey maketx call -pkgpath gno.land/r/YOUR_ADDRESS/preflight -func Publish \
      -args PKGPATH -args HASH -args ERRORS -args WARNINGS \
      -gas-fee 10000ugnot -gas-wanted 10000000 \
      -chainid onyx-1 -remote https://rpc.onyx.testnets.gno.land:443 -broadcast YOUR_KEY
