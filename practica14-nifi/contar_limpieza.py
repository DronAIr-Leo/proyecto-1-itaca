import json
from collections import Counter

f = "datalake_upload/raw/itaca/calificaciones/anyo=2025/calificaciones_2026-10-29.json"
d = json.load(open(f, encoding="utf-8"))
validas = {"01", "02", "FI", "EX"}

r1 = [r for r in d if r["evaluacion"] not in validas]
d1 = [r for r in d if r["evaluacion"] in validas]
r2 = [r for r in d1 if not 0 <= float(r["nota_numerica"]) <= 10]
d2 = [r for r in d1 if 0 <= float(r["nota_numerica"]) <= 10]
r3 = [r for r in d2 if r["evaluacion"] == "EX" and float(r["nota_numerica"]) == 0]
d3 = [r for r in d2 if not (r["evaluacion"] == "EX" and float(r["nota_numerica"]) == 0)]
claves = Counter((r["Anyo"], r["evaluacion"], r["alumno"], r["curso"], r["contenido"]) for r in d3)

print("total:", len(d))
print("1 evaluacion no valida:", len(r1), dict(Counter(r["evaluacion"] for r in r1)))
print("2 nota fuera de 0-10:", len(r2))
print("3 EX con nota 0:", len(r3))
print("4 duplicados quitados:", len(d3) - len(claves))
print("final:", len(claves))
