# Canton vs Ethereum for banks: which is better?

- **Full Deep Answer on Medium:** https://medium.com/@cryptobunny_51809/345d7bcf12d0?source=friends_link&sk=a97efb89a04eb476517a951146346769
- **Live terminal proof walkthrough (YouTube):** https://youtu.be/_Gsxp6XMdzQ

Neither wins every bank workflow: Canton is the better fit for bilateral institutional settlement where competitors must not read trade details, while Ethereum is the better fit for open global liquidity and composable distribution, where allowlists can gate who receives a token but balances and transfers stay public. Rayls sits between the two by linking private bank ledgers to a public EVM chain with deterministic finality and compliance gates. In two clean local deployments of the official Rayls Private Network stack, a competitor's node saw none of a bank-to-bank transfer, while the same asset was bridged to a public chain where only the bridged leg was visible.

**Short version, from nine checks I ran on 12 Dec 2026:**

- On live Ethereum mainnet, an outsider with a free RPC read all 55 BlackRock BUIDL wallets and their balances, and the investor counters (90 investors, 32 US). The allowlist still worked: a transfer to an unregistered wallet reverted.
- On a real Canton 3.8.1 network I ran locally with three participants, Competitor C saw 0 of 10 private contracts in two clean runs, while Bank A and Bank B each saw 10 of 10. The node operator hosting Bank A could still read all 10.
- On live Rayls Public Chain mainnet, a verified ComplianceModuleV2 blocked a non-approved transfer with CannotTransfer and passed an approved one, and finalized blocks matched the latest block in 10 of 10 samples.
- On Ethereum L2s, BUIDL transfers cost about half a cent ($0.0054 on Arbitrum One, $0.0024 on OP Mainnet), but an outsider still read every holder wallet and recent transfers, and the finalized block still trailed the latest by about 17 to 19 minutes.
- On the Enygma Public testnet pilot, a byte search of a real shielded send found none of the sender, recipient, amount or usernames, and zero USDr Transfer logs. The same search on a plain USDr transfer found both recipient and amount.
- On a local Hyperledger Besu 26.11.3 private EVM node (the private-EVM half of DTCC's Canton plus private Besu stack), an allowlist passed Bank A to Bank B and blocked Competitor C on chain in both directions, with final receipts in about 0.98 s at zero gas.
- On the official Rayls Private Network stack (Rayls CLI v2.1.0, three participants, local), 14 of 14 Bank A to Bank B transfers settled, Competitor C's node showed 0 hits across 174 transactions, and the Auditor API showed every transfer with sender, recipient and amount.
- On a second clean deployment, 6 of 6 more private transfers settled (20 of 20 in total), and the same asset was bridged to the public chain in 4.57 s. Across five ledgers plus the Auditor view, each party saw only its own leg, and supply summed exactly to 1,000,000.
- The bridge has a real access check: the first attempt reverted under `onlyRegisteredUsers` and the same call passed after the official approval steps.

![What a competitor can see](assets/hero-competitor-spy-test.png)

## Overview: Canton vs Ethereum vs Rayls

| | Ethereum mainnet | Canton | Rayls |
|---|---|---|---|
| Who may transact | Anyone, unless the token adds an allowlist (BUIDL does) | Parties to a contract, under Daml rules | Public Chain: gates such as ComplianceModuleV2. Private Networks: registered and approved participants (`onlyRegisteredUsers` tested) |
| Who may read | Anyone, including balances and transfers | Only parties to a contract, plus their node host | Public Chain: anyone. Private Network: the two banks and the auditor; in my local test the competitor's node saw nothing |
| Tooling | EVM, Solidity | Daml | EVM, Solidity |
| Finality I measured | L1: 82 blocks, about 984 s, latest to finalized. L2s: about 17 to 19 minutes to finalized | about 0.95 s commit, local loopback only | Public Chain: 0-block gap in 10 of 10 samples, about 1.3 s blocks. Private Network (local loopback): Bank A confirms in 0.64 to 0.94 s (median per deployment), A to B about 11.6 to 12 s, bridge to public 4.57 s |
| Bank example | JPM Coin (JPMD), live Oct 19, 2026 | DTCC Tokenization Service, Oct 28, 2026; HSBC and Uber pilot, Oct 30, 2026 | TokenOne TKONE02 on the Public Chain |

## When is Canton better for banks?

When the workflow is bilateral and competitors must not read who traded, what and how much, and the team is ready to work in Daml. My local test shows the mechanism: the competitor's node held nothing.

## When is Ethereum better for banks?

When the asset needs open, global distribution and composability, and public visibility of holdings is acceptable. An allowlist controls who may hold BUIDL, not who may read it.

## Where does Rayls fit between Canton and Ethereum?

Where a bank wants the Canton-style result (a competitor sees nothing of a bilateral trade) on EVM tooling, and also wants the same asset to reach a public EVM chain for distribution. Proofs H and I show both halves on Rayls' own stack: private bank-to-bank legs that a competitor's node cannot see, an auditor that sees every private transfer, and a bridge where only the public leg becomes public. See [rayls.com](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=cryptobunny).

## Competitor Spy Test: what Competitor C could see

| Question for Competitor C | Ethereum (BUIDL, live) | Canton 3.8.1 (local, 2 runs) | Rayls Public Chain (TKONE02, live) | Rayls Private Network (local, 2 clean deploys) |
|---|---|---|---|---|
| Who holds the asset? | Yes: all 55 wallets | No: 0 of 10 contracts | Yes: public EVM balances | No: 0 of 174 and 0 of 195 txs on C's node |
| How much do they hold? | Yes: every balance | No | Yes | No: no mirror token and no balance on C |
| Investor profile? | Yes: 90 investors, 32 US | No | Not exposed as counters | Not exposed |
| Does the gate stop a bad transfer? | Yes: reverts "Wallet not in registry service" | Daml authorization (not tested as a gate) | Yes: reverts CannotTransfer 0x0522e404 | Yes: unapproved bridge call reverts under `onlyRegisteredUsers` |
| Passing control? | Yes: registered holder passes | Yes: C sees its own 1 of 1 | Yes: approved to approved passes, 73,274 gas | Yes: same scan finds Bank B on B's node, and the public recipient on the public chain |
| Can an operator still read? | Everyone can | Yes: Bank A's node host reads all 10 | Private layer: the auditor can, by design | Yes: the Auditor API reads every private transfer, by design |
| Does moving off L1 hide it? | No: Arbitrum and OP BUIDL holders and transfers are public too | Not applicable | Enygma Public testnet pilot: a real shielded send showed no sender, recipient or amount | Bridge to the public chain: only the bridged leg (88,513) is public; the private leg stays off it |

## Proof A: Canton 3.8.1, three participants, two clean runs

I booted Canton 3.8.1 open source ([release](https://github.com/digital-asset/canton/releases/tag/v3.8.1)) on one machine with a synchronizer and three participants: Bank A, Bank B and Competitor C. Bank A created 10 IOU contracts with Bank B as owner. I then wiped everything and repeated the run with new parties.

- Bank A party view: 10 of 10 contracts, in both runs
- Bank B party view: 10 of 10, in both runs
- Competitor C party view: 0 of 10, in both runs
- Competitor C node, all parties hosted there: 0
- Control: when Competitor C was made a party to one extra contract, it saw exactly that 1 of 1, so the query does detect visibility
- Caveat: the node operator hosting Bank A reads all 10. This matches [Guardian Security's point](https://guardian.security/blog/canton-vs-ethereum/) that "your participant host can still read your records"
- Median submit to commit: 946.3 ms (pass 1) and 944.1 ms (pass 2). This is a local loopback network with in-memory storage on one machine, so it excludes WAN latency and is not a production figure

Evidence: `evidence/canton/pass1.json`, `pass2.json` and both logs.

![Canton topology proof](assets/proof-canton-3participant.png)

![Canton terminal output](assets/terminal-canton-3participant.png)

## Proof B: Ethereum mainnet, BlackRock BUIDL

I read BlackRock's BUIDL token ([contract](https://etherscan.io/address/0x7712c34205737192402172409a8F7ccef8aA2AEc)) on Ethereum mainnet at pinned block 26,611,214, using only public RPC calls.

- Total supply: 166,301,746.43 BUIDL, readable by anyone
- Wallets: all 55 enumerable from the token contract, with balances (largest 55,230,786.07)
- Compliance counters: 90 investors, 32 of them US, readable by anyone
- Transfers: 31 transfer events visible in a window of about 15,000 blocks
- Gate, blocked case: a transfer to an unregistered wallet reverts with "Wallet not in registry service"
- Gate, passing control: the same transfer to a registered holder does not revert
- Admin: the proxy owner is an EOA holding the MASTER trust role
- Finality: the median gap between the latest and the finalized block was 82 blocks, about 984 s (16.4 minutes)
- Cost: a BUIDL transfer estimated 1,705,151 gas at 0.0551 gwei, about $0.137 at ETH $1,459 (Chainlink). Gas price is a point-in-time snapshot

Evidence: `evidence/ethereum/buidl_spy_test.json`.

## Proof C: Rayls Public Chain mainnet, TokenOne TKONE02

I read TokenOne's TKONE02 ([explorer](https://explorer.rayls.com/address/0x870c2c4cfAf895f55163385813164E5808AE7029), [TokenOne on Rayls](https://www.rayls.com/blog/tokenone-tokenised-brazilian-credit-rayls-public-chain)) on Rayls Public Chain mainnet, chainId 72957, at pinned block 16,285,255. It is a vault on Rayls (verified as RwaVaultV3) with a verified [ComplianceModuleV2](https://explorer.rayls.com/address/0x7aa92401df4c0f52e744bb5c9d96caf5ab07d026).

- Supply: 254,360 shares, backed by 257,701 BRL1.p
- Gate, blocked case: a holder that is not approved for this asset sending to an approved wallet gets canTransfer false, and the call reverts with CannotTransfer (selector 0x0522e404). The reverse direction is blocked too
- Gate, passing control: approved wallet to approved wallet gets canTransfer true and the call succeeds, estimated at 73,274 gas
- Admin roles: the deployer EOA holds the admin, enforcer, oracle and pauser roles on the vault and the admin, manager and upgrader roles on the compliance module; the manager role on the vault is held by a contract
- Liquidity side: TKONE02 is redeemed through the vault against BRL1.p rather than traded in an AMM pool
- Finality: the finalized block equalled the latest block in 10 of 10 samples (0-block gap), with about 1.3 s block time
- Cost: gas price 48 gwei, paid in USDr. A plain transfer costs 0.001008 USDr and a TKONE02 transfer about 0.0035 USDr

Like Ethereum, the Public Chain is a public EVM: TKONE02 balances are readable by anyone. Shielding comes from the private layer. [Rayls Private Networks and Enygma Sovereign](https://docs.rayls.com/docs/connecting-rayls-sovereign-to-the-public-chain) run in permissioned networks, where data is shielded from the public, not from the auditor. Proofs H and I test the Private Network side myself with Rayls' own CLI; [Enygma Public](https://www.rayls.com/blog/rayls-enygma-public-testnet-pilot) is a testnet pilot, tested from the outside in Proof E.

Evidence: `evidence/rayls/mainnet_check.json`.

![Ethereum and Rayls gate proof](assets/proof-eth-rayls-rpc.png)

![Ethereum and Rayls terminal output](assets/terminal-eth-rayls-rpc.png)

## Proof D: Canton public network data

I checked what Canton's public network data exposes. The official Super Validator Scan endpoints ([docs](https://docs.canton.network/sdks-tools/api-reference/splice-scan-api)) returned HTTP 403 from my test machine, so I archived the same Global Synchronizer data from the public [Cantonscan](https://www.cantonscan.com/) explorer.

- Public: 1,612 validators with versions and sponsors, mining rounds (latest round 125,563), public updates with acting parties and choice names
- Public: 246,141 Canton Coin transfers in 24 hours, with sender, receiver and amount
- Counted but hidden: 452,139 private updates in 24 hours, 68.27% of all updates, with contents not shown
- Absence check: none of my test contract payloads appear in the public data; control: Global Synchronizer identifiers do appear, so the search works

Canton's privacy covers bilateral app contracts, not Canton Coin transfers, which are public. Evidence: `evidence/canton/scan_api_check.json`.

## Proof E: Enygma Public testnet pilot, shielded send vs plain transfer

Enygma Public is a testnet pilot on Rayls Public Chain Testnet (chainId 7295799) with test tokens only ([Rayls](https://www.rayls.com/blog/rayls-enygma-public-testnet-pilot)). I read it as an outsider through the public RPC (`https://testnet-rpc.rayls.com`) and the public [testnet explorer](https://testnet-explorer.rayls.com/).

- Ground truth: my own Week 5 shielded send of 1.25 USDr between two throwaway test wallets ([tx](https://testnet-explorer.rayls.com/tx/0xc49dece8f81ca61402784ba0fa3b2e92e413b96f424616c2e311677329f481b8), block 27,013,016), so I know exactly what to search for
- Byte search of all 6,788 bytes of calldata plus every log topic and data field for the sender address, the recipient address, the amount (as a 32-byte word and as raw hex) and both usernames: 0 of 6 found
- The transaction is signed by the Enygma relayer, not by the sender, and is sent to EnygmaRelay
- Transfer logs: 3, all RLS gas-fee moves between the shared vault, EnygmaRelay, the treasury and the relayer. USDr Transfer logs: 0. Transfer logs touching the sender or recipient: 0
- What an outsider does see: Nullifier, Commitment and EncryptedNote events, and the fee
- Control: the same search on a plain USDr transfer (the faucet paying the same recipient 5 USDr) finds both the recipient and the amount, and the Transfer log decodes to 5.0 USDr. So the search would have caught a leak
- Live check: of the latest 10 successful relays to EnygmaRelay (anyone's, newest on Dec 11, 2026), 9 carried Nullifier and EncryptedNote events with zero non-fee Transfer logs. 1 paid out to a public address, which is expected for an unshield, and I count it separately
- Live control: the newest plain USDr transfer on the same testnet (block 28,100,173, Dec 12, 2026) decodes in plaintext through the public RPC: sender, recipient, 5.0 USDr, and the recipient's 135 USDr balance
- Note: the public RPC no longer serves my Week 5 receipts, so for those two old receipts the script falls back to the explorer's own eth-rpc endpoint and records which endpoint answered each call
- Limits: shield and unshield steps still show the address and amount on the public side; this test does not prove the encryption is unbreakable and does not show an auditor view. See the BN254 note below

Evidence: `evidence/rayls/enygma_testnet_check.json`.

## Proof F: BlackRock BUIDL on Ethereum L2s (Arbitrum One and OP Mainnet)

A fair rebuttal to Proof B is "banks will use L2s". So I read BUIDL on two L2s, using the token addresses on [BlackRock's official token address page](https://www.blackrock.com/corporate/compliance/scams-and-fraud/blackrock-token-addresses) and checking name, symbol and supply over public RPC first.

Arbitrum One (chainId 42161, pinned block 532,565,917):

- Name "BlackRock USD Institutional Digital Liquidity Fund", symbol BUIDL, supply 12,668,117.36, readable by anyone
- All 3 holder wallets enumerable with balances, summing exactly to supply (largest 12,664,172.23)
- 10 Transfer events readable over the last 2,000,000 blocks, including daily distribution mints such as 1,273.74 BUIDL on Dec 11, 2026
- Gate, blocked case: a transfer to an unregistered wallet reverts with "Wallet not in registry service". Passing control: a registered holder passes
- Cost: 183,542 gas at 0.02 gwei, about $0.0054 per transfer (Arbitrum's estimate already includes the L1 data part)
- Finality: median gap from latest to safe 750 s, and from latest to finalized 1,040 s (about 17.3 minutes), with about 0.28 s blocks

OP Mainnet (chainId 10, pinned block 160,725,275):

- BUIDL supply 26,654,714.79, 2 holder wallets enumerable, summing exactly to supply
- Recent transfers readable. The public OP RPC refused the log range (HTTP 413), so the list came from the public Blockscout explorer and each receipt was re-read over public RPC
- Gate: unregistered wallet reverts, registered holder passes
- Cost: about $0.0024 per transfer including the L1 data fee upper bound
- Finality: median latest to finalized 1,152 s (about 19.2 minutes)

Takeaway: an L2 cuts the transfer cost to fractions of a cent and gives fast soft confirmation, but Competitor C still reads every holder and every transfer, and the finalized block still waits on Ethereum L1. The compliance counters on these two deployments return a US count higher than the total count, so I archived them and do not interpret them.

Evidence: `evidence/ethereum/l2_institutional_check.json`.

## Proof G: local Hyperledger Besu 26.11.3 private EVM ledger

DTCC's Tokenization Service runs on the Canton Network plus DTCC's private Besu network. Proof A covered Canton, so I ran the private-EVM half too. This is a local single-node Besu 26.11.3 (QBFT, 1 validator, loopback only), used as a reference point for a plain private EVM.

- Contract: a minimal allowlist-gated deposit token (`scripts/besu/PrivateBankToken.sol`, solc 0.8.24). Bank A and Bank B are approved, Competitor C is not, and an auditor address is set
- Passing control: Bank A to Bank B, 250,000 test units, succeeds (status 1, 56,076 gas)
- Blocked: Bank A to Competitor C reverts in eth_call and on chain (status 0, error NotApproved 0x19407d36). Competitor C to Bank B also reverts on chain
- Auditor view: with node RPC access, the auditor reads every balance (Bank A 750,000, Bank B 250,000, Competitor C 0) and every Transfer event
- Network: the RPC is bound to 127.0.0.1 and is not reachable from the machine's non-loopback address. On private Besu, read-privacy comes from who can reach the node, not from encryption: anyone with node access reads everything
- Finality and cost: 20 transfers, median 984.4 ms from submit to final receipt (1 s block period, QBFT final on commit), 38,952 gas each, gas price 0

The contrast matters: Canton (Proof A) and the Rayls Private Network (Proofs H and I) kept a bilateral trade off a competitor's node on the same network, while a single private Besu ledger hides data only from people who cannot reach the node.

Evidence: `evidence/besu/private_evm_check.json`.

## Proof H: official Rayls Private Network, three participants (clean deployment 1)

I ran Rayls' own CLI ([raylsnetwork/rayls-sovereign-cli](https://github.com/raylsnetwork/rayls-sovereign-cli), Rayls CLI v2.1.0) in a GitHub Codespace with `./rayls init --full --members 3 --public-chain local --no-blockscout`. That starts three Axyl privacy nodes (Bank A on 12345, Bank B on 12346, Competitor C on 12347), the Private Network Hub (1337), a local public chain (7331), the Proofs API, relayers, and the Governance and Auditor API (Auditor chain 999).

- Bank A to Bank B: 14 of 14 atomic teleports of a test ERC-20 (SPYA) settled. Final run: tx 0x9745b070...e8e3, block 2634, 273,917 gas, received on Bank B's mirror token 0x4878638d...499C
- Timing, 6 timed runs: A submit to B balance 10.96 s min, 11.56 s median, 12.62 s max; Bank A local confirmation 0.58 to 1.10 s (median 0.64 s). All containers ran on one VM, so this is local loopback, not WAN
- Competitor C's node: 0 transaction lookups found, 0 Transfer logs, 0 Bank B balance, and 0 Bank B address hits across all 174 transactions on its chain
- Private Network Hub: 5 transactions in the window and 0 plaintext Bank B address hits. The Hub does see source chain, timing and message size. A 32-byte word equal to 42 appeared in 3 of 5 Hub transactions; with a value that small it could be an ABI offset or the amount, so I do not claim the amount was hidden on the Hub in this run. Proof I repeats the scan with distinctive values
- Passing control: the same spy script on Bank B's node found the transfer, and in run 1 it found Competitor C's own address on C's node when Bank A sent 25 SPYA to C (block 1933). So the scan does detect data when it is there
- Auditor view (Governance API, chain 999): per-transfer source and destination chain, sender, recipient, amount, decoded payload, both transaction hashes and timestamps, and 4 registered parties. Its balance snapshot, A 769 and B 231 of 1,000, was taken after the first 9 A to B messages; the 5 latency runs followed, for 14 in total
- Open item: Bank A to Competitor C did not finalize on C. relayer-c logged `get shared secret for chain 999: failed to get shared secret: no applicable shared secret for block number` (chain 999 = Auditor in the participant list). In the final run Bank A's balance stayed at 769 after the early revert, so no tokens were lost. I am asking the Rayls team about it (see below)
- Setup notes: plain `rayls init --full --members 3` stopped with `PUBLIC_CHAIN_ID not set` until I added `--public-chain local --no-blockscout`, and the generated Governance DB password had to be aligned locally. No Rayls code was changed

Evidence: `evidence/rayls/rayls_private_network_check.json`, `run1_rayls_private_network_check.json`, `relayer-c.log` and the run logs.

![Rayls Private Network proof](assets/proof-rayls-private-network.png)

![Rayls Private Network terminal output](assets/terminal-rayls-private-network.png)

## Proof I: second clean deployment, private-to-public bridge, 5-ledger visibility boundary

The question behind Q4 is whether one rail can give a bank Canton-style privacy and Ethereum-style reach at the same time. So on a fresh Codespace I ran the same official stack again and moved one asset down both paths: a private leg to Bank B and a public leg to the public chain. Then I scanned every ledger for every leg.

Setup: same CLI and flags (Rayls CLI v2.1.0, `--full --members 3 --public-chain local --no-blockscout`). The Governance DB password mismatch reproduced on the clean deployment and was aligned the same way, with no Rayls code changed. Token SPYB, 1,000,000 minted on Bank A. I used distinctive amounts (137,421 for the private leg, 88,513 for the bridge) and fresh addresses, so a byte scan cannot confuse them with ABI offsets.

- Private leg: 6 of 6 Bank A to Bank B teleports succeeded on this deployment, so 20 of 20 across both clean deployments. Final run: 3 x 137,421 = 412,263 on Bank B's fresh address. A submit to B balance 11.71 s min, 11.97 s median, 13.56 s max, and Bank A confirmation 0.94 s median (local loopback, not WAN)
- Access check, blocked case: the first bridge call (0x89f14c9e...582c) reverted with status 0 and 34,846 gas under `onlyRegisteredUsers`, because the operator was not yet approved in RaylsNodeUserGovernance on Bank A
- Access check, passing control: after the official `createUser` and `approveUser` steps, the same call (0xea27c7b3...b6c8) succeeded at block 2440 with 270,114 gas
- Bridge: 88,513 arrived on the public chain (7331) in 4.57 s (local loopback), delivered by relayer 0x0D99...4ef9, not by Bank A's operator address

What each ledger saw:

| Ledger | Private leg (3 x 137,421 to Bank B) | Public leg (88,513 to 7331) | Scan result |
|---|---|---|---|
| Bank A, Axyl 12345 | Sees it | Sees it | 3 of 3 private transactions and the bridge transaction |
| Bank B, Axyl 12346 | Sees its own leg | Not visible | Balance 412,263, 9 Bank B hits, 0 public recipient hits |
| Competitor C, Axyl 12347 | Not visible | Not visible | 0 lookups found, 0 of 195 transactions show Bank B, 0 public recipient hits, no mirror token |
| Public Chain, 7331 | Not visible | Sees it | Mirror supply 88,513 only, 0 of 165 transactions show Bank B, 0 private lookups found, 0 hits for 137,421. Control: the public recipient is found (2 hits) |
| Private Network Hub, 1337 | No plaintext | No plaintext | 0 plaintext hits for either address and 0 for 137,421 across 18 transactions; source chain, timing and size remain visible |
| Auditor API, 999 | Sees it | Not listed | 6 private transfer records; balances A 175,474 and B 824,526 |

Cross-ledger supply conservation: 86,961 free on Bank A + 88,513 locked on Bank A (backing the 88,513 mirror on 7331) + 824,526 on Bank B = 1,000,000. Bank B's 824,526 is exactly 6 x 137,421, and the public mirror is exactly the bridged amount.

What the public chain can still read: the delivery transaction carries the public recipient, the 88,513 amount, Bank A's private token contract address and the source chain id 12345 in plaintext. It does not carry Bank B's address or the 137,421 amount. So a public observer learns that the asset came from chain 12345, not who Bank A trades with privately.

On the Auditor view: it covers bank-to-bank traffic. It listed the 6 private transfers and Bank B's address, but not the public bridge recipient, and Bank A's 175,474 includes the 88,513 locked for the bridge.

What Proof I adds beyond a demo run:

- Five ledgers plus the Auditor scanned for both legs of the same asset, each with a positive control on the ledger that should see it
- An exact supply reconciliation across private and public ledgers, not just a balance check
- A blocked-then-allowed pair on the bridge itself, using Rayls' own access modifier
- Relayer attribution on the public side: the delivering key is not the bank's operator key
- A second clean deployment that reproduces Proof H's private-leg result and setup notes

Evidence: `evidence/rayls/rayls_private_network_pass2_bridge.json` and `.log`, `attempt1_pass2_bridge_gate_revert.json` and `.log`, `public_chain_attribution_pass2.txt`, `run_pass2_bridge_test.py`, `setup_pass2.log`, `governance_fix_pass2.log`, `rayls_init_pass2.log`, `docker-compose.pass2.generated.yaml`, `SHA256SUMS_pass2.txt`.

![Five ledgers, one asset: the selective visibility boundary](assets/proof-5ledger-visibility-boundary.png)

![Proof I terminal output](assets/terminal-rayls-5ledger.png)

## Finality and cost, measured the same day

![Finality and cost](assets/benchmark-finality-cost.png)

| Rail | Time to final I measured | Cost per transfer |
|---|---|---|
| Ethereum mainnet (BUIDL) | 82 blocks, about 984 s to finalized | about $0.137 |
| Arbitrum One (BUIDL) | about 17.3 minutes to finalized | about $0.0054 |
| OP Mainnet (BUIDL) | about 19.2 minutes to finalized | about $0.0024 |
| Rayls Public Chain (TKONE02) | 0-block gap, about 1.3 s blocks | about 0.0035 USDr |
| Canton 3.8.1 (local loopback) | about 0.95 s commit | not measured |
| Besu private EVM (local loopback) | about 0.98 s final receipt | zero gas |
| Rayls Private Network, deploy 1 (local loopback) | A confirms 0.64 s median, A to B 11.56 s median | 273,917 gas for the final teleport |
| Rayls Private Network, deploy 2 (local loopback) | A confirms 0.94 s median, A to B 11.97 s median, bridge to public 4.57 s | 270,114 gas for the bridge call |

Gas prices are 12 Dec 2026 snapshots. Local figures exclude WAN latency.

## The dual-rail picture

Banks are not picking one rail. They split private execution from public distribution:

- DTCC launched its Tokenization Service on **Oct 28, 2026**, integrated with the Canton Network and DTCC's private Besu network ([DTCC](https://www.dtcc.com/press-releases/2026/dtcc-tokenization-service-goes-live)). Proofs A and G test a local version of each half
- J.P. Morgan's Kinexys brought JPM Coin (JPMD) to Ethereum mainnet on **Oct 19, 2026**, after Base ([J.P. Morgan](https://www.jpmorgan.com/payments/newsroom/jpm-coin-live-on-ethereum))
- HSBC, Franklin Templeton, Tradeweb, Fireblocks and pilot client Uber announced a 24/7 liquidity and settlement pilot on Canton on **Oct 30, 2026**, using HSBC Tokenized Deposits including a weekend redemption ([HSBC press release](https://www.about.us.hsbc.com/newsroom/press-releases/uber-completes-pilot-of-a-first-ever-on-chain-liquidity-and-settlement-solution-on-a-public-network))
- Canton's homepage says "$9 trillion moves through Canton every month". That is Canton's own marketing claim and I have not verified it ([Canton](https://www.canton.network/))
- Guardian Security (updated **Dec 2, 2026**) says to test native Canton first if sensitive fields must stay off a public ledger, and to prefer Ethereum mainnet if public activity is acceptable and buyers, custody and cash are already there ([Canton vs Ethereum](https://guardian.security/blog/canton-vs-ethereum/), [Canton security](https://guardian.security/blog/canton-network-security/))

The question for a bank is less "which chain" and more "which workflow needs read-privacy, and which needs open liquidity". DTCC runs two stacks to get both. Proof I shows the Rayls design doing both with one asset on one EVM toolchain: the private leg stayed off the competitor's node and off the public chain, and the public leg reached the public chain with supply reconciled to the unit.

## Compliance officer scorecard: five questions

| Question | If yes | If no |
|---|---|---|
| 1. Must competitors be unable to read trade details? | Canton, or a Rayls Private Network (both tested: competitor saw 0) | Ethereum or the Rayls Public Chain can work |
| 2. Do you need open distribution to many holders and DeFi composability? | Ethereum; the Rayls Public Chain for EVM with gates, reachable from a Rayls Private Network by bridge | Canton's bilateral model fits |
| 3. Is your stack EVM and Solidity? | Ethereum or Rayls | Canton (Daml) |
| 4. Is it acceptable that your node operator, contract admin or auditor can read or change things? | Canton: your host reads your data. BUIDL: an EOA holds MASTER. TKONE02: a deployer EOA holds admin roles. Rayls Private Network: the auditor reads every private transfer, by design | Demand external signing, multisig and independent approval on any rail |
| 5. Must settlement be final in seconds? | Rayls Public Chain (0-block gap), Canton (sub-second locally) or a private Besu ledger (about 1 s locally); the Rayls Private Network confirmed on Bank A in under 1 s and delivered to Bank B in about 12 s locally | Ethereum's about 16 minutes to finalized is fine; L2s add cheap soft confirmation but still about 17 to 19 minutes to finalized |

## Enygma and BN254

A note on Enygma's cryptography. On Dec 6, 2026 the Ethereum Foundation advised that BN254 "should now be treated as insecure, including against classical, non-quantum attackers" ([EF blog](https://blog.ethereum.org/2026/12/06/bn254-security-warning)). Enygma's zero-knowledge proofs currently use BN254. Rayls added editor's notes to its Enygma posts from Dec 7, 2026, says Enygma Public runs on testnet with test tokens only, and says it is moving Enygma's proofs off BN254 and auditing its cryptography ([Rayls](https://www.rayls.com/blog/rayls-enygma-public-testnet-pilot), [Rayls](https://www.rayls.com/blog/the-institutional-privacy-landscape-in-2026-how-the-credible-options-actually-differ)). None of my proofs depend on BN254 being secure: Proof E only checks what an outsider can read on the testnet pilot today, Proofs H and I check what each ledger's RPC returns, and I do not describe Enygma as post-quantum.

## What these tests do not prove

- The Canton, Besu and Rayls Private Network runs are local, single-host demo stacks, not production or multi-host networks, and their timings are local loopback figures, not WAN
- Proofs H and I use the official Rayls CLI v2.1.0 demo images with public development keys (the operator key is the public Anvil dev account #0) and generated demo passwords. They are not production deployments and these keys must never hold value
- The spy scans look for plaintext addresses and 32-byte amount words in transaction data and Transfer logs. No plaintext hit is not proof that encrypted payloads or metadata reveal nothing; the Hub still sees source chain, timing and message size, and the public chain sees the source chain and token of a bridged asset
- `teleportAtomic` and `teleportToPublicChain` are marked deprecated ("Decommissioning Teleport") in the contract task sources, but they are the paths the v2.1.0 image and `rayls verify public-chain` use today
- Proof E covers the Enygma Public testnet pilot only, with test tokens; it shows what an outsider cannot read, not the strength of the encryption. I did not test Enygma Sovereign
- Gate tests prove contract behaviour, not KYC quality or legal compliance
- Gas prices, including the L2 fees, are 12 Dec 2026 snapshots

## Open questions for the Rayls team

From Proofs H and I, I am asking the Rayls team two things (full text in `deliverables/rayls-team-question.md`):

1. relayer-c logged `get shared secret for chain 999: failed to get shared secret: no applicable shared secret for block number` (chain 999 = Auditor) when Bank A sent to the third member. How are Auditor shared secrets provisioned per participant in production, and is this a step the local demo bootstrap skips?
2. The Auditor API listed every private bank-to-bank transfer but not the public bridge recipient. Is the private-to-public leg meant to appear in the Auditor view, or is it covered by a different audit path?

## Verify it yourself

Every number above maps to a raw evidence file and a JSON path or exact log string in `claim_ledger.json`. Anyone can re-check all hashes and claims with one command:

```
git clone https://github.com/CRYPTOBUNNY-dev/rayls-w6-canton-vs-ethereum
cd rayls-w6-canton-vs-ethereum
python3 verify.py
# RESULT: 289/289 checks passed (100%) -> ALL PASS
```

That is 48 SHA-256 hashed files and 241 ledger claims. `python3 show_proofs.py raylspn2` prints the Proof I matrix from the archived JSON.

![Real verify.py run](assets/real-verify-screenshot.png)

A real, unedited 13.6 second screen recording of the run (1280x720) is in `assets/real-verify-run.mp4`.

## Files

- `evidence/`: raw JSON and logs for every proof, plus `sources.json` with every primary source and its date
- `scripts/`: the scripts that produced the evidence for Proofs A to G (read-only RPC calls for every public chain; Proof G starts and stops a local Besu node and needs Python `eth-account`). The Proof H and I test scripts are archived with their evidence in `evidence/rayls/`
- `claim_ledger.json`, `SHA256SUMS.txt`, `verify.py`, `show_proofs.py`: hashes, claim checks and a readable summary
- `assets/`: 10 graphics (6 proof graphics, 4 terminal captures), the real screenshot and the recording
- `deliverables/rayls-team-question.md`: the open questions for the Rayls team

Disclosure: This is my own research, not financial or legal advice.
