def load_blocks(file_path):
    components = []
    terminals = []
    metadata = {}

    with open(file_path, "r") as file:
        for line in file:
            line = line.strip()

            if not line:
                continue

            parts = line.split()

            if parts[0] == "Outline:":
                metadata["outline"] = [
                    int(parts[1]),
                    int(parts[2])
                ]

            elif parts[0] == "NumBlocks:":
                metadata["num_blocks"] = int(parts[1])

            elif parts[0] == "NumTerminals:":
                metadata["num_terminals"] = int(parts[1])

            elif len(parts) == 4 and parts[1] == "terminal":
                terminals.append({
                    "id": parts[0],
                    "x": int(parts[2]),
                    "y": int(parts[3])
                })

            elif len(parts) == 3:
                components.append({
                    "id": parts[0],
                    "width": int(parts[1]),
                    "height": int(parts[2])
                })

    return {
        "metadata": metadata,
        "components": components,
        "terminals": terminals
    }

def load_nets(file_path):
    nets = []

    with open(file_path, "r") as file:
        lines = [
            line.strip()
            for line in file
            if line.strip()
        ]

    num_nets = int(lines[0].split()[1])

    i = 1

    while i < len(lines):

        if not lines[i].startswith("NetDegree:"):
            raise ValueError(f"Ligne inattendue : {lines[i]}")

        degree = int(lines[i].split()[1])

        members = lines[i + 1:i + 1 + degree]

        if len(members) != degree:
            raise ValueError("Net incomplet")

        nets.append(members)

        i += degree + 1

    if len(nets) != num_nets:
        raise ValueError("Nombre de nets incorrect")

    return nets

def load_benchmark(block_path, net_path):

    data = load_blocks(block_path)

    data["nets"] = load_nets(net_path)

    return data

if __name__ == "__main__":

    data = load_benchmark(
        "data/raw/benchmarks/MCNC/apte.block",
        "data/raw/benchmarks/MCNC/apte.nets"
    )

    print("Métadonnées :", data["metadata"])

    print("Composants :", len(data["components"]))

    print("Terminaux :", len(data["terminals"]))

    print("Nets :", len(data["nets"]))

    print("Premier composant :", data["components"][0])
    
    print("Premier net :", data["nets"][0])