"""Calibra el umbral de similitud de las sugerencias de preguntas frecuentes (US #22).

Script manual (no es un test). Pide a Ollama los embeddings de pares de consultas que
deberían agruparse y de pares que no, con el mismo prefijo que usan las sugerencias, e
imprime sus similitudes y un umbral entre los dos grupos. Ese valor va en la variable de
entorno FAQ_SUGGESTION_SIMILARITY (por defecto 0.80).

Uso, con el sistema levantado:
    docker compose exec flask python scripts/calibrar_sugerencias_faq.py
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.faq.suggestions import embed_for_clustering  # noqa: E402

SIMILAR = [
    ("¿Cuándo es la inscripción a cursadas?", "¿Hasta qué fecha me puedo inscribir a las materias?"),
    ("¿Cuándo son las mesas de final?", "¿Qué días se rinden los finales?"),
    ("¿Cómo pido un certificado de alumno regular?", "Necesito una constancia de alumno regular, ¿dónde la saco?"),
    ("¿Cuál es el horario de la biblioteca?", "¿A qué hora abre la biblioteca?"),
    ("¿Dónde veo la cartelera de la facultad?", "¿En qué lugar se publican los avisos de la cartelera?"),
    ("¿Cómo tramito una equivalencia?", "Quiero pedir equivalencia de una materia de otra facultad"),
]
DIFFERENT = [
    ("¿Cuándo es la inscripción a cursadas?", "¿Cuándo son las mesas de final?"),
    ("¿Cuál es el horario de la biblioteca?", "¿Cómo pido un certificado de alumno regular?"),
    ("¿Dónde veo la cartelera de la facultad?", "¿Cómo tramito una equivalencia?"),
    ("¿Qué materias tiene primer año?", "¿Cuándo son las mesas de final?"),
    ("¿Hasta qué fecha me puedo inscribir a las materias?", "¿Qué días se rinden los finales?"),
    ("¿Dónde queda el aula 5?", "¿A qué hora abre la biblioteca?"),
]


def similarities(pairs):
    texts = [text for pair in pairs for text in pair]
    vectors = np.asarray(embed_for_clustering(texts), dtype=float)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    return [float(vectors[2 * i] @ vectors[2 * i + 1]) for i in range(len(pairs))]


def show(title, pairs, values):
    print(f"\n{title}")
    for (a, b), value in sorted(zip(pairs, values), key=lambda item: item[1]):
        print(f"  {value:.3f}  {a}  |  {b}")


if __name__ == "__main__":
    similar, different = similarities(SIMILAR), similarities(DIFFERENT)
    show("Deberían agruparse:", SIMILAR, similar)
    show("No deberían agruparse:", DIFFERENT, different)
    low, high = min(similar), max(different)
    print(f"\nMínimo entre las parecidas: {low:.3f} · máximo entre las distintas: {high:.3f}")
    if low > high:
        print(f"Umbral sugerido (punto medio): {(low + high) / 2:.2f}")
    else:
        print("Los grupos se solapan: ningún umbral los separa del todo. Elige uno y revisa los grupos a mano.")
