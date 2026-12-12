# Questions for the Rayls team (paste-ready)

Context: from Proofs H and I, two clean local deployments of the official Rayls CLI v2.1.0 demo stack. Post one of these in the Rayls Discord or on X, then quote any reply in the README and article.

## Version 1: Rayls Discord

Hi Rayls team, a question from running rayls-sovereign-cli v2.1.0 locally with ./rayls init --full --members 3 --public-chain local --no-blockscout, in two clean deployments.

What worked: Bank A to Bank B teleports settled 20 of 20 times, the Auditor API showed each private transfer, and a Bank A to Public Chain (7331) bridge of 88,513 arrived in 4.57 s after createUser and approveUser.

What did not finalize: Bank A to the third member (Participant 12347). The transfer did not complete on that node and reverted back to Bank A with no tokens lost. relayer-c logged:

get shared secret for chain 999: failed to get shared secret: no applicable shared secret for block number

(chain 999 = Auditor in the participant list)

Two questions:
1. Is this an Auditor key handshake the local demo bootstrap skips for the third member? How are Auditor shared secrets provisioned per participant in production?
2. The Auditor API listed the 6 bank-to-bank transfers but not the public bridge recipient. Is the private-to-public leg meant to appear in the Auditor view, or is it covered by a different audit path?

Evidence and scripts: https://github.com/CRYPTOBUNNY-dev/rayls-w6-canton-vs-ethereum

## Version 2: X (under 280 characters)

Q for @RaylsLabs: rayls-sovereign-cli v2.1.0, 3-member local demo, A to C stalled: "get shared secret for chain 999: failed to get shared secret: no applicable shared secret for block number" (999 = Auditor). How are Auditor keys provisioned in prod? Are bridge legs in Auditor?
