# Evaluación experimental de desempeño

Proyecto Clausura: Bolsa de palabras con MPI. Equipo: Tania Hernandez y Tamara Schnaas.
Cómputo Paralelo y en la Nube, ITAM. Entrega: 1 de diciembre de 2026.

**Resumen.** La versión MPI supera el speedup mínimo exigido (**1.2x**) con **q ≥ 2** en los tres
experimentos, en todas las repeticiones:

| Experimento | Speedup total (media) | Peor repetición con q ≥ 2 |
|---|---|---|
| A. 6 libros locales, uno dominante (35 corridas) | 1.60x (q = 2) a 2.56x (q = 11) | 1.44x |
| B. 6 libros locales parejos (35 corridas) | 1.63x (q = 2) a 2.59x (q = 8) | 1.51x |
| C. **7 libros descargados de un espejo de Gutenberg** (12 corridas) | **1.58x (q = 2) a 3.87x (q = 8)** | 1.57x |

Con q = 1 el speedup es ~1.0x, como se espera: un solo proceso no tiene con quién repartir. En las
**82 corridas** la matriz paralela fue idéntica a la serial. El límite principal es la unión que
hace solo el proceso 0 (ley de Amdahl, sección 4.1).

| Archivo | Contenido |
|---|---|
| [`experiments/corridas_locales.txt`](../experiments/corridas_locales.txt), [`resultados_locales.csv`](../experiments/resultados_locales.csv), [`speedup_locales.png`](../experiments/speedup_locales.png) | Experimento A: corridas crudas, resumen y gráfica |
| [`experiments/corridas_parejo.txt`](../experiments/corridas_parejo.txt), [`resultados_parejo.csv`](../experiments/resultados_parejo.csv), [`speedup_parejo.png`](../experiments/speedup_parejo.png) | Experimento B (detalle en [`robustez-sin-libro-dominante.md`](robustez-sin-libro-dominante.md)) |
| [`experiments/corridas_red.txt`](../experiments/corridas_red.txt), [`resultados_red.csv`](../experiments/resultados_red.csv), [`speedup_red.png`](../experiments/speedup_red.png) | Experimento C: descarga real |
| [`experiments/analizar_corridas.py`](../experiments/analizar_corridas.py), [`correr_red.sh`](../experiments/correr_red.sh) | Scripts para resumir y repetir |

---

## 1. Definición del experimento

### Qué se varía

| Parámetro | Valores |
|---|---|
| Número de procesos `q` | A y B: 1, 2, 3, 4, 6, 8, 11. C: 1, 2, 4, 8 |
| Corpus (k libros) | A: 6 locales con uno dominante. B: 6 locales parejos. C: 7 descargados |
| Repeticiones | A y B: **5** por q. C: **3** por q (cada corrida descarga ~9 MB dos veces; pocas repeticiones para no cargar al servidor espejo) |

### Qué se deja fijo

- **Programa:** `bolsa_mpi` compilado con `mpic++ -O2 -std=c++17`. La serial y la paralela corren en
  el mismo binario, así que la diferencia de tiempo viene del reparto de trabajo, no del compilador.
- **`TROZO = 256 KB`.** Se probó entre 16 KB y 512 KB sin diferencia apreciable (ver
  [`descripcion-codigo.md`](descripcion-codigo.md), tabla de decisiones de la sección 3).
- **Corpus de A:** 6 "libros" cortados de `temas/pg100.txt` (obras completas de Shakespeare, el
  archivo que el profesor descargó antes de que Gutenberg entrara en mantenimiento) con
  `data/preparar_libros_locales.sh`. Uno pesa 4.1 de 5.4 MB, como `pg100` dentro de los 7 libros
  reales. Leer archivos locales hace que las corridas sean reproducibles sin depender de la red.
- **Corpus de B:** el mismo texto cortado en 6 libros de tamaño parecido (882 KB a 924 KB), con
  `data/preparar_libros_parejos.sh`.
- **Corpus de C:** los 7 libros de `data/urls.txt` (Obras completas de Shakespeare, Hamlet, Romeo
  and Juliet, The Merchant of Venice, A Christmas Carol, A Tale of Two Cities, Oliver Twist),
  descargados de `mirrors.xmission.com` (`data/urls_espejo.txt`; ver sección 3.3).

### Qué se mide

`bolsa_mpi` corre en una sola ejecución la versión serial (rank 0) y luego la paralela (todos los
procesos), y mide las dos con `MPI_Wtime()` (p32 de las diapositivas de MPI):

- **`T_serial`** y **`T_paralelo`**: tiempo total (descarga + procesamiento) de cada versión.
- **Speedup total** = `T_serial / T_paralelo`. Es la métrica principal, porque el enunciado dice que
  el programa descarga los libros.
- **Speedup de descarga** y **speedup de procesamiento** por separado, para ver de dónde viene la
  ganancia.
- **Tiempo de unión** (`p_union`): lo que tarda el proceso 0 en juntar, sumar, armar el vocabulario
  y escribir el CSV. Es la parte serial que ningún q acelera.
- **Matrices idénticas:** cada corrida compara la matriz paralela contra la serial de esa misma
  ejecución. Además, el CSV de `bolsa_serial` se comparó contra `CountVectorizer` de sklearn
  (`data/validar_sklearn.py`, mismo patrón de palabra): idénticos, 23,655 palabras.
- **Eficiencia** = speedup / q: qué tanto se aprovecha cada proceso (nota 01, §6).

### Cómo se corrió

```bash
# A (y B con data/urls_parejos.txt)
bash data/preparar_libros_locales.sh        # genera data/urls_locales.txt (una sola vez)
for q in 1 2 3 4 6 8 11; do
  for rep in 1 2 3 4 5; do
    echo "q=$q rep=$rep"; mpirun -np $q ./bolsa_mpi data/urls_locales.txt salida_mpi.csv
  done
done >> experiments/corridas_locales.txt
python3 experiments/analizar_corridas.py    # resume y grafica

# C
bash experiments/correr_red.sh              # data/urls_espejo.txt, q = 1 2 4 8, 3 reps
python3 experiments/analizar_corridas.py experiments/corridas_red.txt \
    experiments/resultados_red.csv experiments/speedup_red.png \
    "Bolsa de palabras: 7 libros de un espejo de Gutenberg"
```

---

## 2. Equipo utilizado

| | Experimentos A y B (máquina de Tamara) | Experimento C (Mac de Tania) |
|---|---|---|
| Equipo | ⚠️ Pendiente: modelo | MacBook Pro (Intel) |
| CPU | ⚠️ Pendiente | Intel Core i9-9880H @ 2.30 GHz |
| Núcleos físicos / lógicos | **11 / 22** (hyperthreading) | **8 / 16** (Hyper-Threading) |
| Caché | ⚠️ Pendiente | L2 de 256 KB por núcleo, L3 de 16 MB |
| RAM | ⚠️ Pendiente | 16 GB |
| Sistema operativo | ⚠️ Pendiente | macOS 26.6.2 (25G83) |
| Compilador y MPI | ⚠️ Pendiente | Apple clang 21.0.0 vía `mpic++`; Open MPI 5.0.11 (Homebrew) |
| Red | No aplica (archivos locales) | Wi-Fi doméstico (velocidad no medida) |

Open MPI cuenta **núcleos físicos** como lugares disponibles y rechaza `-np` mayor sin
`--oversubscribe` (nota 04, §3). Por eso el máximo fue q = 11 en la máquina de Tamara y q = 8 en la
de Tania.

---

## 3. Resultados

### 3.1 Experimento A: 6 libros locales con uno dominante

| q | T_serial (s) | T_paralelo (s) | Speedup total (media) | mín – máx | Speedup procesamiento | Unión (s) | Eficiencia |
|--|-----|-----|------|----------|-------|-----|-----|
| 1 | 0.303 | 0.295 | 1.05 | 0.88 – 1.23 | 0.99 | 0.048 | 1.05 |
| 2 | 0.276 | 0.174 | **1.60** | 1.44 – 1.99 | 1.58 | 0.053 | 0.80 |
| 3 | 0.255 | 0.125 | **2.07** | 1.83 – 2.23 | 2.11 | 0.046 | 0.69 |
| 4 | 0.236 | 0.111 | **2.14** | 1.95 – 2.34 | 2.19 | 0.045 | 0.53 |
| 6 | 0.268 | 0.115 | **2.33** | 2.19 – 2.60 | 2.46 | 0.054 | 0.39 |
| 8 | 0.282 | 0.112 | **2.55** | 2.32 – 3.29 | 2.64 | 0.061 | 0.32 |
| 11 | 0.297 | 0.117 | **2.56** | 2.27 – 2.85 | 2.67 | 0.065 | 0.23 |

![Experimento A: speedup contra número de procesos](../experiments/speedup_locales.png)

El speedup sube rápido de q = 1 a q = 3, sigue subiendo más despacio y se aplana entre q = 8 y
q = 11. Con q = 1 da ~1.0x: el camino paralelo hace lo mismo que el serial más el costo de cortar
y empaquetar, y en esta máquina ese costo quedó dentro del ruido.

### 3.2 Experimento B: 6 libros locales parejos (sin libro dominante)

| q | Speedup total (media) | mín – máx | Unión (s) |
|---|---|---|---|
| 1 | 1.00 | 0.93 – 1.08 | 0.061 |
| 2 | **1.63** | 1.54 – 1.73 | 0.057 |
| 3 | **1.85** | 1.51 – 2.11 | 0.061 |
| 4 | **2.16** | 1.98 – 2.38 | 0.061 |
| 6 | **2.48** | 1.96 – 2.75 | 0.068 |
| 8 | **2.59** | 2.40 – 2.98 | 0.067 |
| 11 | **2.24** | 2.08 – 2.42 | 0.075 |

![Experimento B: libros parejos](../experiments/speedup_parejo.png)

El comportamiento es casi igual al de A. Esto es lo esperado: como el conteo se reparte por
**trozos** y no por libro, al programa no le importa cómo esté repartido el texto entre libros.
Detalle en [`robustez-sin-libro-dominante.md`](robustez-sin-libro-dominante.md).

### 3.3 Experimento C: descarga real desde un espejo de Project Gutenberg

`www.gutenberg.org` respondió 503 ("Temporarily Down for Maintenance") del 24 al 29 de noviembre
de 2026. Los mismos 7 libros se descargaron de un **espejo** de Project Gutenberg
(`mirrors.xmission.com`, [`data/urls_espejo.txt`](../data/urls_espejo.txt)). El programa no
cambia: recibe otro listado de URLs y descarga con `curl` igual que con `gutenberg.org`.

- **Verificación de los libros:** se leyó el inicio de cada archivo del espejo; los 7 números
  corresponden a los títulos esperados.
- **Respaldo:** [`data/urls_espejo_pglaf.txt`](../data/urls_espejo_pglaf.txt) (servidor de la
  fundación de Project Gutenberg). Ese día bajaba a ~13 KB/s: `pg100` no alcanzó a descargarse en
  los 120 s de `--max-time` y el programa terminó los 4 procesos con `MPI_Abort`, como se diseñó
  (sección 4 de `descripcion-codigo.md`).
- **Diferencia con los libros locales:** los archivos del espejo (`<n>-0.txt`) empiezan
  directamente en `*** START OF THE PROJECT GUTENBERG EBOOK ...`, sin el encabezado largo de
  `pg<n>.txt`. Por eso el vocabulario no es idéntico al de `temas/pg100.txt`. Con los 7 libros la
  matriz es de **7 x 30,236**.

| q | T_serial (s) | T_paralelo (s) | Speedup total (media) | mín – máx | Speedup descarga | Speedup procesamiento | Unión (s) | Eficiencia |
|--|-----|-----|------|----------|------|-------|-----|-----|
| 1 | 3.56 | 3.62 | 0.98 | 0.97 – 1.00 | 0.99 | 0.88 | 0.079 | 0.98 |
| 2 | 3.55 | 2.24 | **1.58** | 1.57 – 1.60 | 1.62 | 1.29 | 0.084 | 0.79 |
| 4 | 3.55 | 1.32 | **2.69** | 2.63 – 2.72 | 2.83 | 1.76 | 0.093 | 0.67 |
| 8 | 3.63 | 0.94 | **3.87** | 3.61 – 4.12 | 4.42 | 1.73 | 0.126 | 0.48 |

![Experimento C: speedup con descarga real](../experiments/speedup_red.png)

---

## 4. Interpretación y análisis

### 4.1 Por qué el procesamiento se aplana: Amdahl

La ley de Amdahl (nota 01, p93–p95) dice que si una fracción `1 - f` del programa es serial, el
speedup con N procesos es `1 / ((1 - f) + f / N)` y nunca pasa de `1 / (1 - f)`.

En este programa la parte serial es la **unión en el proceso 0**: juntar, sumar, armar el
vocabulario y escribir el CSV. En el experimento A tarda ~0.05 s y el procesamiento serial completo
~0.26 s, así que la parte serial es `1 - f` ≈ 0.2. Con esa estimación:

| q | Amdahl con 1 - f = 0.2 | Speedup de procesamiento medido (A) |
|---|---|---|
| 2 | 1.67 | 1.58 |
| 4 | 2.50 | 2.19 |
| 8 | 3.33 | 2.64 |
| 11 | 3.67 | 2.67 |
| ∞ | **5.0** | — |

- Lo medido sigue la forma de Amdahl: sube rápido al principio y se aplana.
- La diferencia crece con q. Es lo que la p94 llama "Amdahl, pero…": la parte paralela tampoco es
  perfecta. Aquí se pierde tiempo en cortar y empaquetar los trozos, en los mensajes
  (`MPI_Alltoallv`, `MPI_Gatherv`) y en las barreras. Además, la unión **crece un poco** con q (de
  0.045 a 0.065 s), porque el proceso 0 suma más conteos parciales.
- Con q = 11 casi no se gana sobre q = 8: hay poco texto (5.4 MB) para repartir entre tantos
  procesos. Es la **granularidad** de la nota 01: con trozos de trabajo chicos, la comunicación pesa
  más. Lo mismo pasaba con los rangos chicos del ejercicio de primos (p38).

### 4.2 Por qué con red el speedup total es mayor

En el experimento C la descarga es ~90% del tiempo serial (3.3 de 3.6 s) y **sí** se reparte: q
procesos descargan libros distintos al mismo tiempo. Por eso el speedup total (3.87x con q = 8) es
mayor que en A y B.

Aun así, el speedup de descarga queda debajo de q por **desbalance de carga** (nota 01, p94; nota
02, p40–p44): el reparto es por libro (`i mod q`) y `pg100` pesa 5.4 de ~9 MB. Con q = 8 cada
proceso descarga a lo más un libro, y el tiempo de la fase lo marca quien descarga `pg100`.

El speedup de procesamiento en C (~1.7x) es menor que en A porque el vocabulario es más grande
(30,236 palabras contra 23,655) y la unión serial tarda más (0.09 – 0.13 s). Además, C corrió en la
Mac de Tania, que tiene menos núcleos.

### 4.3 Eficiencia

La eficiencia baja conforme sube q: de 0.80 (q = 2) a 0.23 (q = 11) en A, y de 0.79 a 0.48 en C.
Es la consecuencia directa de 4.1: la parte serial se reparte entre más procesos pero no se
acelera. Para este tamaño de problema, **q = 4 es un buen punto de equilibrio**: con red da 2.69x
con eficiencia 0.67.

### 4.4 Sesgos y limitaciones

- **Orden fijo.** La serial siempre corre primero, así que la paralela podría encontrar los
  archivos ya en la caché del disco o del servidor espejo. No se midió. El tiempo de descarga serial
  fue muy estable entre corridas (3.22 – 3.36 s), lo que sugiere que el efecto es chico.
- **Pocas repeticiones con red** (3 por q) y una sola conexión. La velocidad de la red cambia con
  la hora y el servidor; los tiempos absolutos de C no son reproducibles exactamente, pero el
  speedup fue estable (mín – máx dentro de ±0.3x).
- **Dos máquinas.** A y B se corrieron en la máquina de Tamara y C en la de Tania; no se comparan
  tiempos absolutos entre ellas, solo speedups.

### 4.5 Conclusiones

1. El programa cumple el requisito de **speedup > 1.2x** con q ≥ 2 en las 82 corridas de los tres
   experimentos (peor caso: 1.44x).
2. El resultado es **correcto**: 82 de 82 matrices paralelas idénticas a la serial, y la serial
   idéntica a sklearn.
3. Repartir el conteo por **trozos** y no por libro hace que el speedup no dependa del tamaño de los
   libros (A y B dan casi lo mismo).
4. El límite es la **unión serial** en el proceso 0 (Amdahl, techo de ~5x para el procesamiento).
   La mejora natural es repartir también la unión (ver "Mejoras posibles" en
   `descripcion-codigo.md`).

---

## 5. Uso responsable y ético de IA Generativa

Seguimos los mismos principios que en el Proyecto Apertura (lineamientos de IEEE y Elsevier):

- **Transparencia:** declarar qué herramienta se usó y para qué.
- **Responsabilidad de las autoras:** la IA no es autora. Las autoras responden por todo el
  contenido y lo revisaron.
- **Verificación:** no aceptar sin comprobar lo que produce la herramienta: el código se prueba y
  las afirmaciones se contrastan con las fuentes.

**Herramienta usada:** Claude (Anthropic), a través de Claude Code, en este repositorio.

| Parte del proyecto | Uso |
|---|---|
| Código (`src/`) | ⚠️ Pendiente: completar qué partes escribieron ustedes y en cuáles hubo apoyo de la IA |
| Scripts de experimentos (`experiments/`, `data/*.sh`) | Automatizar las corridas, los resúmenes y las gráficas |
| Pruebas con espejos | Encontrar y verificar las rutas de los 7 libros en los espejos de Gutenberg |
| Documentación (`docs/*.md`) | Borradores de la descripción del código y de este análisis, que después revisamos y corregimos |

**Cómo verificamos el resultado:**

- **La matriz no se da por buena:** la serial se comparó contra sklearn y la paralela contra la
  serial en **cada** corrida (82 de 82 idénticas).
- **Los números de este documento vienen de corridas reales** (archivos `experiments/corridas_*.txt`).
- **Cada decisión de diseño cita la diapositiva o la nota** de donde viene; las funciones de MPI que
  no vienen en las diapositivas (`MPI_Alltoallv`, `MPI_Gatherv`, `MPI_Barrier`, `MPI_Abort`) están
  marcadas y explicadas en `descripcion-codigo.md`.
- **Entender al 100% el código:** ⚠️ Pendiente: confirmar que ambas practicaron explicar línea por
  línea con las preguntas de defensa de `descripcion-codigo.md`.

> ⚠️ Pendiente: revisar esta sección en equipo y ajustarla a cómo usaron la herramienta en
> realidad. Es una declaración personal y la tienen que firmar ustedes.
