# Session-scoped cache: invalidate on file size/mtime; keep at most four tables.
result_table_reader <- function() {
  cache <- new.env(parent = emptyenv())
  function(path) {
    info <- file.info(path)
    if (is.na(info$size)) stop("Result file is unavailable: ", basename(path))
    key <- paste(normalizePath(path), info$size, as.numeric(info$mtime))
    if (!exists(key, cache, inherits = FALSE)) {
      if (length(ls(cache)) >= 4) rm(list = ls(cache)[1], envir = cache)
      assign(key, data.table::fread(path, data.table = FALSE, check.names = TRUE), cache)
    }
    get(key, cache, inherits = FALSE)
  }
}

resolve_reference <- function(root, name, tissue) {
  candidates <- name
  if (identical(tolower(name), "pax_v4")) candidates <- c(name, "PAX_v5")
  for (candidate in candidates) {
    path <- file.path(root, paste0(candidate, ".tsv"))
    if (!file.exists(path) || file.info(path)$size == 0) next
    headers <- names(data.table::fread(path, nrows = 0))
    column <- match(tissue, make.names(headers, unique = TRUE))
    if (is.na(column) || column == 1) next
    return(list(path = path, column = column, name = candidate,
      note = if (candidate == name) paste("Reference:", name) else
        paste("Reference fallback:", name, "unavailable for this tissue; using", candidate,
          ". Historical result scores are unchanged. Reference distributions differ between versions.")))
  }
  stop("No compatible reference database contains tissue '", tissue,
       "'. Install the matching database or choose a shared tissue; tissue names are not guessed.")
}

tissue_comparison <- function(first, second, tissue1, tissue2) {
  narrow <- function(df, tissue, value) {
    x <- unique(df[, c(1, 2, 4, 28, match(tissue, names(df))), drop = FALSE])
    names(x) <- c("Epitope", "Mismatch", "Bind", "Gene", value)
    x
  }
  data <- merge(narrow(first, tissue1, "Expression1"), narrow(second, tissue2, "Expression2"),
                by = c("Epitope", "Mismatch", "Bind", "Gene"))
  data <- data[is.finite(data$Expression1) & is.finite(data$Expression2) &
                 data$Expression1 >= 0 & data$Expression2 >= 0, ]
  data$Log2Ratio <- log2(data$Expression1 + 1) - log2(data$Expression2 + 1)
  data$MeanLog2Expression <- (log2(data$Expression1 + 1) + log2(data$Expression2 + 1))/2
  data
}

# pwalign accepts one query against a set; avoid per-peptide R/S4 dispatch.
peptide_alignment_scores <- function(query, peptides, matrix) {
  unique_peptides <- unique(peptides)
  if (!length(unique_peptides)) return(numeric())
  scores <- pwalign::pairwiseAlignment(Biostrings::AAStringSet(rep(query, length(unique_peptides))),
    Biostrings::AAStringSet(unique_peptides), substitutionMatrix = matrix,
    gapOpening = -2, gapExtension = -8, scoreOnly = TRUE)
  as.numeric(scores)[match(peptides, unique_peptides)]
}
