"""Espace Streamlit : sélection, paramètres, exécution et consultation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from html import escape
from inspect import signature as api_signature
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from pcb_ui.bridge import (
    EvalConfig, ParamsSA, Services, catalog, check_instance, demonstrate, history_csv,
    invalid_params, invalid_weights, optimize, read_instance,
)
from pcb_ui.preview import check_positions, overview_html, svg_image
from pcb_ui.quality import quality_html, unchecked_constraints


def _stretch(api, *, legacy=False):
    """Utiliser la largeur moderne, ou le paramètre historique s'il existe."""
    if "width" in api_signature(api).parameters:
        return {"width": "stretch"}
    return {"use_container_width": True} if legacy else {}


def _header(ready):
    logo = """<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30" viewBox="0 0 32 32" fill="none"
            stroke="#b6ffea" stroke-width="2" stroke-linecap="round" aria-hidden="true">
        <path d="M4 9h8l9 9h7M4 23h5l5-5M19 4v5l4 4h5"/>
        <circle cx="4" cy="9" r="2"/><circle cx="4" cy="23" r="2"/><circle cx="19" cy="4" r="2"/>
      </svg>"""
    badge = "Placement PCB" if ready else "Mode démonstration"
    st.html(f"""
    <div class="pcb-header">
      <div class="mark">{svg_image(logo, "")}</div>
      <div class="identity"><p>POSTE DE PLACEMENT</p><h1>Atelier PCB</h1></div>
      <span class="tagline">Analyse de carte · recuit simulé</span>
      <span class="mode">{badge}</span>
    </div>""")


def _metrics(items):
    st.html('<div class="pcb-metrics">' + "".join(
        f"<div><span>{label}</span><strong>{escape(str(value))}</strong></div>"
        for label, value in items
    ) + "</div>")


def _source(services):
    data = catalog()
    options = list(data)
    if services.generate:
        options.append("Générer une instance")
    if not options:
        st.error("Aucune paire .block / .nets dans data/raw/benchmarks.")
        return "", None
    name = st.selectbox("Instance du circuit", options, label_visibility="collapsed", key="source")
    if name in data:
        try:
            return name, read_instance(data[name])
        except (OSError, ValueError, IndexError, TypeError, KeyError):
            st.error("Instance illisible. Vérifie les fichiers .block et .nets ou change de jeu.")
            return name, None

    count = st.number_input("Composants", 10, 300, 10, key="count",
                            help="Le générateur accepte de 10 à 300 composants.")
    seed = st.number_input("Graine de génération", 0, 2**31 - 1, 42, key="gen_seed")
    if st.button("Générer", **_stretch(st.button, legacy=True)):
        st.session_state.pop("generated", None)
        try:
            generated = services.generate(count, seed)
            check_instance(generated)
            st.session_state.generated = (count, seed, generated)
        except Exception as exc:
            st.error(f"Génération impossible ({type(exc).__name__}). Vérifie le générateur.")
    current = st.session_state.get("generated")
    if current and current[:2] == (count, seed):
        return f"Instance générée · {count} composants", current[2]
    return name, None


def _reset():
    for key in ("alpha", "limit", "plateau", "minimum", "auto", "initial", "seed",
                "w_area", "w_wire", "w_outline", "w_thermal", "w_length"):
        st.session_state.pop(key, None)


def _parameters():
    defaults = ParamsSA()
    st.html('<div class="step second"><span>02</span><h2>Recuit simulé</h2></div>')
    auto = st.toggle("Température initiale automatique", value=True, key="auto",
                     help="Le moteur estime la température de départ à partir de 50 voisins.")
    t0 = None if auto else st.number_input("Température initiale", 0.000001, 1e9, 100., format="%.6g", key="initial")
    col1, col2 = st.columns(2)
    alpha = col1.number_input("Facteur α", 0.0001, 0.9999, defaults.alpha, 0.01, format="%.4g", key="alpha",
                              help="À chaque palier, la température est multipliée par α.")
    t_min = col2.number_input("Temp. min.", 0.000001, 1e8, defaults.T_min, 0.001, format="%.6g", key="minimum",
                              help="Le moteur s’arrête quand la température atteint ce seuil.")
    col1, col2 = st.columns(2)
    plateau = col1.number_input("Itér. / palier", 1, 100_000, defaults.iters_palier, key="plateau",
                                help="Nombre d’essais avant de refroidir.")
    limit = col2.number_input("Limite d’itér.", 1, 1_000_000, defaults.max_iter, 100, key="limit",
                              help="Le calcul s’arrête à cette limite, même au milieu d’un palier.")
    seed = st.number_input("Graine aléatoire", 0, 2**31 - 1, 42, key="seed",
                           help="Garde cette graine pour reproduire l’essai. Change-la pour explorer une autre trajectoire.")
    return ParamsSA(T0=t0, alpha=alpha, iters_palier=plateau, T_min=t_min, max_iter=limit, seed=seed)


def _weights(instance):
    defaults = EvalConfig()
    st.html('<div class="step second"><span>03</span><h2>Poids du coût</h2></div>')
    col1, col2 = st.columns(2)
    area = col1.number_input("Surface", 0., 1000., defaults.alpha, 0.1, format="%.4g", key="w_area",
                             help="Plus ce poids est grand, plus le placement cherche à être compact.")
    wire = col2.number_input("Connexions", 0., 1000., defaults.beta, 0.1, format="%.4g", key="w_wire",
                             help="Plus ce poids est grand, plus les composants reliés sont rapprochés.")
    missing = unchecked_constraints(instance) if instance else []
    absent = "Sans effet ici : l’instance ne définit pas cette contrainte."
    with st.expander("Pénalités"):
        outline = st.number_input("Dépassement du contour", 0., 1000., defaults.lambda_outline, 1., format="%.4g",
                                  key="w_outline", help="Coût ajouté quand le placement sort de la carte.")
        no_heat, no_length = "thermique" in missing, "longueur maximale" in missing
        thermal = st.number_input("Distance thermique", 0., 1000., defaults.lambda_th, 1., format="%.4g",
                                  key="w_thermal", disabled=no_heat,
                                  help=absent if no_heat else "Coût ajouté quand deux composants chauds sont trop proches.")
        length = st.number_input("Connexion trop longue", 0., 1000., defaults.lambda_cnx, 1., format="%.4g",
                                 key="w_length", disabled=no_length,
                                 help=absent if no_length else "Coût ajouté quand une connexion dépasse la longueur maximale.")
    st.caption("Si tu changes les poids, compare la surface et les connexions, pas les coûts.")
    return EvalConfig(alpha=area, beta=wire, lambda_outline=outline, lambda_th=thermal, lambda_cnx=length)


def _controls(services):
    st.html('<div class="step"><span>01</span><h2>Instance</h2></div>')
    name, instance = _source(services)
    p = _parameters()
    weights = _weights(instance) if services.ready and services.weighted_cost else None
    error = invalid_params(p) or (invalid_weights(weights) if weights else None)
    if error:
        st.error(error)
    if not services.ready:
        st.html('<div class="demo-notice"><b>Essai numérique uniquement</b>'
                'Le placement attend les fonctions de solution, de voisinage et de coût PCB.</div>')
    action = "Lancer l’optimisation" if services.ready else "Tester le recuit"
    launch = st.button(action, icon=":material/play_arrow:", type="primary",
                       disabled=bool(error) or instance is None, key="launch",
                       **_stretch(st.button, legacy=True))
    st.button("Réinitialiser les paramètres", icon=":material/restart_alt:",
              on_click=_reset, key="reset", **_stretch(st.button, legacy=True))
    signature = (name, hashlib.sha256(json.dumps(instance, sort_keys=True).encode()).hexdigest(),
                 p, weights, services.ready)
    if launch:
        st.session_state.pop("latest", None)
        with st.spinner("Optimisation en cours…" if services.ready else "Essai numérique en cours…"):
            try:
                if services.ready:
                    if weights:
                        services = replace(services, cost=services.weighted_cost(weights, instance))
                    initial, result = optimize(services, instance, p)
                else:
                    initial, result = None, demonstrate(p)
                if services.ready and services.experiment_run:
                    record = services.experiment_run(instance, initial, result, name, p.seed)
                    group = _experiment_group(signature)
                    runs = st.session_state.setdefault("experiment_runs", {}).setdefault(group, [])
                    runs[:] = [previous for previous in runs if previous.seed != p.seed]
                    runs.append(record)
                st.session_state.latest = (signature, initial, result)
                st.session_state.tab = "Exécution"
            except Exception as exc:
                st.error(f"Calcul interrompu ({type(exc).__name__}). Vérifie les paramètres et les fonctions du moteur.")
    latest = st.session_state.get("latest")
    if latest and latest[0] != signature:
        st.session_state.pop("latest")
        st.session_state.tab = "Instance"
        st.caption("Configuration modifiée. Relance le calcul pour actualiser les résultats.")
    return name, instance, p


def _experiment_group(signature):
    """Same card and settings, excluding the random seed."""
    name, card_hash, params, weights, ready = signature
    return (name, card_hash, params.T0, params.alpha, params.iters_palier,
            params.T_min, params.max_iter, repr(weights), ready)


def _show_board(document):
    # Le document est généré localement à partir de valeurs échappées.
    if hasattr(st, "iframe"):
        st.iframe(document, height=566, alt="Plan du PCB et inventaire des composants")
    else:
        from streamlit.components.v1 import html as frame_html
        frame_html(document, height=566, scrolling=False)


def _inspect(instance):
    w, h = instance["metadata"]["outline"]
    _metrics([("Dimensions", f"{w} × {h}"), ("Composants", len(instance["components"])),
              ("Terminaux", len(instance["terminals"])), ("Réseaux", len(instance["nets"]))])
    _show_board(overview_html(instance))
    st.html('<div class="pcb-note">Le plan montre le contour et tous les terminaux fixes. '
            'Les gabarits restent dans l’inventaire tant que le moteur ne fournit pas leurs positions.</div>')


def _sample(history, size=2000):
    """Le moteur écrit une ligne par itération : alléger la courbe, garder la dernière."""
    step = -(-len(history) // size)
    rows = history[::step]
    return rows if rows[-1] is history[-1] else [*rows, history[-1]]


def _chart(history, temperature, start):
    history = _sample(history)
    fig = go.Figure()
    iterations = [row["iter"] for row in history]
    series = [("T", "Température", "#2567b6")] if temperature else [
        ("cout_courant", "Coût courant", "#6e8098"), ("cout_best_global", "Meilleur coût", "#08786e")]
    if not temperature and history[-1]["cout_best_admissible"] is not None:
        series.append(("cout_best_admissible", "Meilleur coût valide", "#b2712d"))
    for key, label, color in series:
        # Les coûts initiaux sont connus à l’itération 0, sauf la validité du départ.
        values = [row[key] for row in history]
        fig.add_trace(go.Scatter(
            x=iterations if temperature else [0, *iterations],
            y=values if temperature else [None if key == "cout_best_admissible" else start, *values], name=label,
            mode="lines" if len(history) > 1 else "markers",
            line=dict(color=color, width=1.6 if key == "cout_courant" else 2.8,
                      dash="dot" if key == "cout_courant" else "solid"),
            hovertemplate=label + " : %{y:.6g}<extra></extra>",
        ))
    fig.update_layout(
        template="plotly_white", font=dict(color="#445974", size=13), hovermode="x unified",
        height=325, margin=dict(l=16, r=20, t=8, b=20), legend=dict(orientation="h", y=1.13),
        xaxis=dict(title="Itérations", showgrid=False),
        yaxis=dict(title="Température" if temperature else "Coût", gridcolor="#e4edf0"),
    )
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False},
                    **_stretch(st.plotly_chart, legacy=True))


def _results(services, instance, p):
    latest = st.session_state.get("latest")
    if not latest:
        st.html('<section class="empty-run"><span>EN ATTENTE DE CALCUL</span>'
                '<h3>Aucune exécution</h3><p>Lance le calcul depuis les paramètres. Les coûts, '
                'la durée et la courbe apparaîtront ici.</p></section>')
        return
    _, initial, result = latest
    if not services.ready:
        st.html('<div class="demo-notice"><b>Essai du moteur · hors PCB</b>Le recuit minimise la somme '
                'des carrés de cinq nombres. Cette exécution ne traite pas la carte sélectionnée.</div>')
    start, best = result["cout_initial"], result["cout_best"]
    gain = f"{100 * (start - best) / abs(start):.4f} %" if start else "Non défini"
    best_label = "Meilleur coût valide" if result["best_admissible"] is not None else "Meilleur coût"
    _metrics([("Coût initial", f"{start:.5g}"), (best_label, f"{best:.5g}"),
              ("Gain", gain), ("Itérations", f"{result['iterations']:,}".replace(",", " "))])
    history = result["historique"]
    if not history:
        st.warning("Aucun palier exécuté. Diminue la température minimale ou fixe une température initiale supérieure.")
        return
    plateaus = -(-len(history) // p.iters_palier)
    stop = "Limite d’itérations" if result["iterations"] >= p.max_iter else "Température minimale"
    st.html(f'<div class="pcb-note">{stop} atteinte · {plateaus} paliers · '
            f"Température initiale : {history[0]['T']:.5g} · Durée : {result['temps']:.4f} s</div>")
    if services.ready and services.evaluate:
        try:
            details = [services.evaluate(solution, instance) for solution in (initial, result["best"])]
            quality = quality_html(instance, *details)
        except Exception as exc:
            st.warning(f"Qualité du placement indisponible ({type(exc).__name__}).")
        else:
            st.html(f'<h2 class="pcb-title">Qualité du placement</h2>{quality}')
    if services.ready and services.diagnose:
        try:
            before_check = services.diagnose(instance, initial)
            after_check = services.diagnose(instance, result["best"])
        except Exception as exc:
            st.warning(f"Contrôles complémentaires indisponibles ({type(exc).__name__}).")
        else:
            st.html('<h2 class="pcb-title">Contrôles complémentaires</h2>')
            st.table({
                "Mesure": ["Composants hors contour", "Dimensions modifiées"],
                "Initial": [before_check.outside_components, before_check.dimension_mismatches],
                "Optimisé": [after_check.outside_components, after_check.dimension_mismatches],
            })
            st.caption("Le tableau Qualité du placement couvre déjà coût, surface, "
                       "connexions, chevauchements et autres contraintes définies.")
    if services.ready and services.summarize_runs:
        runs = st.session_state.get("experiment_runs", {}).get(_experiment_group(latest[0]), [])
        if runs:
            summary = services.summarize_runs(runs)[0]
            st.html('<h2 class="pcb-title">Statistiques des essais</h2>')
            _metrics([("Graines testées", summary.runs),
                      ("Coût final moyen", f"{summary.mean_final_cost:.5g}"),
                      ("Écart-type", f"{summary.std_final_cost:.5g}"),
                      ("Meilleur des essais", f"{summary.best_final_cost:.5g}"),
                      ("Durée moyenne", f"{summary.mean_duration_seconds:.4g} s"),
                      ("Taux admissible", f"{100 * summary.admissibility_rate:.0f} %")])
            st.caption("Même carte et mêmes réglages hors graine. Les essais sont conservés "
                       "dans cette session uniquement ; relancer une graine remplace son essai.")
    title, choice = st.columns([1.5, 1], vertical_alignment="center")
    title.html('<h2 class="pcb-title">Convergence</h2>')
    temp = choice.toggle("Température", key="temperature")
    _chart(history, temp, start)
    prefix = "placement" if services.ready else "essai_numerique"
    st.download_button("Historique CSV", history_csv(result), file_name=f"{prefix}.csv",
                       mime="text/csv", icon=":material/download:")
    if services.ready and services.positions:
        try:
            initial_view = check_positions(instance, services.positions(instance, initial))
            best_view = check_positions(instance, services.positions(instance, result["best"]))
            mode = st.radio("Placement à afficher", ["Optimisé", "Initial"], horizontal=True)
            shown, reference = (initial_view, best_view) if mode == "Initial" else (best_view, initial_view)
            _show_board(overview_html(instance, shown, reference, mode))
        except Exception as exc:
            st.warning(f"Coordonnées de placement indisponibles ({type(exc).__name__}).")
    if services.ready and services.show:
        try:
            services.show(instance, initial, result["best"])
        except Exception as exc:
            st.warning(f"Rendu des solutions indisponible ({type(exc).__name__}). Les coûts restent consultables.")


def render(services: Services):
    st.set_page_config(page_title="Atelier PCB", layout="wide", initial_sidebar_state="collapsed")
    css = Path(__file__).with_name("style.css").read_text(encoding="utf-8")
    st.html(f"<style>{css}</style>")
    _header(services.ready)
    settings, workspace = st.columns([1, 2.35], gap="medium")
    with settings.container(key="controls", border=True):
        name, instance, p = _controls(services)
    with workspace.container(key="workspace", border=True):
        title, switch = st.columns([1.15, 1], vertical_alignment="center")
        st.session_state.setdefault("tab", "Instance")
        views = ["Instance", "Exécution"]
        segmented = getattr(st, "segmented_control", None)
        if segmented is not None and _stretch(segmented):
            view = switch.segmented_control("Espace de travail", views, key="tab",
                                            label_visibility="collapsed", width="stretch")
        else:
            # Les premières versions de segmented_control sérialisent mal
            # les valeurs simples en tests. Le sélecteur natif reste fiable.
            view = switch.radio("Espace de travail", views, index=None, key="tab",
                                horizontal=True, label_visibility="collapsed")
        if view == "Exécution":
            title.html(f'<h2 class="pcb-title">{escape(name) if services.ready else "Essai numérique"}</h2>')
            _results(services, instance, p)
        elif instance:
            title.html(f'<h2 class="pcb-title" id="vue-ensemble">Vue d’ensemble <span class="board-label">{escape(name)}</span></h2>')
            _inspect(instance)
        else:
            st.info("Sélectionne une instance valide pour inspecter ses composants.")
