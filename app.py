"""Interface du membre 5. Démarrage : streamlit run app.py."""

from pcb_ui.bridge import Services
from pcb_ui.workspace import render


if __name__ == "__main__":
    # Point unique de raccordement aux modules PCB (voir pcb_ui/README.md).
    render(Services())
