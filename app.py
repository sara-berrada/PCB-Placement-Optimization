"""Interface du membre 5. Démarrage : streamlit run app.py."""

from pcb_ui.bridge import Services
from pcb_ui.workspace import render
from src.data_generator import generate_instance
from src.evaluation import cout, creer_fonction_cout, evaluer_solution
from src.neighborhood import voisin
from src.solution import solution_initiale


if __name__ == "__main__":
    # Point unique de raccordement aux modules PCB (voir pcb_ui/README.md).
    # Dessin des placements : partie du membre 6, à brancher avec show=...
    render(Services(
        initial=solution_initiale,
        neighbor=voisin,
        cost=cout,
        generate=generate_instance,
        evaluate=evaluer_solution,
        weighted_cost=lambda config, instance: creer_fonction_cout(config, instance=instance),
    ))
