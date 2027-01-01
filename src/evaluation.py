"""Évaluation des placements PCB : fonction objectif et pénalisation des contraintes (Membre 3).

Ce module implémente le modèle mathématique du projet (surface, longueur des
connexions, pénalités de dépassement de contour C1, thermique bord-à-bord C3
et longueur maximale de connexion C4) tout en restant directement compatible
avec :
- Membre 1 : ``src.data_loader`` / ``src.data_generator`` (benchmarks GSRC, MCNC et générés)
- Membre 2 : ``src.solution.Solution`` et ``src.decoding.decoder`` / ``calculer_depassement``
- Membre 4 : ``src.simulated_annealing.recuit_simule`` (signature ``cout(solution, instance) -> float``)
- Membre 5 : ``pcb_ui.bridge.Services(cost=cout)``
- Membre 7 : ``src.experiment_metrics.ExperimentEvaluator`` (contrôles complémentaires)
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Callable, Iterable, Literal, Mapping

from src.decoding import calculer_depassement, decoder
from src.solution import Solution


_EPSILON = 1e-9

WirelengthMode = Literal["euclidean", "hpwl"]
ConstraintStatus = Literal["respectee", "violee", "non_definie"]

STATUT_RESPECTEE: ConstraintStatus = "respectee"
STATUT_VIOLEE: ConstraintStatus = "violee"
STATUT_NON_DEFINIE: ConstraintStatus = "non_definie"


@dataclass(frozen=True)
class EvalConfig:
    """Paramètres d'évaluation de la fonction objectif et des pénalités.

    Attributs
    ---------
    alpha : float
        Poids de la surface de la carte (W * H).
    beta : float
        Poids de la longueur pondérée des connexions.
    lambda_outline : float
        Coefficient de pénalisation en cas de dépassement du contour PCB (C1).
    lambda_overlap : float
        Coefficient de pénalisation en cas de chevauchement entre composants (C2).
    lambda_th : float
        Coefficient de pénalisation des violations thermiques bord-à-bord (C3).
    lambda_cnx : float
        Coefficient de pénalisation des connexions dépassant d_max (C4).
    d_th : float | None
        Seuil minimal de distance thermique bord-à-bord. Si None, lit la valeur
        éventuellement présente dans ``instance`` (défaut : 0.0).
    d_max : float | None
        Longueur maximale autorisée par connexion. Si None, lit la valeur
        éventuellement présente dans ``instance`` (sinon C4 inactif).
    wirelength_mode : {"euclidean", "hpwl"}
        Métrique de longueur des connexions :
        - ``"euclidean"`` : distance euclidienne entre centres sur toutes les
          paires connectées (conforme au modèle mathématique du rapport et à
          ``net_pair_distance`` du Membre 7).
        - ``"hpwl"`` : demi-périmètre englobant par net (``net_hpwl``).
    enforce_outline : bool
        Si True et si ``instance["metadata"]["outline"]`` est défini, pénalise
        tout dépassement hors de ``[0, W_pcb] x [0, H_pcb]``.
    normalize : bool
        Si True, normalise la surface, les distances et les pénalités par des
        grandeurs de référence propres à l'instance afin d'équilibrer les ordres
        de grandeur sur les grands benchmarks (GSRC / MCNC).
        Mettre à False pour obtenir la formule brute exacte du rapport :
        ``alpha * (W * H) + beta * sum(c_ij * d_ij) + lambda_th * P_th + lambda_cnx * P_cnx``.
    """

    alpha: float = 0.5
    beta: float = 0.5
    lambda_outline: float = 10.0
    lambda_th: float = 10.0
    lambda_cnx: float = 10.0
    d_th: float | None = None
    d_max: float | None = None
    wirelength_mode: WirelengthMode = "euclidean"
    enforce_outline: bool = True
    normalize: bool = True
    lambda_overlap: float = 10.0

    def __post_init__(self) -> None:
        for name in ("alpha", "beta", "lambda_outline", "lambda_th", "lambda_cnx", "lambda_overlap"):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} doit être un nombre fini positif ou nul.")
        if self.d_th is not None and (not math.isfinite(self.d_th) or self.d_th < 0):
            raise ValueError("d_th doit être un nombre fini positif ou nul.")
        if self.d_max is not None and (not math.isfinite(self.d_max) or self.d_max <= 0):
            raise ValueError("d_max doit être un nombre fini strictement positif.")
        if self.wirelength_mode not in ("euclidean", "hpwl"):
            raise ValueError("wirelength_mode doit valoir 'euclidean' ou 'hpwl'.")


@dataclass(frozen=True)
class EvaluationResult:
    """Résultat détaillé de l'évaluation d'un placement PCB.

    Toutes les grandeurs géométriques (surface, distances, dépassements,
    pénalités brutes) sont exprimées dans les unités réelles de l'instance.
    ``cout_brut`` et ``cout_total`` reflètent le mode choisi dans ``EvalConfig``
    (normalisé ou brut).
    """

    cout_total: float
    cout_brut: float
    surface: float
    largeur: float
    hauteur: float
    distance_connexions: float
    depassement_x: float
    depassement_y: float
    penalite_outline: float
    penalite_thermique: float
    penalite_connexion: float
    nb_violations_thermiques: int
    nb_violations_connexions: int
    est_dans_outline: bool
    est_admissible: bool
    penalite_chevauchement: float = 0.0
    nb_chevauchements: int = 0
    statut_c1_contour: ConstraintStatus = STATUT_NON_DEFINIE
    statut_c2_chevauchement: ConstraintStatus = STATUT_RESPECTEE
    statut_c3_thermique: ConstraintStatus = STATUT_NON_DEFINIE
    statut_c4_connexion: ConstraintStatus = STATUT_NON_DEFINIE

    @property
    def statuts_contraintes(self) -> dict[str, ConstraintStatus]:
        """Retourne le statut ('respectee', 'violee', 'non_definie') de chaque contrainte."""
        return {
            "contour": self.statut_c1_contour,
            "chevauchement": self.statut_c2_chevauchement,
            "thermique": self.statut_c3_thermique,
            "connexion": self.statut_c4_connexion,
        }

    @property
    def contraintes_respectees(self) -> tuple[str, ...]:
        """Contraintes effectivement définies et respectées."""
        return tuple(
            nom for nom, statut in self.statuts_contraintes.items()
            if statut == STATUT_RESPECTEE
        )

    @property
    def contraintes_violees(self) -> tuple[str, ...]:
        """Contraintes violées par le placement."""
        return tuple(
            nom for nom, statut in self.statuts_contraintes.items()
            if statut == STATUT_VIOLEE
        )

    @property
    def contraintes_non_definies(self) -> tuple[str, ...]:
        """Contraintes absentes de l'instance ou désactivées dans la configuration."""
        return tuple(
            nom for nom, statut in self.statuts_contraintes.items()
            if statut == STATUT_NON_DEFINIE
        )

    @property
    def toutes_contraintes_definies(self) -> bool:
        """True si C1 (contour), C2, C3 et C4 sont toutes définies et évaluées."""
        return not self.contraintes_non_definies

# RÔLE : mémorise ce qui ne change pas d'une solution à l'autre (accélère le recuit).
@dataclass(frozen=True)
class PreparedInstance:
    """Données pré-extraites d'une instance pour accélérer les évaluations répétées."""

    outline: tuple[float, float] | None
    component_ids: frozenset[str]
    component_area_sum: float
    terminals: dict[str, tuple[float, float]]
    weighted_pairs: tuple[tuple[str, str, float], ...]
    nets: tuple[tuple[str, ...], ...]
    thermal_pairs: tuple[tuple[str, str, float | None], ...]
    default_d_th: float
    default_d_max: float | None
    area_ref: float
    length_ref: float
    euclidean_ref: float
    hpwl_ref: float


# ---------------------------------------------------------------------------
# Utilitaires de validation et d'extraction des données d'instance
# ---------------------------------------------------------------------------

# RÔLE : convertir un nombre et refuser NaN / infini.
def _finite(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} doit être un nombre fini.") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} doit être un nombre fini.")
    return number


# RÔLE : lire les dimensions imposées de la carte, si elles existent (limites C1).
def _extract_outline(instance: Mapping[str, Any]) -> tuple[float, float] | None:
    metadata = instance.get("metadata")
    if not isinstance(metadata, Mapping) or "outline" not in metadata or metadata["outline"] is None:
        return None
    outline = metadata["outline"]
    if len(outline) != 2:
        raise ValueError("metadata['outline'] doit contenir exactement [W_pcb, H_pcb].")
    w_pcb = _finite(outline[0], "outline width")
    h_pcb = _finite(outline[1], "outline height")
    if w_pcb <= 0 or h_pcb <= 0:
        raise ValueError("Les dimensions du contour PCB doivent être strictement positives.")
    return w_pcb, h_pcb

# RÔLE : lire une paire (u, v, valeur) sous forme de dict ou de tuple pour C3 et C4
def _extract_pair_ids(item: Any, label: str) -> tuple[str, str, float | None]:
    """Extrait une paire (u, v) et une éventuelle valeur numérique associée."""
    if isinstance(item, Mapping):
        for k1, k2 in (("u", "v"), ("a", "b"), ("i", "j"), ("source", "target"), ("from", "to")):
            if k1 in item and k2 in item:
                u, v = str(item[k1]), str(item[k2])
                break
        else:
            raise ValueError(f"Format de paire invalide pour {label}: {item!r}")
        extra = None
        for key in ("weight", "c", "c_ij", "d_th"):
            if key in item and item[key] is not None:
                extra = _finite(item[key], f"{label}.{key}")
                break
        return u, v, extra

    if isinstance(item, (tuple, list)) and len(item) in (2, 3):
        u, v = str(item[0]), str(item[1])
        extra = _finite(item[2], f"{label}[2]") if len(item) == 3 and item[2] is not None else None
        return u, v, extra

    raise ValueError(f"Format de paire invalide pour {label}: {item!r}")


def _extract_connections_and_nets(
    instance: Mapping[str, Any],
    known_ids: frozenset[str],
) -> tuple[tuple[tuple[str, str, float], ...], tuple[tuple[str, ...], ...]]:
    """Construit la liste agrégée de paires pondérées (u, v, c_ij) et les hypernets.

    - Si ``instance["connections"]`` est fourni (format modèle mathématique PDF),
      les paires et poids explicites ``c_ij`` sont utilisés directement.
    - Sinon, les hypernets de ``instance["nets"]`` (format GSRC / MCNC /
      ``data_generator``) sont décomposés en paires non ordonnées dont la
      multiplicité devient le poids ``c_ij``.
    """
    raw_nets = instance.get("nets") or ()
    nets: list[tuple[str, ...]] = []
    for net in raw_nets:
        members = tuple(str(m) for m in net)
        if len(members) < 2:
            continue
        if any(m not in known_ids for m in members):
            unknown = [m for m in members if m not in known_ids]
            raise ValueError(f"Un net référence des identifiants inconnus : {unknown}")
        nets.append(members)

    aggregated: dict[tuple[str, str], float] = defaultdict(float)

    if "connections" in instance and instance["connections"] is not None:
        for conn in instance["connections"]:
            u, v, weight = _extract_pair_ids(conn, "connection")
            if u not in known_ids or v not in known_ids:
                raise ValueError(f"Connexion avec identifiant inconnu : ({u}, {v})")
            if u == v:
                continue
            w = 1.0 if weight is None else weight
            if w < 0:
                raise ValueError("Les poids de connexion c_ij doivent être positifs ou nuls.")
            key = (u, v) if u < v else (v, u)
            aggregated[key] += w
        if not nets:
            nets = [(u, v) for (u, v) in aggregated]
    else:
        for members in nets:
            for u, v in combinations(members, 2):
                if u == v:
                    continue
                key = (u, v) if u < v else (v, u)
                aggregated[key] += 1.0

    weighted_pairs = tuple((u, v, w) for (u, v), w in aggregated.items())
    return weighted_pairs, tuple(nets)

# RÔLE : lire les paires thermiquement sensibles pour la contrainte C3.
def _extract_thermal_pairs(
    instance: Mapping[str, Any],
    component_ids: frozenset[str],
) -> tuple[tuple[str, str, float | None], ...]:
    raw_pairs = instance.get("thermal_pairs") or ()
    result: list[tuple[str, str, float | None]] = []
    for pair in raw_pairs:
        u, v, pair_d_th = _extract_pair_ids(pair, "thermal_pair")
        if u not in component_ids or v not in component_ids:
            raise ValueError(
                f"Paire thermique ({u}, {v}) invalide : doit référencer deux composants placés."
            )
        if u == v:
            continue
        if pair_d_th is not None and pair_d_th < 0:
            raise ValueError("La distance thermique d_th doit être positive ou nulle.")
        result.append((u, v, pair_d_th))
    return tuple(result)


def preparer_instance(instance: Mapping[str, Any]) -> PreparedInstance:
    """Extrait et pré-calcule une seule fois les structures statiques d'une instance.

    Utile pour accélérer les boucles de recuit simulé sans modifier ``instance``.
    """
    components = instance.get("components")
    if not components:
        raise ValueError("L'instance doit contenir au moins un composant.")

    component_ids_list: list[str] = []
    component_area_sum = 0.0
    for comp in components:
        cid = str(comp["id"])
        w = _finite(comp["width"], f"component[{cid}].width")
        h = _finite(comp["height"], f"component[{cid}].height")
        if w <= 0 or h <= 0:
            raise ValueError(f"Dimensions invalides pour le composant {cid}.")
        component_ids_list.append(cid)
        component_area_sum += w * h

    component_ids = frozenset(component_ids_list)
    if len(component_ids) != len(component_ids_list):
        raise ValueError("Identifiants de composants en double dans l'instance.")

    terminals: dict[str, tuple[float, float]] = {}
    for term in instance.get("terminals") or ():
        tid = str(term["id"])
        if tid in component_ids or tid in terminals:
            raise ValueError(f"Identifiant de terminal en double : {tid}")
        terminals[tid] = (
            _finite(term["x"], f"terminal[{tid}].x"),
            _finite(term["y"], f"terminal[{tid}].y"),
        )

    known_ids = component_ids | frozenset(terminals)
    outline = _extract_outline(instance)
    weighted_pairs, nets = _extract_connections_and_nets(instance, known_ids)
    thermal_pairs = _extract_thermal_pairs(instance, component_ids)

    metadata = instance.get("metadata") if isinstance(instance.get("metadata"), Mapping) else {}
    raw_d_th = instance.get("d_th", metadata.get("d_th", 0.0))
    default_d_th = 0.0 if raw_d_th is None else _finite(raw_d_th, "d_th")
    if default_d_th < 0:
        raise ValueError("d_th doit être positif ou nul.")

    raw_d_max = instance.get("d_max", metadata.get("d_max", None))
    default_d_max = None if raw_d_max is None else _finite(raw_d_max, "d_max")
    if default_d_max is not None and default_d_max <= 0:
        raise ValueError("d_max doit être strictement positif.")

    # Grandeurs de référence indépendantes de la solution (pour la normalisation)
    if outline is not None:
        w_pcb, h_pcb = outline
        area_ref = w_pcb * h_pcb
        length_ref = math.hypot(w_pcb, h_pcb)
        half_perim_ref = w_pcb + h_pcb
    else:
        area_ref = component_area_sum
        side_ref = math.sqrt(area_ref)
        length_ref = side_ref * math.sqrt(2.0)
        half_perim_ref = 2.0 * side_ref

    total_pair_weight = math.fsum(w for _, _, w in weighted_pairs)
    euclidean_ref = total_pair_weight * length_ref if total_pair_weight > 0 else 1.0
    hpwl_ref = len(nets) * half_perim_ref if nets else 1.0

    return PreparedInstance(
        outline=outline,
        component_ids=component_ids,
        component_area_sum=component_area_sum,
        terminals=terminals,
        weighted_pairs=weighted_pairs,
        nets=nets,
        thermal_pairs=thermal_pairs,
        default_d_th=default_d_th,
        default_d_max=default_d_max,
        area_ref=area_ref,
        length_ref=length_ref,
        euclidean_ref=euclidean_ref,
        hpwl_ref=hpwl_ref,
    )


# ---------------------------------------------------------------------------
# Normalisation d'un placement (Solution, dict décodé, ou liste de positions)
# ---------------------------------------------------------------------------

def _normaliser_placement(
    solution_or_placement: Solution | Mapping[str, Any]
    | Iterable[Mapping[str, Any]],
    instance: Mapping[str, Any],
) -> dict[str, Any]:
    """Convertit une Solution ou un placement brut
    au format standard de decoder.
    """

    if isinstance(solution_or_placement, Solution):
        return decoder(solution_or_placement, instance)

    if isinstance(solution_or_placement, Mapping) and "positions" in solution_or_placement:

        raw_positions = list(solution_or_placement["positions"])

        if not raw_positions:
            raise ValueError("Le placement ne contient aucune position.")

        width = solution_or_placement.get("width")
        height = solution_or_placement.get("height")

        if width is None:
            width = max(0.0, max(
                (float(p["x"]) + float(p["width"]) for p in raw_positions),
                default=0.0
            ))

        if height is None:
            height = max(0.0, max(
                (float(p["y"]) + float(p["height"]) for p in raw_positions),
                default=0.0
            ))

        width = _finite(width, "placement.width")
        height = _finite(height, "placement.height")

        area = solution_or_placement.get("area")
        area = width * height if area is None else _finite(area, "placement.area")

        return {
            "positions": raw_positions,
            "width": width,
            "height": height,
            "area": area,
        }

    if isinstance(solution_or_placement, Iterable) and not isinstance(solution_or_placement, (str, bytes)):

        raw_positions = list(solution_or_placement)

        if not raw_positions:
            raise ValueError("La liste de positions est vide.")

        width = max(0.0, max(
            (_finite(p["x"], "x") + _finite(p["width"], "width")
             for p in raw_positions),
            default=0.0
        ))

        height = max(0.0, max(
            (_finite(p["y"], "y") + _finite(p["height"], "height")
             for p in raw_positions),
            default=0.0
        ))

        return {
            "positions": raw_positions,
            "width": width,
            "height": height,
            "area": width * height,
        }

    raise TypeError(
        "solution_or_placement doit être une Solution, "
        "un dict retourné par decoder(), "
        "ou un itérable de dictionnaires de positions."
    )


# ---------------------------------------------------------------------------
# Étape 2 : Primitives géométriques, fonction objectif et pénalités
# ---------------------------------------------------------------------------

# CONTRIBUTION : base des distances d_ij (terme beta et C4).
def calculer_centres(
    placement: Mapping[str, Any],
    instance: Mapping[str, Any] | None = None,
    *,
    terminals: Mapping[str, tuple[float, float]] | None = None,
) -> dict[str, tuple[float, float]]:
    """Calcule les centres ``(cx, cy)`` des composants placés et ajoute les terminaux fixes."""
    centers: dict[str, tuple[float, float]] = {}
    for pos in placement["positions"]:
        cid = str(pos["id"])
        x = _finite(pos["x"], f"position[{cid}].x")
        y = _finite(pos["y"], f"position[{cid}].y")
        w = _finite(pos["width"], f"position[{cid}].width")
        h = _finite(pos["height"], f"position[{cid}].height")
        if w <= 0 or h <= 0:
            raise ValueError(f"Dimensions placées invalides pour {cid}.")
        centers[cid] = (x + 0.5 * w, y + 0.5 * h)

    if terminals is not None:
        centers.update(terminals)
    elif instance is not None:
        for term in instance.get("terminals") or ():
            tid = str(term["id"])
            centers[tid] = (
                _finite(term["x"], f"terminal[{tid}].x"),
                _finite(term["y"], f"terminal[{tid}].y"),
            )

    return centers


def distance_euclidienne(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    """Distance euclidienne entre deux points 2D."""
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def distance_bord_a_bord(
    rect_a: Mapping[str, Any],
    rect_b: Mapping[str, Any],
) -> float:
    """Calcule la distance euclidienne minimale bord-à-bord entre deux rectangles (C3).

    Formule du modèle mathématique :
        g_x = max(0, x_b - (x_a + w_a), x_a - (x_b + w_b))
        g_y = max(0, y_b - (y_a + h_a), y_a - (y_b + h_b))
        D_bord = sqrt(g_x^2 + g_y^2)
    """
    ax, ay = float(rect_a["x"]), float(rect_a["y"])
    aw, ah = float(rect_a["width"]), float(rect_a["height"])
    bx, by = float(rect_b["x"]), float(rect_b["y"])
    bw, bh = float(rect_b["width"]), float(rect_b["height"])

    gx = max(0.0, bx - (ax + aw), ax - (bx + bw))
    gy = max(0.0, by - (ay + ah), ay - (by + bh))
    return math.hypot(gx, gy)


def calculer_cout_connexions(
    centers: Mapping[str, tuple[float, float]],
    prepared: PreparedInstance,
    *,
    mode: WirelengthMode = "euclidean",
    d_max: float | None = None,
) -> tuple[float, float, int]:
    """Calcule la longueur totale des connexions et la pénalité C4 (d_ij > d_max).

    Retourne ``(distance_totale, penalite_connexion, nb_violations_connexions)``.
    """
    penalite_cnx = 0.0
    nb_violations = 0

    if mode == "euclidean":
        total_dist = 0.0
        for u, v, weight in prepared.weighted_pairs:
            pu = centers[u]
            pv = centers[v]
            d = math.hypot(pu[0] - pv[0], pu[1] - pv[1])
            total_dist += weight * d
            if d_max is not None and d > d_max + _EPSILON:
                penalite_cnx += d - d_max
                nb_violations += 1
        return total_dist, penalite_cnx, nb_violations

    # Mode HPWL : somme des demi-périmètres des boîtes englobantes par net
    total_hpwl = 0.0
    for net in prepared.nets:
        first = centers[net[0]]
        min_x = max_x = first[0]
        min_y = max_y = first[1]
        for member in net[1:]:
            px, py = centers[member]
            if px < min_x:
                min_x = px
            elif px > max_x:
                max_x = px
            if py < min_y:
                min_y = py
            elif py > max_y:
                max_y = py
        total_hpwl += (max_x - min_x) + (max_y - min_y)

    # C4 reste évaluée en distance euclidienne entre paires connectées si d_max est fixé
    if d_max is not None:
        for u, v, _ in prepared.weighted_pairs:
            pu = centers[u]
            pv = centers[v]
            d = math.hypot(pu[0] - pv[0], pu[1] - pv[1])
            if d > d_max + _EPSILON:
                penalite_cnx += d - d_max
                nb_violations += 1

    return total_hpwl, penalite_cnx, nb_violations


# CONTRIBUTION : pénalité C3 = somme des max(0, d_th - distance bord à bord).
def calculer_penalite_thermique(
    positions_map: Mapping[str, Mapping[str, Any]],
    thermal_pairs: Iterable[tuple[str, str, float | None]],
    default_d_th: float = 0.0,
) -> tuple[float, int]:
    """Calcule la pénalité thermique C3 : ``sum(max(0, d_th - D_bord(i, j)))``.

    Retourne ``(penalite_thermique, nb_violations_thermiques)``.
    """
    penalite = 0.0
    nb_violations = 0

    for u, v, pair_d_th in thermal_pairs:
        seuil = default_d_th if pair_d_th is None else pair_d_th
        if seuil <= 0:
            continue
        d_bord = distance_bord_a_bord(positions_map[u], positions_map[v])
        if d_bord + _EPSILON < seuil:
            penalite += seuil - d_bord
            nb_violations += 1

    return penalite, nb_violations

# RÔLE : détecter les composants superposés.
# CONTRIBUTION : pénalité C2 = somme des aires communes à chaque paire.
def calculer_penalite_chevauchement(
    positions: Iterable[Mapping[str, Any]],
) -> tuple[float, int]:
    """Calcule l'aire totale de chevauchement et le nombre de paires en conflit (C2).

    Les composants dont les bords se touchent sans aire commune restent autorisés.
    """
    boxes = [
        (x := float(p["x"]), y := float(p["y"]), x + float(p["width"]), y + float(p["height"]))
        for p in positions
    ]
    aire = 0.0
    nb = 0
    n = len(boxes)
    for i in range(n):
        ax1, ay1, ax2, ay2 = boxes[i]
        for j in range(i + 1, n):
            bx1, by1, bx2, by2 = boxes[j]
            ox = (ax2 if ax2 < bx2 else bx2) - (ax1 if ax1 > bx1 else bx1)
            if ox > _EPSILON:
                oy = (ay2 if ay2 < by2 else by2) - (ay1 if ay1 > by1 else by1)
                if oy > _EPSILON:
                    aire += ox * oy
                    nb += 1
    return aire, nb


# CONTRIBUTION : pénalité C1 (dépassement en x et en y).
def calculer_penalite_outline(
    placement: Mapping[str, Any],
    instance: Mapping[str, Any],
    *,
    outline: tuple[float, float] | None = None,
) -> tuple[float, float, float]:
    """Calcule le dépassement hors du contour PCB (C1).

    Réutilise ``src.decoding.calculer_depassement`` pour le dépassement en
    largeur/hauteur et prend aussi en compte d'éventuelles coordonnées
    négatives dans des placements fournis manuellement.

    Retourne ``(depassement_x, depassement_y, penalite_outline_brute)``.
    """
    if outline is None:
        outline = _extract_outline(instance)
    if outline is None:
        return 0.0, 0.0, 0.0

    has_meta_outline = (
        isinstance(instance.get("metadata"), Mapping)
        and instance["metadata"].get("outline") is not None
    )
    if has_meta_outline:
        dep_x_raw, dep_y_raw = calculer_depassement(placement, instance)
    else:
        w_pcb, h_pcb = outline
        dep_x_raw = max(0.0, float(placement["width"]) - w_pcb)
        dep_y_raw = max(0.0, float(placement["height"]) - h_pcb)

    positions_list = placement.get("positions") or ()
    neg_x = max(0.0, max((-float(p["x"]) for p in positions_list), default=0.0))
    neg_y = max(0.0, max((-float(p["y"]) for p in positions_list), default=0.0))

    dep_x = float(dep_x_raw) + neg_x
    dep_y = float(dep_y_raw) + neg_y
    return dep_x, dep_y, dep_x + dep_y


# ---------------------------------------------------------------------------
# Fonctions principales d'évaluation et point d'entrée du recuit simulé
# ---------------------------------------------------------------------------

# RÔLE : assembler l'objectif et les quatre pénalités.
# CONTRIBUTION : c'est ici que la fonction objectif pénalisée est calculée
def _evaluer_avec_contexte(
    solution_or_placement: Solution | Mapping[str, Any] | Iterable[Mapping[str, Any]],
    instance: Mapping[str, Any],
    prepared: PreparedInstance,
    config: EvalConfig,
    *,
    verifier_chevauchement: bool = True,
) -> EvaluationResult:
    placement = _normaliser_placement(
    solution_or_placement,
    instance
)
    positions_list = placement["positions"]
    positions_map = {str(p["id"]): p for p in positions_list}

    if len(positions_map) != len(positions_list):
        raise ValueError("Identifiants de composants en double dans le placement.")

    if set(positions_map) != prepared.component_ids:
        missing = sorted(prepared.component_ids - set(positions_map))
        extra = sorted(set(positions_map) - prepared.component_ids)
        raise ValueError(
            f"Les composants du placement ne correspondent pas à l'instance "
            f"(manquants={missing}, en trop={extra})."
        )

    largeur = float(placement["width"])
    hauteur = float(placement["height"])
    surface = float(placement["area"])

    # 1. Centres et connexions (objectif + pénalité C4)
    centers = calculer_centres(placement, terminals=prepared.terminals)
    d_max = prepared.default_d_max if config.d_max is None else config.d_max
    dist_cnx, p_cnx, nb_viol_cnx = calculer_cout_connexions(
        centers,
        prepared,
        mode=config.wirelength_mode,
        d_max=d_max,
    )

    # 2. Pénalité thermique bord-à-bord (C3)
    d_th = prepared.default_d_th if config.d_th is None else config.d_th
    p_th, nb_viol_th = calculer_penalite_thermique(
        positions_map,
        prepared.thermal_pairs,
        default_d_th=d_th,
    )
    
    # 3. Chevauchement (C2) : ignoré uniquement dans la boucle rapide du recuit
    #    pour une Solution Sequence Pair (qui garantit l'absence de chevauchement).
    if verifier_chevauchement:
        p_ov, nb_ov = calculer_penalite_chevauchement(positions_list)
    else:
        p_ov, nb_ov = 0.0, 0

    # 4. Dépassement du contour PCB (C1)
    if config.enforce_outline and prepared.outline is not None:
        dep_x, dep_y, p_outline = calculer_penalite_outline(
            placement, instance, outline=prepared.outline
        )
    else:
        # Sans contour fixe, les coordonnées doivent tout de même rester >= 0
        dep_x = max(0.0, max(-float(p["x"]) for p in positions_list))
        dep_y = max(0.0, max(-float(p["y"]) for p in positions_list))
        p_outline = dep_x + dep_y

    est_dans_outline = dep_x <= _EPSILON and dep_y <= _EPSILON
    est_admissible = (
        est_dans_outline and nb_ov == 0 and nb_viol_th == 0 and nb_viol_cnx == 0
    )

    # Statut explicite de chaque contrainte : respectee / violee / non_definie
    contour_defini = config.enforce_outline and prepared.outline is not None
    if not est_dans_outline:
        statut_c1: ConstraintStatus = STATUT_VIOLEE
    elif contour_defini:
        statut_c1 = STATUT_RESPECTEE
    else:
        statut_c1 = STATUT_NON_DEFINIE

    statut_c2: ConstraintStatus = STATUT_RESPECTEE if nb_ov == 0 else STATUT_VIOLEE

    nb_paires_th_actives = sum(
        1 for _, _, pair_d_th in prepared.thermal_pairs
        if (d_th if pair_d_th is None else pair_d_th) > 0
    )
    if nb_paires_th_actives == 0:
        statut_c3: ConstraintStatus = STATUT_NON_DEFINIE
    else:
        statut_c3 = STATUT_RESPECTEE if nb_viol_th == 0 else STATUT_VIOLEE

    c4_definie = d_max is not None and len(prepared.weighted_pairs) > 0
    if not c4_definie:
        statut_c4: ConstraintStatus = STATUT_NON_DEFINIE
    else:
        statut_c4 = STATUT_RESPECTEE if nb_viol_cnx == 0 else STATUT_VIOLEE

    # 5. Combinaison en coût brut F(X) et coût pénalisé F_pen(X)
    if config.normalize:
        surface_term = surface / prepared.area_ref
        wire_ref = (
            prepared.euclidean_ref
            if config.wirelength_mode == "euclidean"
            else prepared.hpwl_ref
        )
        wire_term = dist_cnx / wire_ref if wire_ref > 0 else 0.0

        if config.enforce_outline and prepared.outline is not None:
            w_pcb, h_pcb = prepared.outline
            p_outline_term = (dep_x / w_pcb) + (dep_y / h_pcb)
        else:
            p_outline_term = p_outline / prepared.length_ref
        p_ov_term = p_ov / prepared.area_ref
        p_th_term = p_th / prepared.length_ref
        p_cnx_term = p_cnx / prepared.length_ref
    else:
        surface_term = surface
        wire_term = dist_cnx
        p_outline_term = p_outline
        p_ov_term = p_ov
        p_th_term = p_th
        p_cnx_term = p_cnx

    # 6. Coût : objectif, puis objectif + pénalités
    cout_brut = config.alpha * surface_term + config.beta * wire_term
    cout_total = (
        cout_brut
        + config.lambda_outline * p_outline_term
        + config.lambda_overlap * p_ov_term
        + config.lambda_th * p_th_term
        + config.lambda_cnx * p_cnx_term
    )

    if not math.isfinite(cout_total):
        raise ValueError("Le coût calculé n'est pas un nombre fini.")

    return EvaluationResult(
        cout_total=float(cout_total),
        cout_brut=float(cout_brut),
        surface=surface,
        largeur=largeur,
        hauteur=hauteur,
        distance_connexions=dist_cnx,
        depassement_x=dep_x,
        depassement_y=dep_y,
        penalite_outline=p_outline,
        penalite_thermique=p_th,
        penalite_connexion=p_cnx,
        nb_violations_thermiques=nb_viol_th,
        nb_violations_connexions=nb_viol_cnx,
        est_dans_outline=est_dans_outline,
        est_admissible=est_admissible,
        penalite_chevauchement=p_ov,
        nb_chevauchements=nb_ov,
        statut_c1_contour=statut_c1,
        statut_c2_chevauchement=statut_c2,
        statut_c3_thermique=statut_c3,
        statut_c4_connexion=statut_c4,
    )

# RÔLE : évaluer un placement et retourner tous les détails.
# CONTRIBUTION : utilisée par l'interface et les expériences
def evaluer_solution(
    solution_or_placement: Solution | Mapping[str, Any] | Iterable[Mapping[str, Any]],
    instance: Mapping[str, Any],
    config: EvalConfig | None = None,
) -> EvaluationResult:
    """Évalue complètement une solution ou un placement PCB et retourne tous les détails."""
    cfg = config or EvalConfig()
    prepared = preparer_instance(instance)
    return _evaluer_avec_contexte(
        solution_or_placement,
        instance,
        prepared,
        cfg,
        verifier_chevauchement=True,
    )

# RÔLE : retourner un seul nombre à minimiser.
def cout(
    solution: Solution | Mapping[str, Any] | Iterable[Mapping[str, Any]],
    instance: Mapping[str, Any],
    config: EvalConfig | None = None,
) -> float:
    """Fonction de coût scalaire à minimiser pour le recuit simulé et l'interface UI.

    Compatible directement avec :
    - ``recuit_simule(instance, sol0, voisin, cout, p)`` (Membre 4)
    - ``Services(cost=cout)`` dans ``pcb_ui.bridge`` (Membre 5)
    """
    cfg = config or EvalConfig()
    prepared = preparer_instance(instance)
    return _evaluer_avec_contexte(
        solution,
        instance,
        prepared,
        cfg,
        verifier_chevauchement=not isinstance(solution, Solution),
    ).cout_total

# RÔLE : créer une version rapide de cout (instance préparée une seule fois).
# CONTRIBUTION : même coût, calculé plus vite pendant le recuit.
def creer_fonction_cout(
    config: EvalConfig | None = None,
    *,
    instance: Mapping[str, Any] | None = None,
) -> Callable[[Any, Mapping[str, Any]], float]:
    """Crée une fonction ``(solution, instance) -> float`` liée à une configuration.

    Si ``instance`` est fournie à l'avance, ses structures statiques (paires
    agrégées, terminaux, échelles de référence) sont pré-calculées une seule
    fois pour accélérer les boucles longues de recuit simulé.
    """
    cfg = config or EvalConfig()
    if instance is None:
        return lambda sol, inst: cout(sol, inst, cfg)

    prepared = preparer_instance(instance)
    expected_instance = instance

    def _cout_rapide(sol: Any, inst: Mapping[str, Any]) -> float:
        ctx = prepared if inst is expected_instance else preparer_instance(inst)
        return _evaluer_avec_contexte(
            sol,
            inst,
            ctx,
            cfg,
            verifier_chevauchement=not isinstance(sol, Solution),
        ).cout_total

    return _cout_rapide
