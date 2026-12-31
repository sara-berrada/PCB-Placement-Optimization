"""Interface du membre 5. Démarrage : streamlit run app.py."""

from pcb_ui.bridge import Services
from pcb_ui.workspace import render
from src.data_generator import generate_instance
from src.evaluation import cout, creer_fonction_cout, evaluer_solution
from src.neighborhood import voisin
from src.solution import solution_initiale
from src.visualization import show_placements
from src.decoding import positions
from src.experiment_metrics import ExperimentEvaluator


def experiment_diagnostics(instance, solution):
    return ExperimentEvaluator(instance).measure_placement(positions(instance, solution))


def experiment_run(instance, initial, result, scenario_id, seed):
    evaluator = ExperimentEvaluator(instance)
    return evaluator.measure_run(
        positions(instance, initial), positions(instance, result["best"]),
        scenario_id=scenario_id, method="Recuit simulé", seed=seed,
        final_cost=result["cout_best"], duration_seconds=result["temps"],
        admissible=evaluer_solution(result["best"], instance).est_admissible,
    )


if __name__ == "__main__":
    # Point unique de raccordement aux modules PCB (voir pcb_ui/README.md).
    render(Services(
        initial=solution_initiale,
        neighbor=voisin,
        cost=cout,
        generate=generate_instance,
        evaluate=evaluer_solution,
        weighted_cost=lambda config, instance: creer_fonction_cout(config, instance=instance),
        show=show_placements,
        diagnose=experiment_diagnostics,
        experiment_run=experiment_run,
        summarize_runs=ExperimentEvaluator.summarize_runs,
    ))
