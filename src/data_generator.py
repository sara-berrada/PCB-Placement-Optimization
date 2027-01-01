from pathlib import Path
from itertools import combinations
from functools import lru_cache

import random
import math
import numpy as np

from src.data_loader import load_benchmark
from src.constraint_generator import generate_constraints
import json
ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw" / "benchmarks" / "GSRC"
@lru_cache(maxsize=1)
def load_references():

    references = {}

    for block_path in RAW.glob("*.block"):

        instance = load_benchmark(
            block_path,
            block_path.with_suffix(".nets")
        )

        n = len(instance["components"])

        references[n] = instance

    return dict(sorted(references.items()))

def reference_instance(n):

    references = load_references()

    closest = min(
        references,
        key=lambda size: abs(size - n)
    )

    return references[closest]

def calculate_density(components, nets):

    ids = {c["id"] for c in components}
    n = len(ids)

    edges = set()

    for net in nets:
        mobile = sorted(set(net) & ids)
        edges.update(combinations(mobile, 2))

    return 2 * len(edges) / (n * (n - 1)) if n > 1 else 0

def calibrate(n):

    if not 10 <= n <= 300:
        raise ValueError("Choisir entre 10 et 300 composants.")

    references = load_references()

    sizes = list(references.keys())

    terminals = []
    nets = []
    occupations = []
    densities = []

    for instance in references.values():

        W, H = instance["metadata"]["outline"]

        area = sum(
            c["width"] * c["height"]
            for c in instance["components"]
        )

        terminals.append(len(instance["terminals"]))
        nets.append(len(instance["nets"]))
        occupations.append(area / (W * H))

        densities.append(
            calculate_density(
                instance["components"],
                instance["nets"]
            )
        )

    return {
        "n_components": n,
        "n_terminals": round(np.interp(n, sizes, terminals)),
        "n_nets": round(np.interp(n, sizes, nets)),
        "occupation": float(np.interp(n, sizes, occupations)),
        "density": float(np.interp(n, sizes, densities))
    }
#Vérification de la faisabilité
def generate_components(n, seed=42):

    rng = random.Random(seed)

    reference = reference_instance(n)

    sampled = rng.choices(
        reference["components"],
        k=n
    )

    return [
        {
            "id": f"B{i+1}",
            "width": c["width"],
            "height": c["height"]
        }
        for i, c in enumerate(sampled)
    ]
#Vérification de la faisabilité
def is_feasible(components, outline):

    W, H = outline

    ordered = sorted(
        components,
        key=lambda c: c["height"],
        reverse=True
    )

    x, y, row_height = 0, 0, 0

    for c in ordered:

        w, h = c["width"], c["height"]

        if w > W or h > H:
            return False

        if x + w > W:
            y += row_height
            x = 0
            row_height = 0

        if y + h > H:
            return False

        x += w
        row_height = max(row_height, h)

    return True

#Génération des dimensions du PCB
def generate_outline(components, occupation):

    total_area = sum(
        c["width"] * c["height"]
        for c in components
    )

    side = max(
        math.ceil(math.sqrt(total_area / occupation)),
        max(c["width"] for c in components),
        max(c["height"] for c in components)
    )

    while not is_feasible(components, [side, side]):
        side = math.ceil(side * 1.05)

    return [side, side]
def generate_terminals(n_terminals, outline, seed=42):

    rng = random.Random(seed)

    W, H = outline

    positions = (
        [(x, 0) for x in range(W + 1)]
        + [(x, H) for x in range(W + 1)]
        + [(0, y) for y in range(1, H)]
        + [(W, y) for y in range(1, H)]
    )

    if n_terminals > len(positions):
        raise ValueError("Nombre de positions disponibles insuffisant.")

    selected = rng.sample(positions, n_terminals)

    return [
        {
            "id": f"T{i+1}",
            "x": x,
            "y": y
        }
        for i, (x, y) in enumerate(selected)
    ]

def net_patterns(n):

    reference = reference_instance(n)

    component_ids = {
        c["id"] for c in reference["components"]
    }

    terminal_ids = {
        t["id"] for t in reference["terminals"]
    }

    return [
        (
            len(set(net) & component_ids),
            len(set(net) & terminal_ids)
        )
        for net in reference["nets"]
    ]
def generate_nets(components, terminals, n_nets, seed=42):

    rng = random.Random(seed)

    component_ids = [c["id"] for c in components]
    terminal_ids = [t["id"] for t in terminals]

    patterns = net_patterns(len(components))

    with_terminal = [
        nc for nc, nt in patterns
        if nt == 1 and 1 <= nc <= len(component_ids)
    ]

    without_terminal = [
        nc for nc, nt in patterns
        if nt == 0 and 2 <= nc <= len(component_ids)
    ]

    if n_nets < len(terminal_ids):
        raise ValueError("Nombre de nets insuffisant.")

    nets = []

    for terminal in terminal_ids:

        nc = rng.choice(with_terminal)

        net = rng.sample(component_ids, nc)
        net.append(terminal)

        nets.append(net)

    while len(nets) < n_nets:

        nc = rng.choice(without_terminal)

        nets.append(rng.sample(component_ids, nc))

    rng.shuffle(nets)

    return nets
def generate_instance(n_components, seed=42):

    # Générateur principal de l'instance
    rng = random.Random(seed)

    # Génération de graines indépendantes
    seed_components = rng.getrandbits(64)
    seed_terminals = rng.getrandbits(64)
    seed_nets = rng.getrandbits(64)
    seed_constraints = rng.getrandbits(64)

    params = calibrate(n_components)

    components = generate_components(
        n_components,
        seed_components
    )

    outline = generate_outline(
        components,
        params["occupation"]
    )

    side = max(
        outline[0],
        math.ceil(params["n_terminals"] / 4)
    )

    outline = [side, side]

    terminals = generate_terminals(
        params["n_terminals"],
        outline,
        seed_terminals
    )

    nets = generate_nets(
        components,
        terminals,
        params["n_nets"],
        seed_nets
    )

    instance = {
        "metadata": {
            "outline": outline,
            "num_blocks": len(components),
            "num_terminals": len(terminals),
            "seed": seed,
            "constraints_origin": "synthetic_reference_v1",
            "thermal_ratio": 0.10,
            "thermal_coefficient": 0.25
        },
        "components": components,
        "terminals": terminals,
        "nets": nets
    }

    instance.update(
        generate_constraints(
            instance,
            seed=seed_constraints,
            ratio=0.10,
            k_th=0.25
        )
    )

    return instance


def save_instance(instance, file_path):

    path = Path(file_path)

    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(instance, file, indent=4)
        