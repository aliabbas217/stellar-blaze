"""Experiment code of the model v2 bake-off (docs/research/2026-11-19-model-v2-plan.md).

Nothing in here is imported by serving (``stellar_blaze.*``): these are research harnesses that read the gold pair
file directly under ADR 0070 (2026 is a development fold for v2) and write labelled result files to
``artifacts/eval/dev3/``. Every v2 number is "development, leave-one-summer-out; not pre-registered".
"""
