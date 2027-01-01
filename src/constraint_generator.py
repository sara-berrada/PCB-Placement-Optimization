"""Génération reproductible de contraintes PCB synthétiques."""

import math
import random
from itertools import combinations
from statistics import median


def reference_placement(components, outline):
    """Placement par rangées, centré dans le contour."""
    W, H = outline
    if not components or W <= 0 or H <= 0:
        raise ValueError("Instance ou contour invalide.")

    ordered = sorted(
        components, key=lambda c: c["height"], reverse=True
    )
    positions = []
    x, y, row_height = 0, 0, 0

    for c in ordered:
        w, h = c["width"], c["height"]

        if not 0 < w <= W or not 0 < h <= H:
            raise ValueError("Composant hors contour.")

        if x + w > W:
            x = 0
            y += row_height
            row_height = 0

        if y + h > H:
            raise ValueError("Placement de référence impossible.")

        positions.append({
            "id": c["id"],
            "x": x,
            "y": y,
            "width": w,
            "height": h
        })
        x += w
        row_height = max(row_height, h)

    largeur = max(p["x"] + p["width"] for p in positions)
    hauteur = max(p["y"] + p["height"] for p in positions)

    dx = (W - largeur) / 2
    dy = (H - hauteur) / 2

    for p in positions:
        p["x"] += dx
        p["y"] += dy

    return positions


def distance_bord_a_bord(a, b):
    gx = max(
        0,
        b["x"] - (a["x"] + a["width"]),
        a["x"] - (b["x"] + b["width"])
    )
    gy = max(
        0,
        b["y"] - (a["y"] + a["height"]),
        a["y"] - (b["y"] + b["height"])
    )
    return math.hypot(gx, gy)


def generate_thermal_constraints(
    positions, seed=42, ratio=0.10, k_th=0.25
):
    """Sélection de paires réalisables pour un seuil thermique synthétique."""
    if not 0 < ratio <= 1:
        raise ValueError("Ratio thermique invalide.")
    if not math.isfinite(k_th) or k_th <= 0:
        raise ValueError("Coefficient thermique invalide.")
    if len(positions) < 2:
        raise ValueError("Deux composants au minimum sont nécessaires.")

    rng = random.Random(seed)
    n = len(positions)

    dimension_ref = median(
        min(p["width"], p["height"])
        for p in positions
    )
    d_th = k_th * dimension_ref
    n_pairs = max(1, round(ratio * n))

    candidates = [
        [a["id"], b["id"]]
        for a, b in combinations(positions, 2)
        if distance_bord_a_bord(a, b) >= d_th
    ]

    if not candidates:
        raise ValueError("Aucune paire thermique admissible.")

    thermal_pairs = rng.sample(
        candidates, min(n_pairs, len(candidates))
    )
    return thermal_pairs, d_th


def generate_dmax(positions, terminals, nets):
    """Longueur maximale entre les centres des paires connectées."""
    centers = {
        p["id"]: (
            p["x"] + p["width"] / 2,
            p["y"] + p["height"] / 2
        )
        for p in positions
    }
    centers.update({
        t["id"]: (t["x"], t["y"])
        for t in terminals
    })

    d_max = 0.0
    for net in nets:
        for a, b in combinations(net, 2):
            if a != b:
                xa, ya = centers[a]
                xb, yb = centers[b]
                d_max = max(d_max, math.hypot(xa - xb, ya - yb))

    if d_max <= 0:
        raise ValueError("Impossible de déterminer d_max.")

    return d_max


def generate_constraints(
    instance, seed=42, ratio=0.10, k_th=0.25
):
    positions = reference_placement(
        instance["components"],
        instance["metadata"]["outline"]
    )

    thermal_pairs, d_th = generate_thermal_constraints(
        positions, seed=seed, ratio=ratio, k_th=k_th
    )

    d_max = generate_dmax(
        positions, instance["terminals"], instance["nets"]
    )
    return {
        "thermal_pairs": thermal_pairs,
        "d_th": d_th,
        "d_max": d_max
    }
