import json, os

ORIGEN = "C:/Users/grifo/Desktop/curso BD aplicado/practicos de BIG DATA APLICADO/proyecto-1-itaca/data/raw"
DESTINO = "C:/Users/grifo/bigdata/bigdata-p1-itaca-xml/datalake_upload/raw/itaca"
FECHA = "2026-10-29"
ANYO = "2025"

for tabla in ["cursos", "contenidos", "calificaciones", "alumnos"]:
    with open(f"{ORIGEN}/{tabla}_{FECHA}.json", encoding="utf-8") as f:
        datos = json.load(f)
    filtrado = [r for r in datos if r.get("Anyo") == ANYO]
    carpeta = f"{DESTINO}/{tabla}/anyo={ANYO}"
    os.makedirs(carpeta, exist_ok=True)
    with open(f"{carpeta}/{tabla}_{FECHA}.json", "w", encoding="utf-8") as f:
        json.dump(filtrado, f, ensure_ascii=False, indent=2)
    print(f"{tabla}: {len(datos)} -> {len(filtrado)} registros de {ANYO}")
