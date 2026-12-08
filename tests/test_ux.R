app <- source("R/bootstrap.R", local = TRUE)$value
queued_before <- list.files(config$queue_dir, full.names = TRUE)
shiny::testServer(app$serverFuncSource(), {
  session$setInputs(toggle = FALSE, input1 = "BAD!", hla2 = "HLA-A*02:01")
  stopifnot(grepl("standard amino acids", output$input_feedback$html, fixed = TRUE))
  session$setInputs(input1 = "ALSYIFCLV", hla2 = "")
  stopifnot(grepl("Select one HLA", output$input_feedback$html, fixed = TRUE))
  session$setInputs(hla2 = "HLA-A*02:01", input6 = "MKTIIALSYIFCLVFADYKDDDDK",
                    input4 = "ux-test", radio_mismatches = "0", kmer = "normal_seq")
  stopifnot(grepl("Inputs are valid", output$input_feedback$html, fixed = TRUE))
  session$setInputs(load_example = 1)
  stopifnot(identical(queued_before, list.files(config$queue_dir, full.names = TRUE)))
  session$setInputs(tcga_tissues = character())
  stopifnot(grepl("Select at least one tissue", output$expression_selection_hint, fixed = TRUE))
  session$setInputs(file_selection_server = "wsl_smoke_20261027")
  stopifnot(grepl("score rows", output$results_overview$html, fixed = TRUE))
})
cat("PASS: live validation, non-submitting example, tissue guidance and real-result overview\n")
