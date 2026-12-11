# Proyecto 1 · ITACA

## Bitácora de prácticas → Bloque 1 · Práctica P1: Ingesta de datos ITACA (XML)

### Fuentes de datos

| Tabla | Fichero | Registro XML | Campos ingestados | Frecuencia esperada |
|---|---|---|---|---|
| alumnos | `alumnos.xml` | `<alumno>` | Anyo, NIA, sexo, nacionalidad, provincia, municipio, ensenanza, curso, grupo, turno, linea, modalidad, repite, estado_matricula, tipo_matricula, fecha_matricula, fecha_ingreso_centro | Una exportación por curso escolar; cambia con altas y bajas |
| cursos | `cursos.xml` | `<curso>` | Anyo, codigo, nombre_cas, nombre_val, abreviatura, ensenanza, padre | Una por curso escolar |
| calificaciones | `calificaciones.xml` | `<calificacion>` | Anyo, evaluacion, alumno, ensenanza, curso, contenido, bloque_contenido, nota_numerica, tipo_nota | Cambia en cada evaluación |
| contenidos | `contenidos.xml` | `<contenido>` | Anyo, codigo, nombre_cas, nombre_val, ensenanza, curso | Una por curso escolar |

**Mecanismo de acceso:** exportación XML de ITACA, una carpeta por curso escolar en `data/exportaciones/` (2021-22 a 2025-26), cada una con `alumnos`, `calificaciones`, `contenidos`, `cursos` y `grupos`.

**Estructura de cada XML:**

```xml
<centro codigo="46019660" denominacion="CIPFP MISLATA" curso="2025" fechaExportacion="...">
  <cursos>
    <curso codigo="..." nombre_cas="..." ... />
  </cursos>
</centro>
```

- Los datos van en **atributos**, no en etiquetas hijas.
- Los registros están dos niveles por debajo de la raíz (`centro` → `cursos` → `curso`).
- El campo **Anyo** sale del atributo `curso` de `<centro>`.

### Proceso

```mermaid
flowchart LR
  X[data/exportaciones/AAAA-AA/*.xml] --> P[parsear_xml: atributos + Anyo]
  P --> M[Minimización: solo campos del enunciado]
  M --> A[Anonimización del NIA]
  A --> J[(data/raw/tabla_fecha.json)]
  J --> V[Validación entre tablas]
```

1. `leer_tabla` recorre las 5 carpetas de curso y junta los registros de cada tabla.
2. `parsear_xml` lee cada registro con `nodo.get(campo)` y le añade `Anyo`.
3. `anonimizar` sustituye el NIA en `alumnos.NIA` y `calificaciones.alumno`.
4. `guardar` escribe un JSON por tabla en `data/raw/`.
5. `validar` comprueba la coherencia entre tablas.

### Decisiones tomadas

- **Minimización:** solo se guardan los campos del enunciado. Nombre, apellidos, documento, teléfonos, emails, SIP y expediente nunca salen del XML.
- **Anonimización del NIA:** SHA-256 truncado a 10 caracteres. Cada NIA se calcula **una sola vez** (diccionario en memoria) y se reutiliza, así el mismo alumno tiene el mismo código en `alumnos` y `calificaciones` y en todos los cursos.
- **Limitación conocida:** el NIA tiene 8 dígitos, así que un hash sin clave podría revertirse probando todos los valores. Mejora propuesta: añadir una **sal secreta** guardada en `.env`.
- **Un JSON por tabla** con los 5 cursos juntos; el campo `Anyo` los distingue.
- **Buenas prácticas:** `logging` con fecha y nivel, rutas relativas al proyecto, y manejo de errores por fichero (si falta o está mal formado se registra y se sigue) y por tabla.
- `grupos.xml` no se ingesta porque el paso 3 del enunciado no lo pide.

### Resultado

| Tabla | Registros |
|---|---|
| alumnos | 7.193 |
| cursos | 413 |
| calificaciones | 106.814 |
| contenidos | 1.688 |

- **4.304** NIA distintos anonimizados.
- El NIA real de ejemplo `10323382` aparece **0 veces** en los JSON.
- **0** alumnos con un curso inexistente en su año.
- **188** calificaciones (0,18 %) cuyo alumno no aparece en la tabla de alumnos de ese año.

### Incidencias

- El **objetivo** del enunciado habla de cinco tablas (Alumnos, Módulos, Calificaciones, Grupos, Horas), pero el **paso 3** y el esqueleto piden cuatro (alumnos, cursos, contenidos, calificaciones). Se siguió el paso 3.
- El esqueleto usa `findtext()` y `for nodo in raiz`, pero los XML guardan los datos en atributos y un nivel más abajo. Se adaptó con `nodo.get()` y `raiz.find(tabla)`.
- Los XML vienen en una subcarpeta por curso escolar, no en `data/exportaciones/` directamente.
- 188 calificaciones sin alumno en su año: probablemente bajas que no salen en la exportación de alumnos. Se registran, no se eliminan.
- Algunos campos vacíos vienen como un espacio (`" "`), por ejemplo `tipo_matricula`. Se guardan tal cual; la limpieza corresponde a bloques posteriores.

### Uso

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install pandas
# Copiar las exportaciones en data/exportaciones/<curso>/
python ingesta\ingesta_itaca_xml.py
```
## Bloque 4 · Práctica 14 · ETL con Apache NiFi

ETL del Proyecto 1 hecho con un flujo de NiFi, sin escribir código. Lee las tablas de ITACA de la zona raw de MinIO (variante A, JSON), las limpia, las combina y deja un modelo dimensional en la zona refined y en MongoDB.

### Entorno

Al `docker-compose.yml` le añadí dos servicios, los dos en la red `bigdata-net`, junto a Mongo:

- `minio` (consola en 9001, API en 9000). Uso la imagen `pgsty/minio` porque MinIO retiró sus imágenes de Docker Hub en septiembre de 2026 y quay.io ya no deja descargarlas sin cuenta. Es un fork de la comunidad y funciona igual (mismo S3, mismas variables).
- `nifi` con `apache/nifi:2.10.0`, en el puerto 8443. Lleva dos volúmenes: `nifi-conf`, donde se guarda el flujo, y `nifi-lookup`, donde se guarda el CSV de consulta.

Las contraseñas van en el `.env`, que no se sube a Git.

Datos de partida: los JSON de la ingesta del Bloque 1 traen los cursos 2021 a 2025. Con `filtrar_2025.py` me quedé solo con 2025 y los subí a `datalake/raw/itaca/<tabla>/anyo=2025/`.

| Tabla | Filas totales | Filas 2025 |
|---|---|---|
| cursos | 413 | 110 |
| contenidos | 1688 | 513 |
| calificaciones | 106814 | 25944 |
| alumnos | 7193 | 1531 |

### Parámetros y servicios

Parameter Context `itaca`: `minio_endpoint`, `minio_password` (sensible), `zona_origen` = `raw` y `formato` = `json`. Mongo no tiene autenticación, así que no hay `mongo_password` y los campos de usuario y contraseña del servicio de Mongo van vacíos.

Controller Services, todos dentro de `ETL-ITACA-P1`: Credenciales MinIO, Lector y Escritor de ficheros, Lector y Escritor JSON, Escritor CSV, Lookup cursos (`CSVRecordLookupService`) y MongoDB ITACA.

![Flujo general](practica14-nifi/capturas/flujo_general.png)

### PG 1 · Cursos aplanados

ListS3 → FetchS3Object → QueryRecord → UpdateAttribute → PutFile. Deja el CSV `/opt/nifi/lookup/cursos_planos.csv` con 59 cursos (1º y 2º), cada uno con su ciclo, grado y familia.

```sql
SELECT c.Anyo || '_' || c.codigo AS clave,
       c.codigo AS curso_codigo,
       c.abreviatura AS curso_abreviatura,
       CASE WHEN c.nombre_cas LIKE 'Primero%' THEN 'Primero' ELSE 'Segundo' END AS primseg,
       c1.nombre_cas AS ciclo,
       c1.abreviatura AS ciclo_abreviatura,
       g.nombre_cas AS grado,
       f.nombre_cas AS familia
FROM FLOWFILE c
JOIN FLOWFILE c1 ON c1.Anyo = c.Anyo  AND c1.codigo = c.padre
JOIN FLOWFILE g  ON g.Anyo  = c1.Anyo AND g.codigo  = c1.padre
JOIN FLOWFILE f  ON f.Anyo  = g.Anyo  AND f.codigo  = g.padre
WHERE c.nombre_cas LIKE 'Primero%' OR c.nombre_cas LIKE 'Segundo%'
```

Equivalencia con la agregación `cursos_planos` del Bloque 2:

| SQL en NiFi | MongoDB (Bloque 2) |
|---|---|
| `WHERE ... LIKE 'Primero%' OR 'Segundo%'` | `$match` con `^(Primero\|Segundo)` |
| cada `JOIN FLOWFILE` sube un nivel por `padre` | un `$lookup` + `$unwind` por nivel |
| `clave` = año + código | no hacía falta |
| `CASE ... AS primseg` | `$split` del nombre |

Los JOIN son internos, igual que los `$unwind`: un curso al que le falte un nivel no aparece.

En mis JSON el campo del año viene como `Anyo`, con A mayúscula, así que lo cambié en todas las consultas.

![PG 1](practica14-nifi/capturas/pg1_cursos_aplanados.png)

### PG 2 · Módulos con curso

ListS3 → FetchS3Object → LookupRecord → QueryRecord → PartitionRecord → PutS3Object + PutMongoRecord.

El LookupRecord busca la clave `concat(/Anyo, '_', /curso)` en el CSV del PG 1 y, con `Insert Record Fields` y `Result RecordPath = /`, añade al módulo todas las columnas de su curso. Es un left join: si un módulo no encuentra su curso, sigue sin esos campos.

Resultado: 513 módulos en `refined/itaca/modulos_con_curso/anyo=2025/` y en la colección `modulos_con_curso`, con clave `id_modulo` = año + curso + código.

Data Provenance del LookupRecord, el mismo módulo (5021 · Incidentes de ciberseguridad) antes y después:

![Antes del lookup](practica14-nifi/capturas/provenance_antes.png)
![Después del lookup](practica14-nifi/capturas/provenance_despues.png)

![PG 2](practica14-nifi/capturas/pg2_modulos_con_curso.png)

### PG 3 · Alumnos

ListS3 → FetchS3Object → QueryRecord → PartitionRecord → PutS3Object + PutMongoRecord.

Un alumno puede salir varias veces (de baja en un curso y matriculado en otro, o con dos matrículas). Para quedarme con una fila por alumno, a cada fila le construyo una clave de preferencia en texto:

1. `1` si la matrícula está vigente (`M`) y `0` si no, para que la vigente gane siempre.
2. La fecha de matrícula como `aaaammdd`, para que a igual estado gane la más reciente.
3. Curso y grupo, para desempatar.

Una subconsulta calcula la clave máxima de cada alumno, y el JOIN se queda con la fila que la tiene.

- Filas de 2025: 1531
- Alumnos distintos: 1470
- Filas duplicadas eliminadas: 61

Columnas que dejo fuera por minimización de datos (RGPD): `nacionalidad`, `provincia`, `municipio`, `linea`, `modalidad`, `ensenanza`, `tipo_matricula` y `fecha_ingreso_centro`. Se quedan `nia` (seudonimizado en el Bloque 1), curso, grupo, turno, sexo, repite, estado y fecha de matrícula.

Otros cambios de limpieza: `NULLIF(TRIM(x), '')` para los campos que llegan con un espacio, y la fecha pasa de `dd/mm/aaaa` a `aaaa-mm-dd`. Respecto a la consulta de la práctica, cambié `CAST(a.repite AS INTEGER)` por `CAST(NULLIF(TRIM(a.repite), '') AS INTEGER)`, para que un espacio en blanco no rompa el fichero entero.

![PG 3](practica14-nifi/capturas/pg3_alumnos.png)

### PG 4 · Calificaciones

ListS3 → FetchS3Object → QueryRecord → PartitionRecord → PutS3Object + PutMongoRecord. Las calificaciones no se enriquecen.

```sql
SELECT Anyo || '_' || alumno || '_' || curso || '_' || contenido || '_' || evaluacion AS id_calificacion,
       Anyo AS anyo, evaluacion, alumno AS nia, curso, contenido,
       MAX(CAST(nota_numerica AS DOUBLE)) AS nota
FROM FLOWFILE
WHERE evaluacion IN ('01', '02', 'FI', 'EX')
  AND CAST(nota_numerica AS DOUBLE) BETWEEN 0 AND 10
  AND NOT (evaluacion = 'EX' AND CAST(nota_numerica AS DOUBLE) = 0)
GROUP BY Anyo, evaluacion, alumno, curso, contenido
```

Antes comprobé que todas las notas son numéricas, para que el CAST no pueda fallar.

| Regla | Filas que quita |
|---|---|
| Evaluación que no es 01, 02, FI o EX | 225 (FO 109, PO 31, FE 24, P1 21, P2 18, F1 8, FA 6, P3 3, PE 3, P0 2) |
| Nota fuera de 0-10 | 0 |
| Nota 0 en la extraordinaria (EX) | 1349 |
| Duplicados (se queda la nota más alta) | 246 |
| **Total** | **25944 → 24124** |

Son supuestos, no verdades: tomo el 0 en EX como "no presentado", y los códigos de evaluación que quito no los he confirmado con la documentación de ITACA. Si el centro dijera otra cosa, solo habría que cambiar la consulta y volver a ejecutar.

Las notas se leen del fichero de la zona raw, no de la tabla Iceberg del Bloque 3, así que las correcciones hechas en Iceberg no aparecen aquí.

![PG 4](practica14-nifi/capturas/pg4_calificaciones.png)

### Modelo dimensional

```
 alumnos_limpios              modulos_con_curso
 (id_alumno)                  (id_modulo)
 anyo, nia, curso,            anyo, curso, contenido,
 grupo, turno...              nombre_modulo, ciclo,
       |                      grado, familia...
       | anyo + nia                 | anyo + curso + contenido
       |                            |
       +------ calificaciones_limpias ------+
               (id_calificacion)
               anyo, nia, curso, contenido,
               evaluacion, nota
```

`calificaciones_limpias` es la tabla de hechos: una fila por nota, con la medida `nota` y las claves. Las dos dimensiones le dan contexto. No copio los datos del curso en cada nota, porque serían más de 24.000 repeticiones de lo mismo; el dashboard las une por las claves cuando lo necesita. Los agregados (medias, % de aprobados) ya no se calculan en el ETL, sino en Power BI.

![Colecciones en MongoDB](practica14-nifi/capturas/mongo_colecciones.png)

### Comprobaciones

| Comprobación | Resultado |
|---|---|
| cursos_planos.csv | 59 cursos + cabecera |
| modulos_con_curso | 513 |
| alumnos_limpios | 1470 |
| calificaciones_limpias | 24124 |
| Calificaciones sin alumno | 0 |
| Calificaciones sin módulo | 0 |
| Segunda ejecución (subí otra vez el fichero) | sigue en 24124 |

La carga es idempotente: en refined siempre se escribe en la misma ruta y Mongo hace upsert por la clave (`Update Key Fields`). Todos los `failure` van a un LogAttribute (`Registrar errores`) en cada grupo, así que ningún error se pierde en silencio.

### Programación

Los cuatro ListS3 pasan a CRON driven: el de cursos a las 2:50 (`0 50 2 * * ?`), para que el CSV de consulta esté al día, y los otros tres a las 3:00 (`0 0 3 * * ?`), después de la ingesta nocturna. NiFi usa CRON de Quartz, en el que el primer campo son los segundos.

### Problemas que me encontré

- `minio/minio` ya no se descarga: lo cambié por `pgsty/minio`.
- El PutFile fallaba con *Permission denied* en `/opt/nifi/lookup`, porque el volumen se crea como root y NiFi trabaja con el usuario `nifi`. Lo arreglé con `docker exec -u root bigdata-nifi chown -R nifi:nifi /opt/nifi/lookup`.
- En la terminal de Windows (MSYS2), las rutas `/opt/...` se convierten en `C:/Program Files/Git/opt/...`. Se evita poniendo `MSYS_NO_PATHCONV=1` delante del comando.
- Para volver a procesar un fichero ya listado, hay que borrar el estado del ListS3 (*View State → Clear state*) o volver a subir el fichero.

### NiFi vs Spark

| | NiFi | Spark |
|---|---|---|
| Tiempo de desarrollo | Más del que esperaba la primera vez, sobre todo aprendiendo la interfaz. Copiando grupos, los dos últimos salieron muy rápido | Hay que escribir y probar código, pero queda todo en un fichero |
| Depurar | Muy cómodo: ves las colas, los errores en cada processor y el contenido antes y después con el Data Provenance | Hay que meter prints o mirar los logs |
| Versionar | Se exporta un JSON grande, difícil de revisar a mano | El código se versiona en Git sin problema |
| Con 100 veces más datos (unos 2,4 millones de notas) | El QueryRecord procesa cada fichero entero en un nodo, así que habría que partir los ficheros o pasar el cálculo pesado a otra herramienta | Está hecho para eso: reparte el trabajo en un clúster |

En resumen, para mover datos entre sistemas, con reintentos y trazabilidad, NiFi va muy bien. Para cálculos grandes usaría Spark: NiFi trae y prepara los datos, y Spark hace el cálculo pesado.

### Entregables

- `practica14-nifi/nifi/ETL-ITACA-P1.json`: definición del flujo, sin los parámetros sensibles.
- `practica14-nifi/docker-compose.yml`, con los servicios `minio` y `nifi`.
- Capturas en `practica14-nifi/capturas/`.
- Scripts de apoyo: `practica14-nifi/filtrar_2025.py` y `practica14-nifi/contar_limpieza.py`.
