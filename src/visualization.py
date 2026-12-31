"""Member 6: visual comparison of decoded PCB placements."""

from __future__ import annotations

from inspect import signature

import plotly.graph_objects as go
import streamlit as st

from src.decoding import decoder


def _thermal_ids(instance):
    ids = set()
    for pair in instance.get("thermal_pairs") or ():
        if isinstance(pair, dict):
            for left, right in (("u", "v"), ("a", "b"), ("i", "j"), ("source", "target")):
                if left in pair and right in pair:
                    ids.update((str(pair[left]), str(pair[right])))
                    break
        elif len(pair) >= 2:
            ids.update((str(pair[0]), str(pair[1])))
    return ids


def shared_bounds(instance, *placements):
    """One viewport for both phases, including terminals outside the outline."""
    width, height = instance["metadata"]["outline"]
    xs, ys = [0, width], [0, height]
    for terminal in instance.get("terminals", ()):
        xs.append(terminal["x"])
        ys.append(terminal["y"])
    for placement in placements:
        for part in placement["positions"]:
            xs.extend((part["x"], part["x"] + part["width"]))
            ys.extend((part["y"], part["y"] + part["height"]))
    margin = max(max(xs) - min(xs), max(ys) - min(ys), 1) * 0.04
    return (min(xs) - margin, max(xs) + margin), (min(ys) - margin, max(ys) + margin)


def placement_figure(instance, placement, title, bounds, *, selected_net=None, show_terminals=False):
    """Draw real rectangles; optionally inspect one schematic network."""
    parts = placement["positions"]
    part_by_id = {part["id"]: part for part in parts}
    if len(part_by_id) != len(instance["components"]):
        raise ValueError("The placement must contain every component once")
    centers = {
        uid: (part["x"] + part["width"] / 2, part["y"] + part["height"] / 2)
        for uid, part in part_by_id.items()
    }
    centers.update({t["id"]: (t["x"], t["y"]) for t in instance.get("terminals", ())})
    thermal = _thermal_ids(instance)
    figure = go.Figure()

    if selected_net is not None:
        net = instance["nets"][selected_net]
        points = [centers[member] for member in net]
        # One shared hub communicates membership without drawing a dense clique.
        hub = (sum(x for x, _ in points) / len(points),
               sum(y for _, y in points) / len(points))
        link_x, link_y = [], []
        for point in points:
            link_x.extend((point[0], hub[0], None))
            link_y.extend((point[1], hub[1], None))
        figure.add_trace(go.Scatter(
            x=link_x, y=link_y, mode="lines", name="Réseau sélectionné",
            line=dict(color="#315f91", width=2), hoverinfo="skip",
        ))

    width, height = instance["metadata"]["outline"]
    figure.add_shape(type="rect", x0=0, y0=0, x1=width, y1=height,
                     line=dict(color="#162e41", width=3), fillcolor="rgba(0,0,0,0)")
    for part in parts:
        x, y = part["x"], part["y"]
        is_thermal = part["id"] in thermal
        figure.add_shape(
            type="rect", x0=x, y0=y, x1=x + part["width"], y1=y + part["height"],
            line=dict(color="#a82f3c" if is_thermal else "#075c55", width=2.5),
            fillcolor="#f3b9be" if is_thermal else "#bce9df",
        )
    figure.add_trace(go.Scatter(
        x=[centers[p["id"]][0] for p in parts],
        y=[centers[p["id"]][1] for p in parts],
        text=[p["id"] for p in parts],
        customdata=[[p["width"], p["height"]] for p in parts],
        mode="markers+text" if len(parts) <= 30 else "markers",
        textposition="middle center", textfont=dict(size=11, color="#123d3c"),
        marker=dict(size=2 if len(parts) <= 30 else 5, color="#075c55"),
        name="Composants",
        hovertemplate="%{text} · %{customdata[0]} × %{customdata[1]}<extra></extra>",
    ))
    terminals = instance.get("terminals", ())
    visible_terminals = ([t for t in terminals if show_terminals or
                          (selected_net is not None and t["id"] in instance["nets"][selected_net])]
                         if terminals else [])
    if visible_terminals:
        figure.add_trace(go.Scatter(
            x=[t["x"] for t in visible_terminals], y=[t["y"] for t in visible_terminals],
            text=[t["id"] for t in visible_terminals], mode="markers", name="Terminaux fixes",
            marker=dict(size=4, color="#b2712d", symbol="circle"),
            hovertemplate="%{text}<extra></extra>",
        ))
    figure.update_layout(
        title=title, height=530, template="plotly_white", hovermode="closest",
        margin=dict(l=20, r=20, t=45, b=20), showlegend=False,
    )
    figure.update_xaxes(title="x", range=bounds[0], showgrid=True)
    figure.update_yaxes(title="y", range=bounds[1], scaleanchor="x", scaleratio=1,
                        showgrid=True)
    return figure


@st.fragment
def show_placements(instance, initial, best):
    """Keep network selection local so it does not rerun the entire page."""
    start, finish = decoder(initial, instance), decoder(best, instance)
    bounds = shared_bounds(instance, start, finish)
    st.subheader("Placement initial et optimisé")
    nets = instance.get("nets", ())
    choices = ["Aucun", *(f"Réseau {i + 1} ({len(net)} éléments)" for i, net in enumerate(nets))]
    selected = st.selectbox("Connexions à inspecter", choices, key="viz_net")
    net_index = None if selected == "Aucun" else choices.index(selected) - 1
    show_terminals = st.checkbox("Afficher tous les terminaux fixes", value=False,
                                 key="viz_terminals")
    chart_width = ({"width": "stretch"} if "width" in signature(st.plotly_chart).parameters
                   else {"use_container_width": True})
    left, right = st.columns(2)
    with left:
        st.plotly_chart(placement_figure(instance, start, "Initial", bounds,
                                        selected_net=net_index, show_terminals=show_terminals),
                        **chart_width)
    with right:
        st.plotly_chart(placement_figure(instance, finish, "Optimisé", bounds,
                                        selected_net=net_index, show_terminals=show_terminals),
                        **chart_width)
    st.caption("Un réseau sélectionné montre ses membres par des traits schématiques 2D ; "
               "ce ne sont ni des pistes routées ni des couches 3D. "
               "Rouge : composants des paires thermiques, si l'instance en définit.")
