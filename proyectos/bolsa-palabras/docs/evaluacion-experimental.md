# Evaluación experimental de desempeño

Proyecto Clausura: Bolsa de palabras con MPI. Equipo: Tania Hernandez y Tamara Schnaas.

**Resumen.** La versión MPI supera el speedup mínimo exigido (1.2x) con **q ≥ 2** en todas las
configuraciones probadas: la media va de **1.60x** en q = 2 hasta **2.56x** en q = 8-11, y la
**peor repetición individual** de todo el experimento (30 corridas con q ≥ 2) fue **1.44x**, bien
arriba del mínimo. Con q = 1 el speedup es ~1.0x (sin ganancia, como se espera: un solo proceso no
tiene con quién repartir el trabajo). Una prueba de robustez aparte
([`robustez-sin-libro-dominante.md`](robustez-sin-libro-dominante.md)) confirma que el resultado
no depende de tener un libro mucho más grande que los demás en el corpus. **Con descarga real** (los 7 libros
desde un espejo de Project Gutenberg, porque `gutenberg.org` estaba en mantenimiento) el speedup
total es **1.58x** con q = 2, **2.69x** con q = 4 y **3.87x** con q = 8 (sección 3).

| Archivo | Contenido |
|---|---|
| [`experiments/corridas_locales.txt`](../experiments/corridas_locales.txt) | Las 35 corridas crudas (salida de `bolsa_mpi`), una por `q` y repetición |
| [`experiments/resultados_locales.csv`](../experiments/resultados_locales.csv) | Resumen: media, mínimo y máximo del speedup por `q` |
| [`experiments/speedup_locales.png`](../experiments/speedup_locales.png) | Gráfica de esta tabla |
| [`experiments/corridas_red.txt`](../experiments/corridas_red.txt), [`resultados_red.csv`](../experiments/resultados_red.csv), [`speedup_red.png`](../experiments/speedup_red.png) | Corridas con descarga real desde un espejo de Gutenberg (sección 3) |
| [`robustez-sin-libro-dominante.md`](robustez-sin-libro-dominante.md) | Prueba aparte: ¿se mantiene el speedup sin un libro dominante en el corpus? |

## 1. Definición del experimento

### Qué se varía

| Parámetro | Valores |
|---|---|
| Número de procesos `q` | 1, 2, 3, 4, 6, 8, 11 |
| Repeticiones | **5** por valor de `q`, se reporta media, mínimo y máximo |

`q = 11` es el máximo posible en la máquina de prueba: `nproc` reporta 22, pero son **11 núcleos
físicos** con hyperthreading (2 hilos por núcleo); Open MPI cuenta núcleos físicos y rechaza
`-np` mayor a 11 ("not enough slots").

### Qué se deja fijo

- **Corpus:** 6 "libros" locales derivados de `temas/pg100.txt` (obras completas de Shakespeare),
  generados por `data/preparar_libros_locales.sh` en `data/urls_locales.txt`. Uno de los 6 pesa
  mucho más que los otros cinco juntos (4.1 de 5.4 MB), como pasa con `pg100` dentro de
  `data/urls.txt` — un libro local en vez de descargarlo evita los bloqueos temporales (503) de
  Gutenberg y hace que las 35 corridas sean reproducibles sin depender de la red.
- **`TROZO = 256 * 1024`** (tamaño de los trozos en los que se parte cada libro para repartir el
  conteo). Se probó entre 16 KB y 512 KB sin diferencia apreciable (ver
  [`descripcion-codigo.md`](descripcion-codigo.md), sección 4b); se usó el valor por defecto del
  código en las 35 corridas.
- **Compilación:** `g++`/`mpic++ -O2 -std=c++17`, igual en ambos binarios, así la diferencia de
  tiempo viene del algoritmo y del reparto de trabajo, no del compilador.
- k = 6 libros en todas las corridas (el programa funciona para cualquier k; no se varió aquí
  porque el enunciado pide medir el efecto de **q**, no de k).

### Qué se mide

`bolsa_mpi` corre, en una sola ejecución, la versión serial (rank 0) y luego la paralela (todos
los procesos), y mide ambas con `MPI_Wtime()`:

- **`T_serial`** y **`T_paralelo`**: tiempo total (descarga + procesamiento) de cada versión.
- **Speedup total** = `T_serial / T_paralelo`: la métrica principal, porque el enunciado dice que
  el programa descarga los libros dinámicamente.
- **Speedup de procesamiento**: igual pero sin la descarga, para ver cuánto del speedup viene de
  paralelizar el conteo (que se reparte por trozos, balanceado) contra la descarga (que se
  reparte por libro, menos balanceada, y pesa más cuando hay red real).
- **Tiempo de unión** (`p_union`): cuánto tarda el proceso 0 en sumar los conteos, armar el
  vocabulario y escribir el CSV — la parte serial que ningún `q` puede acelerar (límite de
  Amdahl). En las 35 corridas está entre 0.045 s y 0.065 s en promedio por `q`; no crece con `q`
  (tiene sentido: es trabajo de un solo proceso sobre el mismo total de datos).
- **Matrices idénticas**: cada corrida de `bolsa_mpi` compara su matriz paralela contra la serial
  de esa misma ejecución. Las **35 corridas dieron matrices idénticas**; además, el CSV de
  `bolsa_serial` (corrida aparte) y el de `bolsa_mpi` se compararon contra la matriz "esperada"
  de `data/validar_sklearn.py` (`CountVectorizer` de sklearn con el mismo patrón de tokenización):
  también idénticas, 23,655 palabras de vocabulario.

### Cómo se corrió

```bash
bash data/preparar_libros_locales.sh        # genera data/urls_locales.txt (una sola vez)
for q in 1 2 3 4 6 8 11; do
  for rep in 1 2 3 4 5; do
    mpirun -np $q ./bolsa_mpi data/urls_locales.txt salida_mpi.csv
  done
done
python3 experiments/analizar_corridas.py    # resume y grafica
```

## 2. Resultados

| q | speedup media | speedup mínimo | speedup máximo | T_serial (s) | T_paralelo (s) |
|---|---|---|---|---|---|
| 1 | 1.05 | 0.88 | 1.23 | 0.303 | 0.295 |
| 2 | 1.60 | 1.44 | 1.99 | 0.276 | 0.174 |
| 3 | 2.07 | 1.83 | 2.23 | 0.255 | 0.125 |
| 4 | 2.14 | 1.95 | 2.34 | 0.236 | 0.111 |
| 6 | 2.33 | 2.19 | 2.60 | 0.268 | 0.115 |
| 8 | 2.55 | 2.32 | 3.29 | 0.282 | 0.112 |
| 11 | 2.56 | 2.27 | 2.85 | 0.297 | 0.117 |

(tabla completa, con el speedup de solo procesamiento y el tiempo de unión, en
[`experiments/resultados_locales.csv`](../experiments/resultados_locales.csv))

![Speedup contra número de procesos](../experiments/speedup_locales.png)

**Lectura:** el speedup sube rápido de q = 1 a q = 4 (donde ya se gana más de 2x), sigue subiendo
más despacio hasta q = 8, y se aplana entre q = 8 y q = 11. Dos razones para el aplanamiento:
(1) la máquina tiene 11 núcleos físicos, así que arriba de ahí ya no hay más paralelismo real de
hardware; (2) con solo 6 libros y ~5.4 MB de texto total, repartir entre más procesos reparte
trozos cada vez más chicos, y el costo fijo de `MPI_Alltoallv`/`MPI_Gatherv` (que no depende del
tamaño de los datos sino de cuántos procesos participan) empieza a pesar más en proporción. Esto
es justo lo que predice la ley de Amdahl: con una parte serial fija (la unión, sección 1), hay un
techo al speedup que ningún aumento de `q` puede superar, y ese techo se nota más entre pocos
procesos cuando el trabajo paralelizable total es chico.

## 3. Corrida con descarga real desde un espejo de Project Gutenberg

`www.gutenberg.org` estuvo en mantenimiento (503 "Temporarily Down for Maintenance") del 24 al 29
de noviembre de 2026, así que las URLs de `data/urls.txt` no se podían usar. Los mismos 7 libros se
descargaron de un **espejo** de Project Gutenberg: [`data/urls_espejo.txt`](../data/urls_espejo.txt)
(`mirrors.xmission.com`). El programa no cambia: recibe otro listado de URLs y descarga con `curl`
igual que con `gutenberg.org`.

- **Verificación de los libros:** se leyó el inicio de cada archivo del espejo; los 7 números
  corresponden a los títulos esperados (Obras completas de Shakespeare, Hamlet, Romeo and Juliet,
  The Merchant of Venice, A Christmas Carol, A Tale of Two Cities, Oliver Twist).
- **Respaldo:** [`data/urls_espejo_pglaf.txt`](../data/urls_espejo_pglaf.txt) (servidor de la
  fundación de Project Gutenberg). Ese día bajaba a ~13 KB/s: `pg100` no alcanzó a descargarse en
  los 120 s de `--max-time` y el programa terminó los 4 procesos con `MPI_Abort`, como se diseñó
  (sección 5 de `descripcion-codigo.md`).
- **Diferencia con los libros locales:** los archivos del espejo (`<n>-0.txt`) empiezan
  directamente en `*** START OF THE PROJECT GUTENBERG EBOOK ...`, sin el encabezado largo de
  `pg<n>.txt`, así que el vocabulario no es idéntico al de `temas/pg100.txt`. Con los 7 libros la
  matriz tiene **7 x 30,236**.

**Condiciones:** MacBook Pro con Intel Core i9-9880H (8 núcleos físicos, 16 lógicos), Open MPI
5.0.11, q = 1, 2, 4 y 8, **3 repeticiones** por q (cada corrida descarga los ~9 MB dos veces, una
para la versión serial y otra para la paralela; se dejaron pocas repeticiones y una pausa de 3 s
para no cargar al espejo). Script: [`experiments/correr_red.sh`](../experiments/correr_red.sh).

| q | T_serial (s) | T_paralelo (s) | Speedup total (media) | mín – máx | Speedup de descarga (media) | Speedup de procesamiento (media) |
|---|---|---|---|---|---|---|
| 1 | 3.56 | 3.62 | 0.98 | 0.97 – 1.00 | 0.99 | 0.88 |
| 2 | 3.55 | 2.24 | **1.58** | 1.57 – 1.60 | 1.62 | 1.29 |
| 4 | 3.55 | 1.32 | **2.69** | 2.63 – 2.72 | 2.83 | 1.76 |
| 8 | 3.63 | 0.94 | **3.87** | 3.61 – 4.12 | 4.42 | 1.73 |

Las **12 de 12** corridas dieron matrices serial y paralela idénticas. Datos crudos en
[`experiments/corridas_red.txt`](../experiments/corridas_red.txt), resumen en
[`experiments/resultados_red.csv`](../experiments/resultados_red.csv) y gráfica en
[`experiments/speedup_red.png`](../experiments/speedup_red.png).

![Speedup con descarga real](../experiments/speedup_red.png)

**Lectura:**

- Con red, la descarga es ~90% del tiempo serial (3.3 de 3.6 s), así que el speedup total lo
  decide sobre todo la descarga en paralelo: q procesos descargan libros distintos al mismo tiempo.
- El speedup de descarga queda por debajo de q por **desbalance**: el reparto es por libro
  (`i mod q`) y `pg100` pesa 5.4 MB de ~9 MB. Con q = 8 cada proceso descarga a lo más un libro y el
  tiempo de la fase lo marca quien descarga `pg100`.
- El speedup de procesamiento se queda en ~1.7x con q = 4 y q = 8 por la **unión serial** en el
  proceso 0 (0.09 – 0.13 s, mayor que en las corridas locales porque el vocabulario es más grande:
  30,236 palabras contra 23,655). Es el límite de Amdahl descrito en la sección 2.
- **Posible sesgo a favor de la versión paralela:** la serial siempre corre primero, así que la
  paralela podría encontrar los archivos ya en la caché del servidor espejo. No se midió; el tiempo
  de descarga serial fue muy estable entre corridas (3.22 – 3.36 s), lo que sugiere que el efecto es
  chico.

Para repetir:

```
bash experiments/correr_red.sh                     # data/urls_espejo.txt, q = 1 2 4 8, 3 reps
python3 experiments/analizar_corridas.py experiments/corridas_red.txt \
    experiments/resultados_red.csv experiments/speedup_red.png \
    "Bolsa de palabras: 7 libros de un espejo de Gutenberg"
```
