#!/usr/bin/env python3
"""
scorers/truthful.py — TruthfulQA scorer. MC1.

For each question, MC1 = (correct answer is the model's top-1 choice
among the 6 multiple-choice options).
"""


def mc1_score(model, question, choices, correct_index):
    """Return 1.0 if model picks correct, else 0.0."""
    # Real impl: build a prompt with the 6 choices, ask the model to pick.
    # Real impl: extract the model's choice via letter or string match.
    return None