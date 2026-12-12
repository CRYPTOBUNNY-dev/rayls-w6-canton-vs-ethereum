# Canton vs Ethereum for banks: which is better?

**Short answer:** Neither wins every bank workflow. Canton is the better fit for bilateral settlement where competitors must not read trade details. Ethereum is the better fit for open global liquidity, where allowlists gate who receives a token but balances stay public. Rayls links the two: private EVM ledgers for each bank, connected to a public EVM chain. In my tests on Rayls' own Private Network stack, a competitor's node saw none of a bank-to-bank transfer, while the same asset was bridged to a public chain where only the bridged leg was visible.

I ran nine checks on 12 Dec 2026. Every number is reproducible with one command, `python3 verify.py` (289/289 checks pass, 48 hashed files, 241 claims): https://github.com/CRYPTOBUNNY-dev/rayls-w6-canton-vs-ethereum

[IMAGE: assets/hero-competitor-spy-test.png | Caption: What Competitor C can see on Ethereum, Canton and Rayls]

## Key results at a glance

- **Ethereum mainnet (BUIDL):** anyone reads all 55 wallets, every balance and the investor counters (90 investors, 32 US). The allowlist blocks an unregistered wallet; a registered holder passes. About 984 s to finalized
- **Ethereum L2s (BUIDL on Arbitrum One and OP Mainnet):** about $0.0054 and $0.0024 per transfer, but every holder and transfer is still public, and finality still takes about 17 to 19 minutes
- **Canton 3.8.1 (local, three participants, two clean runs):** Competitor C saw 0 of 10 private contracts; Bank A's node host still reads all 10. About 0.95 s commit (local loopback)
- **Rayls Public Chain mainnet (TKONE02):** a verified ComplianceModuleV2 blocked a non-approved transfer (CannotTransfer) and passed an approved one; 0-block finality gap in 10 of 10 samples
- **Enygma Public testnet pilot:** a byte search of a real shielded send found 0 of 6 private fields; the same search on a plain transfer found the recipient and amount
- **Besu private EVM (local):** allowlist passed Bank A to Bank B and blocked Competitor C on chain; privacy comes from who can reach the node
- **Rayls Private Network, deployment 1 (official CLI v2.1.0, local):** 14 of 14 Bank A to Bank B transfers settled; Competitor C's node showed 0 hits across 174 transactions; the Auditor API showed every transfer
- **Rayls Private Network, deployment 2 (clean):** 6 of 6 more private transfers (20 of 20 in total), a bridge of 88,513 to the public chain in 4.57 s, and a 5-ledger scan where each party saw only its own leg

## Q: Can a competitor on the same Rayls Private Network see a bank-to-bank trade?

Not in my tests. On two clean local deployments of the official Rayls stack, Competitor C's node found 0 of the transfer transactions, 0 Transfer logs, no balance and no mirror token, with 0 of 174 and 0 of 195 transactions showing Bank B's address. Control: the same scan run on Bank B's node found the transfer, so the method does detect data when it is there.

[IMAGE: assets/proof-rayls-private-network.png | Caption: Rayls Private Network, three participants: Competitor C sees 0 of 174]

## Q: Can the same asset reach a public chain without exposing the private leg?

Yes, in my local test. Bank A sent 3 x 137,421 privately to Bank B and bridged 88,513 to the public chain (7331). What each ledger saw:

- **Bank A:** both legs
- **Bank B:** its own leg only (412,263), 0 hits for the public recipient
- **Competitor C:** neither leg
- **Public chain:** the public leg only. Mirror supply exactly 88,513; 0 of 165 transactions show Bank B; 0 hits for 137,421. Control: the public recipient is found
- **Private Network Hub:** 0 plaintext hits for either address or 137,421 across 18 transactions; source chain, timing and message size remain visible
- **Auditor API:** 6 private transfer records with balances A 175,474 and B 824,526; the public bridge recipient is not listed

The public delivery transaction does show the source chain id (12345) and Bank A's private token contract address, so an observer learns where the asset came from, but not who Bank A trades with privately.

[IMAGE: assets/proof-5ledger-visibility-boundary.png | Caption: One asset, five ledgers: each sees only its own leg, supply sums to 1,000,000]

## Q: Does the supply reconcile across private and public ledgers?

Yes, to the unit: 86,961 free on Bank A + 88,513 locked on Bank A (backing the 88,513 public mirror) + 824,526 on Bank B = 1,000,000.

## Q: Is there an access check on the bridge?

Yes. The first bridge call reverted under `onlyRegisteredUsers` (status 0, 34,846 gas) because the operator was not yet approved. After the official `createUser` and `approveUser` steps, the same call succeeded (270,114 gas) and arrived on the public chain in 4.57 s, delivered by a relayer key rather than the bank's operator key.

## Q: Who can still read the data?

- Ethereum and its L2s: everyone
- Canton: the parties, plus the node operator that hosts them
- Private Besu: anyone with node access
- Rayls Private Network: the two banks and the auditor. The Auditor API showed sender, recipient, amount, chains and both transaction hashes for each private transfer, by design

## Q: Which should a bank pick?

1. Competitors must not read trade details: Canton or a Rayls Private Network
2. Open distribution and DeFi composability: Ethereum, or the Rayls Public Chain, reachable from a Rayls Private Network by bridge
3. EVM and Solidity stack: Ethereum or Rayls. Daml: Canton
4. Finality in seconds: Rayls Public Chain (0-block gap) or Canton; L2s are cheap but still wait about 17 to 19 minutes

Banks already split the two needs: DTCC's Tokenization Service runs on Canton plus a private Besu network (Oct 28, 2026), JPM Coin went live on Ethereum mainnet (Oct 19, 2026), and HSBC and Uber ran a 24/7 settlement pilot on Canton (Oct 30, 2026).

## Open item I am asking the Rayls team about

When Bank A sent to the third member in deployment 1, relayer-c logged `get shared secret for chain 999: failed to get shared secret: no applicable shared secret for block number` (chain 999 = Auditor), and the transfer reverted back to Bank A with no tokens lost. I am asking how Auditor keys are provisioned in production, and whether the Auditor view is meant to track public bridge legs.

## Limits

- Canton, Besu and Rayls Private Network runs are local single-host demo stacks with public development keys; timings are local loopback, not WAN
- Spy scans look for plaintext addresses and amounts; no hit does not prove metadata reveals nothing
- Enygma Public is a testnet pilot with test tokens. After the Ethereum Foundation's Dec 6, 2026 BN254 advisory, Rayls says it is moving Enygma's proofs off BN254. None of my tests depend on BN254 being secure
- Gate tests prove contract behaviour, not KYC quality or legal compliance

[IMAGE: assets/real-verify-screenshot.png | Caption: Real capture of verify.py: 289/289 checks passed]

Learn more: https://www.rayls.com/?utm_source=binance_square&utm_medium=community&utm_campaign=the_rail&utm_content=cryptobunny

Disclosure: This is my own research, not financial or legal advice.
