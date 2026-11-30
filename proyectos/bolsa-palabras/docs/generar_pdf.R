# Genera el reporte en PDF a partir de los .md de docs/ (los .md son la fuente; no editar los .Rmd).
# Para cada documento: arma un .Rmd (encabezado YAML como en el Proyecto Apertura + el cuerpo del .md)
# y lo convierte a PDF con rmarkdown y xelatex.
#
# Uso (desde proyectos/bolsa-palabras/docs):   Rscript generar_pdf.R
# Requiere R con el paquete rmarkdown, pandoc y xelatex (MacTeX o TinyTeX).

documentos <- list(
  list(md = "descripcion-codigo.md",
       titulo = "Descripción del código y estrategia de paralelización"),
  list(md = "evaluacion-experimental.md",
       titulo = "Evaluación experimental de desempeño")
)

encabezado <- function(titulo) {
  c("---",
    sprintf('title: "%s"', titulo),
    'subtitle: "Proyecto Clausura: Bolsa de palabras con MPI para el análisis de texto"',
    'author: "Tania Hernandez y Tamara Schnaas"',
    "lang: es",
    'date: "Cómputo Paralelo y en la Nube, ITAM. Entrega: 1 de diciembre de 2026"',
    "output:",
    "  pdf_document:",
    "    latex_engine: xelatex",
    "    toc: true",
    "    toc_depth: 2",
    "    highlight: tango",
    "geometry: margin=2.3cm",
    "fontsize: 11pt",
    "colorlinks: true",
    "header-includes:",
    "  - \\usepackage{fvextra}",
    "  - \\DefineVerbatimEnvironment{Highlighting}{Verbatim}{breaklines,commandchars=\\\\\\{\\}}",
    "  - \\usepackage{float}",
    "  - \\usepackage{xurl}",
    "---", "")
}

# Simbolos que la fuente por defecto de xelatex (Latin Modern) no tiene, solo fuera de bloques de codigo.
reemplazar_simbolos <- function(linea) {
  pares <- c("⚠️" = "**(!)**", "→" = "$\\rightarrow$", "≈" = "$\\approx$", "∞" = "$\\infty$",
             "≥" = "$\\geq$", "≤" = "$\\leq$", "±" = "$\\pm$")
  for (s in names(pares)) linea <- gsub(s, pares[[s]], linea, fixed = TRUE)
  # pandoc no reconoce "$...$" si el "$" de cierre va pegado a un digito ("$\\pm$0.3"): separar.
  gsub("(\\$\\\\[a-z]+\\$)([0-9])", "\\1 \\2", linea)
}

for (d in documentos) {
  lineas <- readLines(d$md, encoding = "UTF-8")
  # Quita el titulo "# ..." y las lineas de equipo/curso de arriba: ya van en el encabezado YAML.
  inicio <- which(grepl("^(\\*\\*Resumen|Dado un listado)", lineas))[1]
  cuerpo <- lineas[inicio:length(lineas)]

  en_codigo <- FALSE
  for (i in seq_along(cuerpo)) {
    if (grepl("^```", cuerpo[i])) { en_codigo <- !en_codigo; next }
    if (en_codigo) next
    cuerpo[i] <- reemplazar_simbolos(cuerpo[i])
    # Graficas a 88% del ancho, como en el Proyecto Apertura.
    cuerpo[i] <- sub("^(!\\[[^]]*\\]\\([^)]*\\.png\\))$", "\\1{width=88%}", cuerpo[i])
  }

  rmd <- sub("\\.md$", ".Rmd", d$md)
  writeLines(c(encabezado(d$titulo), cuerpo), rmd, useBytes = TRUE)
  rmarkdown::render(rmd, quiet = TRUE)
  cat("Listo:", sub("\\.md$", ".pdf", d$md), "\n")
}
