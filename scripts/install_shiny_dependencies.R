# Install only into this project's private library, leaving system R untouched.
args <- commandArgs(trailingOnly = TRUE)
project <- if (length(args)) normalizePath(args[[1]], mustWork = TRUE) else getwd()
library_path <- file.path(project, ".r-library")
dir.create(library_path, recursive = TRUE, showWarnings = FALSE)
.libPaths(c(library_path, .libPaths()))
# Compiling well over a hundred packages from source takes hours and needs a
# complete toolchain. Posit's package manager serves a dated CRAN snapshot and,
# for RHEL-compatible systems, prebuilt binaries. To use it on Rocky/RHEL 8:
#   EXPITOPE_R_REPO=https://packagemanager.posit.co/cran/__linux__/centos8/latest
#   EXPITOPE_R_PKG_TYPE=binary
# Defaults reproduce the previous behaviour, so nothing changes unless set.
repository <- Sys.getenv("EXPITOPE_R_REPO", unset = "https://cloud.r-project.org")
package_type <- Sys.getenv("EXPITOPE_R_PKG_TYPE",
                           unset = if (.Platform$OS.type == "windows") "binary" else "source")
options(repos = c(CRAN = repository), timeout = 600)
# That service returns binaries only when the request identifies the R build;
# with R's default agent it silently falls back to sources.
options(HTTPUserAgent = sprintf("R/%s R (%s)", getRversion(),
                                paste(getRversion(), R.version$platform,
                                      R.version$arch, R.version$os)))
cat("Repository:", repository, "\nPaketart:  ", package_type, "\nBibliothek:", library_path, "\n")
if (package_type == "binary" && .Platform$OS.type != "windows" &&
    !grepl("__linux__", repository, fixed = TRUE))
  warning("Binary packages on Linux need a package-manager repository that carries them; ",
          "EXPITOPE_R_REPO does not look like one.", call. = FALSE)
packages <- c(
  "jsonlite", "writexl", "shiny", "ggplot2", "plotly", "ggbeeswarm", "data.table", "tidyr",
  "magrittr", "dplyr", "stringr", "zip", "shinyBS", "Hmisc", "gdata",
  # online_server/access.R builds workspace keys with openssl::rand_bytes and
  # hashes them with openssl::sha256, so the online deployment cannot start
  # without it. The desktop app does not use it, but installing it is cheap.
  "openssl",
  "shinyWidgets", "colourpicker", "htmlwidgets", "shinyjs", "shinycssloaders",
  "DT", "NGLVieweR", "Rpdb", "ggpubr", "rmarkdown", "pandoc", "BiocManager"
)
missing <- packages[!vapply(packages, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) {
  install.packages(missing, lib = library_path, type = package_type)
}
bioc <- c("Biostrings", "pwalign")
missing_bioc <- bioc[!vapply(bioc, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing_bioc)) {
  if (!requireNamespace("BiocManager", quietly = TRUE)) stop("BiocManager installation failed")
  BiocManager::install(missing_bioc, lib = library_path, ask = FALSE, update = FALSE,
                       type = package_type)
}
required <- c(packages, bioc)
missing <- required[!vapply(required, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) stop("Packages still unavailable: ", paste(missing, collapse = ", "))
cat("Shiny dependencies installed in", library_path, "\n")
write.csv(as.data.frame(installed.packages(lib.loc = library_path))[, c("Package", "Version")],
          file.path(library_path, "installed-versions.csv"), row.names = FALSE)
