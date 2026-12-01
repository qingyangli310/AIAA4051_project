# Frozen movement weights for TextVerifierV9

The user-provided `checkpoint-best.zip` matches the v7 movement checkpoint
from job 909760 used in the archived TextVerifierV9 Dev100 run.

- Encoder SHA-256: `70d2bc4aa8ae9296bf7a019fc26a8e176afc0b3f04a1e936f4d4d13dbeb582c2`.
- Step-head SHA-256: `73587dccdb34b1eddf49c51b5f7cc92d0888a862035139f6357f528886d90c35`.

Both weight files use Git LFS. TextVerifierV9 additionally requires the
original Flan-T5-base snapshot, SHA-256
`1dfb70afdcedceb9f9fae2f9b68e004ad934361fb35b9b2bd50b45ea90790fc8`.
It uses the fixed coordinate threshold `-0.2637810707092285`.
See `docs/VERIFIER_TEXT_V9_RUNBOOK.md`.
