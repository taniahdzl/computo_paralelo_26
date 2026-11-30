# Descripción del código y estrategia de paralelización

Proyecto Clausura: Bolsa de palabras con MPI. Equipo: Tania Hernandez y Tamara Schnaas.
Cómputo Paralelo y en la Nube, ITAM. Entrega: 1 de diciembre de 2026.

Dado un listado de k libros de Project Gutenberg (URLs o rutas locales), el programa construye la
**matriz de bolsa de palabras**: una fila por libro, una columna por palabra del vocabulario (la
unión de las palabras de todos los libros, en orden alfabético), y en cada celda cuántas veces
aparece esa palabra en ese libro. La escribe en un CSV: primera fila el vocabulario, luego una fila
por libro (igual que el DataFrame de la libreta de Colab del enunciado, p2 y p5 del PDF del
proyecto).

| Archivo | Qué es |
|---|---|
| [`src/comun/bolsa_comun.h`](../src/comun/bolsa_comun.h) | Funciones que comparten las dos versiones: leer el listado, descargar, limpiar y contar, vocabulario, CSV |
| [`src/serial/bolsa_serial.cpp`](../src/serial/bolsa_serial.cpp) | Versión serial: descarga y cuenta los k libros uno por uno |
| [`src/mpi/bolsa_mpi.cpp`](../src/mpi/bolsa_mpi.cpp) | Versión MPI: en una sola corrida ejecuta la serial (mide `T_serial`), luego la paralela con q procesos (mide `T_paralelo`), compara las dos matrices e imprime el speedup |

**Idea central.** Las dos versiones usan **las mismas funciones** de `bolsa_comun.h` para leer,
limpiar, contar y escribir. La única diferencia entre "serial" y "paralelo" es **cómo se reparte el
trabajo** entre procesos. Por eso las matrices deben salir idénticas y el speedup es una
comparación justa.

**Validación.**

- `bolsa_serial` y `bolsa_mpi` dan la misma matriz que `CountVectorizer` de sklearn
  (`data/validar_sklearn.py`, con el mismo patrón de palabra): 6 libros locales, 23,655 palabras.
- `bolsa_mpi` compara su matriz paralela contra la serial **en cada corrida**: 35 de 35 corridas
  locales, 35 de 35 con libros parejos y 12 de 12 con descarga real dieron matrices idénticas
  (ver [`evaluacion-experimental.md`](evaluacion-experimental.md)).

### Cómo se compila y se corre

```bash
# Mac: brew install open-mpi    |    Ubuntu/WSL: sudo apt install openmpi-bin libopenmpi-dev
cd proyectos/bolsa-palabras
g++ -O2 -std=c++17 src/serial/bolsa_serial.cpp -o bolsa_serial
mpic++ -O2 -std=c++17 src/mpi/bolsa_mpi.cpp -o bolsa_mpi

./bolsa_serial data/urls_espejo.txt salida_serial.csv
mpirun -np 4 ./bolsa_mpi data/urls_espejo.txt salida_mpi.csv   # también escribe salida_mpi.csv.serial.csv
```

- `mpic++` es un envoltorio del compilador de C++ que agrega solo las rutas de `mpi.h` y de la
  librería de MPI (nota 04, §3; p11 para el equivalente en Windows).
- La entrada "número de procesos" del enunciado (p3 del PDF del proyecto) es el `-np` de `mpirun`.
- Con más procesos que núcleos físicos, Open MPI pide `--oversubscribe` (nota 04, §3).

| Listado | Para qué |
|---|---|
| `data/urls.txt` | URLs de `gutenberg.org`. Del 24 al 29 de noviembre respondía 503 por mantenimiento |
| `data/urls_espejo.txt` | Los mismos 7 libros desde un espejo de Gutenberg (el que se usó para las corridas con red) |
| `data/urls_locales.txt` | 6 "libros" locales, cortados de `temas/pg100.txt` con `data/preparar_libros_locales.sh` (sin red) |

---

## 1. Funciones comunes: `src/comun/bolsa_comun.h`

### Idea en una frase
Todo lo que **no** es paralelismo (leer, descargar, contar, escribir) vive aquí, para que serial y
MPI hagan exactamente lo mismo con cada libro.

### Recorrido del código, función por función

| Líneas | Función | Qué hace y por qué |
|---|---|---|
| `bolsa_comun.h:32` | `terminarPorError` | Puntero a la función que se llama ante un error. Por defecto es `exit()`; la versión MPI lo cambia por `MPI_Abort` (sección 4) |
| `bolsa_comun.h:35-54` | `leerUrls` | Lee el listado: una URL por línea, quita espacios, ignora líneas vacías y las que empiezan con `#` (así los listados pueden llevar comentarios) |
| `bolsa_comun.h:57-67` | `leerArchivo` | Lee un archivo completo a un `string`, en modo binario (no transforma los bytes) |
| `bolsa_comun.h:74-108` | `obtenerTexto` | Devuelve el texto del libro (ver "Descarga" abajo) |
| `bolsa_comun.h:115-127` | `contarPalabrasEn` | Cuenta las palabras de `texto[0..n)` y las **suma** a un `map` que ya puede tener conteos |
| `bolsa_comun.h:130-134` | `contarPalabras` | Atajo: cuenta un libro completo en un `map` nuevo |
| `bolsa_comun.h:138-143` | `construirVocabulario` | Une las palabras de todos los libros en un `set<string>`, que queda **ordenado alfabéticamente**, como las columnas de la libreta |
| `bolsa_comun.h:146-167` | `escribirCsv` | Escribe el encabezado (vocabulario) y una fila por libro; si un libro no tiene la palabra, escribe 0 |

### Regla de limpieza: qué es una palabra

Se pasa todo a minúsculas y una palabra es una secuencia de **2 o más caracteres `a-z` o `0-9`
(solo ASCII)**. Cualquier otro byte (espacios, signos, `_`, letras con acento) cierra la palabra
(`bolsa_comun.h:123`).

| Decisión | Por qué |
|---|---|
| Mínimo 2 caracteres, minúsculas | Es lo que hace `CountVectorizer` con sus valores por defecto, que es lo que usa la libreta del enunciado |
| Solo ASCII; `_` separa | sklearn por defecto también acepta `_` y acentos, pero Gutenberg escribe las cursivas como `_así_`. Con la regla ASCII, `validar_sklearn.py` usa `token_pattern=r"[a-z0-9]{2,}"` y las matrices coinciden exactamente |
| No se quitan palabras vacías (*stopwords*) | El enunciado no las menciona |
| Se cuentan el encabezado y el pie de Gutenberg | En la libreta aparecen `project`, `gutenberg` y `ebook` como columnas |

Se usa `map<string,int>`, como el ejemplo de diccionarios de la p7 del PDF del proyecto
(`insert`, `[]`, `count`, recorrido con iterador).

**Propiedad clave para el paralelismo.** `contarPalabrasEn` **no reinicia** el `map`: suma sobre lo
que ya tiene. Si un texto se corta en un byte que no es `a-z`/`0-9` (nunca a la mitad de una
palabra), contar cada pedazo y sumar da **exactamente** lo mismo que contar el texto completo. Esto
es lo que hace correcto el reparto por trozos de la versión MPI (sección 3, fase 2b).

### Descarga: `obtenerTexto` (`bolsa_comun.h:74-108`)

1. **Si la fuente no trae esquema** (`http://` o `https://`) y es un archivo local que existe, lo
   lee directo. Así se puede probar y medir sin red (`data/urls_locales.txt`). Si no existe, se le
   antepone `https://` (acepta `gutenberg.org/...` sin esquema).
2. **Valida la URL** (`bolsa_comun.h:83-91`). Solo acepta letras, dígitos y `: / . - _ ~ % ? = &`.
   La URL se pasa a un shell con `std::system`, y cualquier otro carácter (`;`, espacios, comillas)
   permitiría inyectar comandos.
3. **Descarga con `curl`** a un archivo temporal `libro_<indice>.txt`, lo lee y lo borra.
   - `-sSL --fail`: sigue redirecciones y falla con código distinto de 0 ante un 404 o 503, en vez
     de guardar la página de error como si fuera el libro.
   - `--max-time 120`: no se queda colgado para siempre.
   - **Sin reintentos a propósito.** Gutenberg bloquea temporalmente (503 con `Retry-After`) a quien
     le hace muchas peticiones automáticas, e insistir alarga el bloqueo.
   - El temporal se nombra con el **índice global** del libro (su posición en el listado), no con
     un contador de cada proceso. Si cada proceso numerara sus descargas desde 0, dos procesos
     escribirían al mismo tiempo `libro_0.txt` y se pisarían el archivo.

Usar `curl` con `std::system` en vez de una librería (libcurl) evita una dependencia más al
compilar: basta `mpic++` y el `curl` que ya trae el sistema.

---

## 2. Versión serial: `src/serial/bolsa_serial.cpp`

### Idea en una frase
Descarga los k libros uno por uno, cuenta cada uno con un `map`, arma el vocabulario y escribe el
CSV. Es la línea base contra la que se mide el speedup.

### Recorrido del código, bloque por bloque

| Líneas | Qué hace |
|---|---|
| `bolsa_serial.cpp:15-23` | Revisa los argumentos (`<urls.txt> <salida.csv>`) y lee el listado |
| `bolsa_serial.cpp:27-29` | **Descarga** los k libros, en orden |
| `bolsa_serial.cpp:31-35` | **Procesamiento:** cuenta cada libro, arma el vocabulario y escribe el CSV |
| `bolsa_serial.cpp:27, 31, 36` | Cronómetro con `chrono::steady_clock` (p33 de MPI usa `high_resolution_clock`; `steady_clock` es el reloj que nunca retrocede, ver sección 5) |
| `bolsa_serial.cpp:38-42` | Imprime el vocabulario y los tiempos de descarga, procesamiento y total |

### Costo
Medido en la Mac de Tania (6 libros locales, 5.4 MB, 23,655 palabras distintas):

| Fase | Tiempo |
|---|---|
| Leer los archivos | ~0.025 s |
| **Contar (`map`)** | **~0.155 s** (~70% del total) |
| Vocabulario | ~0.011 s |
| Escribir el CSV | ~0.025 s |

Contar es O(n log V): cada palabra del texto (n) hace una búsqueda en un árbol de V palabras. Es la
parte que vale la pena paralelizar. Con descarga real, la red domina: ~3.3 de ~3.6 s
(`evaluacion-experimental.md`, sección 3).

---

## 3. Versión MPI: `src/mpi/bolsa_mpi.cpp`

### Idea en una frase
Cada proceso descarga **sus** libros, los corta en trozos de 256 KB y los reparte **por turnos**
entre todos los procesos para contarlos; al final, el proceso 0 junta y suma los conteos y escribe
el CSV.

### Estructura de la corrida

```
mpirun -np q ./bolsa_mpi urls.txt salida.csv

1) SERIAL (solo rank 0)        descarga + conteo + CSV -> salida.csv.serial.csv   => T_serial
   ---------------- MPI_Barrier: todos empiezan juntos ----------------
2) PARALELO (todos)
   2a  descarga: libro i al proceso i mod q
   ---------------- MPI_Barrier ----------------
   2b  cortar en trozos -> MPI_Alltoall (tamaños) + MPI_Alltoallv (trozos)
   2c  cada proceso cuenta los trozos que recibió
   ---------------- MPI_Barrier ----------------
   2d  MPI_Gather (tamaños) + MPI_Gatherv (conteos empaquetados) al rank 0
   2e  rank 0: suma, vocabulario, CSV -> salida.csv
   ---------------- MPI_Barrier ----------------                      => T_paralelo
3) RESULTADOS (rank 0)         ¿matrices idénticas?, tiempos y speedup
```

Es el modelo **SPMD** (nota 04, §2): todos los procesos corren el mismo programa y cada uno decide
qué hacer según su `rank`. Sigue la estructura de la p16: `MPI_Init`, trabajo con paso de
mensajes, `MPI_Finalize`.

### Recorrido del código, bloque por bloque

**Empaquetado (`bolsa_mpi.cpp:34-72`).** MPI manda arreglos de tipos básicos (`MPI_INT`,
`MPI_CHAR`…, p21), no sabe mandar un `map<string,int>`. Por eso se **aplana a bytes**:

- `agregarInt` (`:39-41`) agrega los 4 bytes de un `int` a un buffer.
- `empaquetarLibro` (`:43-51`) escribe `[int índice][int n_palabras]` y luego, por cada palabra,
  la palabra terminada en `'\0'` y su conteo.
- `desempaquetar` (`:54-72`) recorre el buffer y **suma** (`+=`, `:69`) cada conteo en
  `conteos[índice]`. Suma porque un mismo libro llega partido desde varios procesos.

**Arranque (`:77-101`).**

- `MPI_Init`, `MPI_Comm_rank` y `MPI_Comm_size` (p17): quién soy (`rank`) y cuántos somos (`q`).
- `:86-89`: cambia `terminarPorError` por `MPI_Abort` (sección 4).
- `:99-101`: **todos** leen el listado de URLs. Es chico y todos los procesos corren en la misma
  máquina, así que no hace falta mandarlo con `MPI_Bcast`. En un clúster sin disco compartido sí
  haría falta.

**1) Serial dentro de la corrida MPI (`:103-118`).** Solo el rank 0 ejecuta exactamente lo mismo
que `bolsa_serial.cpp` y lo cronometra con `MPI_Wtime` (p32). Así `T_serial` y `T_paralelo` se
miden en la misma máquina y la misma ejecución, y el programa puede imprimir el speedup (requisito
de la p4 del PDF del proyecto). Mientras tanto, los demás procesos esperan en la barrera de `:121`.

**2a) Descarga (`:124-132`).** El proceso `r` descarga los libros `i = r, r+q, r+2q, …`. Es el
mismo **reparto cíclico** del ejercicio de primos (p36). Funciona para cualquier k y q: si q > k,
algunos procesos no descargan nada (pero sí cuentan en 2b).

**2b) Trozos y `MPI_Alltoallv` (`:134-172`).**

- `:137` `turno = rank`: cada dueño empieza a repartir en un destino distinto. Si todos empezaran en
  0, el proceso 0 recibiría el primer trozo de todos.
- `:142-144`: el trozo mide `TROZO` (256 KB, `:75`). El corte se **alarga** hasta el primer byte que
  no sea `a-z/A-Z/0-9`, para no partir una palabra.
- `:145-149`: el trozo va al buffer del destino `turno % q`, con formato
  `[int libro][int largo][bytes]`.
- `:155-157`: `MPI_Alltoall` intercambia **cuántos bytes** le manda cada proceso a cada otro. Así
  cada uno sabe cuánto va a recibir antes de recibirlo.
- `:158-166`: calcula los **desplazamientos** (dónde empieza el pedazo de cada proceso) y pega los q
  buffers en uno solo (`envio`).
- `:169-171`: `MPI_Alltoallv` reparte los trozos. Cada proceso manda un pedazo distinto a cada otro
  y recibe uno de cada otro.

**2c) Conteo (`:174-188`).** Cada proceso recorre los trozos que recibió y los cuenta con
`contarPalabrasEn` en `mios[libro]` (un `map<int, map<string,int>>`: conteos por libro). Luego
empaqueta sus conteos parciales (`:185-186`).

**2d) Unión (`:190-205`).** `MPI_Gather` (p27) junta en el rank 0 el **tamaño** del buffer de cada
proceso. El rank 0 calcula los desplazamientos y reserva espacio. `MPI_Gatherv` junta los buffers,
que miden distinto en cada proceso.

**2e) Matriz y CSV (`:206-215`).** El rank 0 desempaqueta y suma (`:210`), arma el vocabulario y
escribe el CSV. La barrera de `:214` hace que el tiempo termine cuando el CSV ya está escrito.

**3) Resultados (`:217-237`).** El rank 0 compara `conteos_serial == conteos_par` (`:222`): dos
`vector<map<string,int>>` son iguales si tienen las mismas palabras con los mismos conteos en cada
libro. Imprime la tabla de tiempos por fase y el speedup total.

### Decisiones de paralelización y su justificación

| Decisión | Alternativa descartada | Por qué | Fuente |
|---|---|---|---|
| **MPI** (procesos, memoria distribuida) | Hilos (OpenMP) | Lo pide el enunciado. Cada proceso tiene su memoria y se comunica con mensajes | p3–p4; nota 04, §2 |
| Descarga con reparto cíclico `i mod q` | Que el rank 0 descargue todo y lo reparta | Así las descargas ocurren **al mismo tiempo**; si el 0 descargara todo, la red seguiría siendo serial | p36 (reparto cíclico) |
| **Contar por trozos**, no por libro | Un libro entero por proceso | Los libros pesan muy distinto (`pg100` = 5.4 de ~9 MB). Por libro, quien recibe `pg100` tardaría casi lo mismo que la serial. Por trozos de igual tamaño, cada proceso cuenta lo mismo | Desequilibrio de carga: nota 01 (p94), nota 02 (p40–p44) |
| Trozos repartidos por turnos (estático) | Maestro-trabajador dinámico | Los trozos miden lo mismo, así que cuestan parecido; un reparto estático no necesita mensajes extra para pedir trabajo | Nota 02: `static` cuando el trabajo es parejo |
| `TROZO = 256 KB` | 16 KB – 512 KB | Probado: sin diferencia apreciable en el speedup. Más chico = más mensajes; más grande = un trozo puede desbalancear | Medido (Tamara) |
| `MPI_Alltoallv` para repartir trozos | Un `MPI_Send`/`MPI_Recv` por trozo | Una sola llamada colectiva hace el intercambio de todos con todos; con `Send`/`Recv` habría que ordenar los envíos para no caer en deadlock | **No viene en las diapositivas**: generaliza `Scatter` (p27) a que todos reparten a todos, con tamaños variables (`v`) |
| `MPI_Gather` + `MPI_Gatherv` para juntar | `MPI_Reduce` con `MPI_SUM` | `Reduce` (p28–p29) suma arreglos de números del mismo tamaño y en la misma posición; aquí cada proceso tiene palabras distintas. Hay que juntar los pares palabra-conteo y sumarlos por palabra | `Gather` p27; `Gatherv` (tamaños variables) **no viene en las diapositivas** |
| Unión en el rank 0 | Repartir también la unión | Hay que escribir **un solo** CSV. Es la parte serial (Amdahl) y se mide aparte (`p_union`) | Nota 01, Amdahl (p93–p95) |
| `MPI_CHAR` para los bytes | `MPI_BYTE` | Los buffers son `string` (arreglos de `char`); los dos sirven para mandar bytes | p21 |
| `MPI_Barrier` entre fases | Sin barreras | Para medir cada fase por separado (descarga, conteo, unión). Cuestan poco frente a las fases (ver sección 5) | **No viene en las diapositivas**; sincronización: nota 01 |
| `MPI_Abort` ante errores | `exit()` | Un `exit()` de un solo proceso deja a los demás esperando en la siguiente colectiva | **No viene en las diapositivas** (sección 4) |

### Por qué es correcto

**No hay condiciones de carrera en memoria.** En MPI cada proceso tiene **su propia memoria**
(p3–p4): `mios`, `para`, `buffer`, `recibo_trozos` son copias distintas en cada proceso. Ningún
proceso puede escribir en la memoria de otro; los datos solo pasan por mensajes.

**Los únicos recursos compartidos son archivos en disco:**

| Archivo | Quién lo escribe | Por qué no hay choque |
|---|---|---|
| `libro_<i>.txt` (temporal) | Solo el dueño del libro `i` | El nombre usa el índice global `i`, que es único. La serial (rank 0) borra sus temporales antes de la barrera de `:121`, así que no choca con la paralela |
| `salida.csv.serial.csv` | Solo el rank 0, en la fase serial | Un solo escritor |
| `salida.csv` | Solo el rank 0, en 2e | Un solo escritor |

**No hay deadlock.** El programa no usa `Send`/`Recv`: solo colectivas, y **todos** los procesos
llaman las mismas 8 colectivas en el mismo orden y sin condiciones (`Barrier :121`,
`Barrier :131`, `Alltoall :157`, `Alltoallv :169`, `Barrier :187`, `Gather :193`, `Gatherv :203`,
`Barrier :214`). Un proceso sin libros también las llama, con 0 bytes. La nota 04 (§8) lo dice:
si un proceso no llama una colectiva, los demás se quedan esperando.

**El resultado no depende del orden.** Cada palabra de cada libro cae en exactamente un trozo,
cada trozo se cuenta exactamente una vez, y la suma de enteros no depende del orden. El `set` del
vocabulario lo ordena alfabéticamente sin importar quién mandó cada palabra.

**Validado** en cada corrida (`:222`): 82 de 82 corridas con matrices idénticas (sección
"Validación" al inicio).

### Costo y rendimiento

Lo que limita el speedup, de mayor a menor (medido; ver `evaluacion-experimental.md`):

1. **La unión serial en el rank 0 (Amdahl).** Con los libros locales tarda ~0.05 – 0.06 s, sin
   importar q, contra ~0.20 – 0.26 s del procesamiento serial completo. La fracción serial es de
   ~20% (máquina de Tamara) a ~30% (Mac de Tania), así que el speedup del procesamiento no puede
   pasar de **3.3x a 5x** según la máquina (1 / 0.3 y 1 / 0.2). En la máquina de Tamara, con q = 8
   Amdahl predice 3.3x y se midió 2.6x; en la Mac de Tania predice 2.6x y se midió ~1.9x. La
   diferencia es el costo del paralelismo que Amdahl no cuenta (p94): cortar y empaquetar trozos y
   los mensajes. Además, la unión paralela hace **más** trabajo que la serial equivalente (0.06 s
   contra 0.036 s de vocabulario + CSV en la Mac de Tania), porque antes tiene que sumar q conteos
   parciales. Detalle en `evaluacion-experimental.md`, sección 4.1.
2. **El costo fijo del paralelismo.** En la Mac de Tania, con q = 1 el camino paralelo tarda
   ~0.25 s contra ~0.18 s de la serial (+35%). Es el precio de cortar, empaquetar y desempaquetar. Es la misma idea de la
   granularidad (nota 01): con 5.4 MB de texto el trabajo es poco y estos costos pesan.
3. **Con red, el desbalance de la descarga.** El reparto es por libro y `pg100` pesa 5.4 de ~9 MB:
   el proceso que lo descarga marca el tiempo de la fase.

Aun así, con descarga real el speedup total es **1.58x (q = 2), 2.69x (q = 4) y 3.87x (q = 8)**,
porque la descarga, que es ~90% del tiempo, sí se reparte.

### Mejoras posibles (no implementadas)

| Mejora | Qué ganaría | Por qué no se hizo |
|---|---|---|
| **Unión repartida:** cada proceso se queda con un rango alfabético del vocabulario, recibe por `MPI_Alltoallv` los conteos de esas palabras y escribe su pedazo de cada fila | Quita la mayor parte de la parte serial (punto 1) | El speedup ya supera por mucho el 1.2x exigido; agrega complejidad en la última semana |
| Descargar `pg100` por pedazos con peticiones HTTP de rango (`curl -r`) entre varios procesos | Balancea la descarga (punto 3) | El espejo sí acepta rangos (responde 206), pero no se probó con `gutenberg.org` (en mantenimiento) |
| Traslapar descarga y conteo con `MPI_Isend`/`MPI_Irecv` (p22–p24) | Empezar a contar antes de que termine la última descarga | Más complejo; la barrera de `:131` sirve para medir las fases por separado |
| `unordered_map` en vez de `map` para contar | Contar es ~2.2x más rápido (medido: 0.069 s contra 0.155 s) | Haría más rápida **también** la serial, así que la unión pesaría más en proporción y el speedup **bajaría** |

---

## 4. Manejo de errores: `MPI_Abort`, no `exit()`

`bolsa_comun.h` lo comparten un programa de un solo proceso (serial) y uno de q procesos (MPI). Si
en MPI un solo proceso termina con `exit()` (por ejemplo, porque falló su descarga), los demás se
quedan esperando en la siguiente colectiva.

Por eso los 5 puntos de error del header llaman a `terminarPorError` (`bolsa_comun.h:32`), que por
defecto es `exit()`. Al principio de `main()`, la versión MPI lo reasigna (`bolsa_mpi.cpp:86-89`):

```cpp
terminarPorError = [](int codigo) {
    MPI_Abort(MPI_COMM_WORLD, codigo);
    exit(codigo);  // por si MPI_Abort regresa en esta implementacion de MPI
};
```

`MPI_Abort(MPI_COMM_WORLD, codigo)` termina **todos** los procesos del comunicador, no solo el que
detectó el error. Se probó dos veces:

- Con un listado de URLs inexistente y `-np 4`: el job terminó con código 1, sin procesos colgados.
- Con una descarga real que se agotó (espejo de PGLAF a ~13 KB/s, `curl` se rindió a los 120 s):
  Open MPI reportó `MPI_ABORT was invoked on rank 0` y cerró los 4 procesos.

---

## 5. Cómo se mide el tiempo

- **Serial** (`bolsa_serial.cpp`): `chrono::steady_clock`, como sugiere la p33 (que usa
  `high_resolution_clock`). `steady_clock` nunca retrocede aunque cambie la hora del sistema.
- **MPI** (`bolsa_mpi.cpp`): `MPI_Wtime()`, como sugiere la p32. Las barreras (`:121`, `:131`,
  `:187`, `:214`) hacen que cada medición empiece cuando todos llegaron y termine cuando el último
  acabó. Sin ellas, el rank 0 mediría solo **su** parte.
- **Speedup reportado** = `T_serial / T_paralelo` con el tiempo **total** (descarga +
  procesamiento), porque el enunciado dice que el programa descarga los libros (p3 del PDF del
  proyecto). También se imprimen por separado el speedup de descarga y el de procesamiento.
- **Posible sesgo:** la serial siempre corre primero. La paralela podría encontrar los archivos ya
  en la caché del disco o del servidor espejo. No se midió; el tiempo de descarga serial fue muy
  estable entre corridas (3.22 – 3.36 s).

---

## 6. Preguntas que nos pueden hacer en la defensa

1. **¿Por qué hay condiciones de carrera en OpenMP y aquí no?** En OpenMP los hilos comparten
   memoria. En MPI cada proceso tiene la suya (p3–p4); los datos solo se mueven con mensajes. Lo
   único compartido son archivos, y cada uno tiene un solo escritor (tabla de "Por qué es correcto").
2. **¿Por qué no repartir un libro entero a cada proceso?** Porque `pg100` pesa más que los demás
   juntos: quien lo recibiera tardaría casi lo mismo que la serial. Es desequilibrio de carga (nota
   01, p94). Por eso se cortan trozos de 256 KB y se reparten por turnos.
3. **¿Cómo sabe que no parte una palabra a la mitad?** El corte se alarga hasta el primer byte que no
   es `a-z/A-Z/0-9` (`bolsa_mpi.cpp:144`). Ese byte separa palabras, así que contar cada trozo y
   sumar da lo mismo que contar el libro entero.
4. **¿Qué hace `MPI_Alltoallv` y por qué no viene en las diapositivas?** Es como un `Scatter` (p27)
   que hacen **todos los procesos a la vez**: cada uno manda un pedazo distinto a cada otro. La `v`
   significa que los pedazos pueden medir distinto. Antes se usa `MPI_Alltoall` para que cada
   proceso sepa cuántos bytes va a recibir.
5. **¿Por qué no `MPI_Reduce` con `MPI_SUM` para juntar los conteos?** `Reduce` suma posición por
   posición arreglos del mismo tamaño (p28). Cada proceso tiene palabras distintas, así que no hay
   un arreglo común; se juntan los pares palabra-conteo con `Gatherv` y el rank 0 los suma por
   palabra.
6. **¿Puede haber deadlock?** No: no hay `Send`/`Recv`. Todos los procesos llaman las mismas 8
   colectivas en el mismo orden, aunque no tengan nada que mandar.
7. **¿Qué pasa si hay más procesos que libros (q > k)?** Algunos no descargan nada, pero sí reciben
   trozos y cuentan. Por eso el conteo escala aunque haya solo 7 libros.
8. **¿Por qué el speedup de procesamiento no pasa de ~2.7x?** Por Amdahl: la unión en el rank 0
   (20–30% del procesamiento serial, según la máquina) no se reparte, y el techo queda entre 3.3x y
   5x. Además está el costo de empaquetar y mandar los trozos (en la Mac de Tania, con q = 1 el
   camino paralelo tarda +35%).
9. **¿Por qué el speedup total con red es mucho mayor?** La descarga es ~90% del tiempo y sí se
   reparte: varios procesos descargan al mismo tiempo. Se queda debajo de q porque `pg100` es la
   mitad de los bytes.
10. **¿Por qué `MPI_Abort` y no `exit()`?** Con `exit()` termina un solo proceso y los demás se
    quedan esperando en la siguiente colectiva. `MPI_Abort` termina todo `MPI_COMM_WORLD`.
11. **¿Por qué el rank 0 corre la serial dentro del programa MPI?** Para medir `T_serial` y
    `T_paralelo` en la misma máquina y la misma ejecución, e imprimir el speedup como pide el
    enunciado.
12. **¿Por qué el archivo temporal usa el índice global?** Si cada proceso numerara desde 0, dos
    procesos escribirían `libro_0.txt` al mismo tiempo.
13. **¿Por qué se valida la URL?** Se pasa a un shell con `std::system`; un `;` en la URL ejecutaría
    otro comando.
14. **¿Cómo mejorarían el programa?** Repartiendo la unión por rangos alfabéticos del vocabulario
    (quita la parte serial de Amdahl) y descargando los libros grandes por pedazos con peticiones de
    rango (tabla de "Mejoras posibles").
