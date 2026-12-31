"""Qualité d'un placement. Toutes les mesures viennent du module d'évaluation."""

from html import escape


def _number(value):
    """1234567.8 -> '1 234 568' ; décimales seulement pour les petites valeurs."""
    text = f"{value:,.0f}" if abs(value) >= 100 or value == int(value) else f"{value:,.2f}"
    return text.replace(",", "\u202f").replace(".", ",")


def _violations(count, penalty, unit=""):
    return f"{count} ({_number(penalty)}{unit})" if count else "0"


def unchecked_constraints(instance):
    """Contraintes que l'instance ne définit pas : un zéro y serait trompeur."""
    meta = instance["metadata"]
    missing = []
    if not instance.get("thermal_pairs"):
        missing.append("thermique")
    if instance.get("d_max", meta.get("d_max")) is None:
        missing.append("longueur maximale")
    return missing


def quality_rows(instance, before, after):
    """(mesure, valeur initiale, valeur optimisée, évolution, en défaut ?)."""
    def change(old, new):
        if not old:
            return "—"
        percent = 100 * (new - old) / abs(old)
        return f"{percent:+.1f} %".replace(".", ",").replace("-", "−")

    missing = unchecked_constraints(instance)
    rows = [
        ("Surface occupée", _number(before.surface), _number(after.surface),
         change(before.surface, after.surface), False),
        ("Largeur × hauteur", *(f"{_number(r.largeur)} × {_number(r.hauteur)}" for r in (before, after)),
         "", False),
        ("Longueur des connexions", _number(before.distance_connexions), _number(after.distance_connexions),
         change(before.distance_connexions, after.distance_connexions), False),
        ("Dépassement du contour (x / y)",
         *(f"{_number(r.depassement_x)} / {_number(r.depassement_y)}" for r in (before, after)),
         "", not after.est_dans_outline),
    ]
    # Champ ajouté par la branche feature/evaluation, absent des versions précédentes.
    if hasattr(after, "nb_chevauchements"):
        rows.append(("Chevauchements", str(before.nb_chevauchements), str(after.nb_chevauchements),
                     "", after.nb_chevauchements > 0))
    for name, label, count, penalty in (
        ("thermique", "Violations thermiques", "nb_violations_thermiques", "penalite_thermique"),
        ("longueur maximale", "Connexions trop longues", "nb_violations_connexions", "penalite_connexion"),
    ):
        if name in missing:
            rows.append((label, "Non définie", "Non définie", "", False))
        else:
            values = [_violations(getattr(r, count), getattr(r, penalty)) for r in (before, after)]
            rows.append((label, *values, "", getattr(after, count) > 0))
    return rows


def quality_html(instance, before, after):
    valid = after.est_admissible
    missing = unchecked_constraints(instance)
    if not valid:
        verdict, detail = "Placement non valide", "Au moins une contrainte n’est pas respectée."
    elif missing:
        verdict = "Placement valide"
        detail = f"Non vérifié, car absent de l’instance : {', '.join(missing)}."
    else:
        verdict, detail = "Placement valide", "Toutes les contraintes sont respectées."
    body = "".join(
        f'<tr{" class=bad" if bad else ""}><th scope="row">{escape(label)}</th>'
        f"<td>{escape(old)}</td><td>{escape(new)}</td><td>{escape(delta)}</td></tr>"
        for label, old, new, delta, bad in quality_rows(instance, before, after)
    )
    return (f'<div class="verdict {"ok" if valid else "ko"}"><b>{verdict}</b><span>{detail}</span></div>'
            '<div class="quality"><table><thead><tr><th scope="col">Mesure</th><th scope="col">Initial</th>'
            f'<th scope="col">Optimisé</th><th scope="col">Évolution</th></tr></thead><tbody>{body}</tbody></table></div>')
