"""Interface du membre 5. Démarrage : streamlit run app.py."""

from pcb_ui.bridge import Services
from pcb_ui.workspace import render
from src.data_generator import generate_instance


if __name__ == "__main__":
    render(Services(
        generate=generate_instance
    ))