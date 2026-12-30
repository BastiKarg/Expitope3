# Lightweight guidance; submission still uses the same worker queue format.
configure_ux <- function(input, output, session, config, HLAset) {
  session$userData$last_job <- reactiveVal(NULL)
  observe({
    invalidateLater(10000, session)
    folders <- list.dirs(config$results_dir, recursive = FALSE, full.names = TRUE)
    ids <- basename(folders[file.exists(file.path(folders, "job.json"))])
    selected <- isolate(session$userData$last_job())
    if (is.null(selected)) selected <- isolate(input$status_job)
    updateSelectInput(session, "status_job", choices = c("Select a tracked job" = "", stats::setNames(ids, ids)), selected = selected)
  })
  observeEvent(input$status_job, {
    if (nzchar(input$status_job)) session$userData$last_job(input$status_job)
  })
  current_job <- reactive({
    invalidateLater(2000, session)
    id <- session$userData$last_job()
    if (is.null(id)) return(NULL)
    path <- file.path(config$results_dir, id, "job.json")
    if (!file.exists(path)) return(NULL)
    tryCatch(jsonlite::read_json(path, simplifyVector = TRUE), error = function(e) NULL)
  })
  output$job_progress <- renderUI({
    state <- current_job()
    if (is.null(state)) return(helpText("Submit an analysis to track its status here."))
    elapsed <- job_elapsed_text(state$started_at, state$finished_at)
    tags$div(class = "well", role = "status", `aria-live` = "polite", strong(paste("Job:", state$status)),
      if (!is.null(elapsed)) p(paste("Elapsed:", elapsed)),
      p(state$job_id), if (!is.null(state$started_at)) p(paste("Started (UTC):", state$started_at)),
      if (!is.null(state$finished_at)) p(paste("Finished (UTC):", state$finished_at)),
      if (!is.null(state$error)) p(state$error),
      if (identical(state$status, "completed")) actionButton("open_job_results", "Open results"),
      if (identical(state$status, "failed")) actionButton("retry_job", "Restore inputs for retry"),
      helpText("A running state persists after an unexpected worker shutdown; consult worker.log before retrying."))
  })
  observeEvent(input$open_job_results, {
    req(identical(current_job()$status, "completed"))
    updateSelectInput(session, "file_selection_server", selected = session$userData$last_job())
    updateSelectInput(session, "file_selection", selected = session$userData$last_job())
    updateTabsetPanel(session, "main_tabs", selected = "Data Visualisation")
  })
  observeEvent(input$retry_job, {
    req(session$userData$last_job())
    manifest <- jsonlite::read_json(file.path(config$results_dir, session$userData$last_job(), "manifest.json"), simplifyVector = TRUE)
    params <- manifest$parameters
    req(params)
    updateTextInput(session, "input1", value = params$peptide)
    updateTextInput(session, "input4", value = manifest$project_label)
    updateTextAreaInput(session, "input6", value = params$custom)
    updateSelectizeInput(session, "hla2", selected = params$hla)
    updateRadioButtons(session, "radio_mismatches", selected = as.character(params$mismatches))
    updateRadioButtons(session, "kmer", selected = params$mode)
    updateSelectizeInput(session, "model", selected = c("atlas_iedb", "atlas", "iedb")[params$model])
    updateSelectizeInput(session, "input_pep", selected = c("epitope (default)", "constitutive proteasomal (gbm)",
      "immunoproteasomal (gbm)", "constitutive proteasomal (nn)", "immunoproteasomal (nn)")[params$cleavage])
  })
  observeEvent(input$load_example, {
    updateTextInput(session, "input1", value = "ALSYIFCLV")
    updateTextAreaInput(session, "input6", value = "MKTIIALSYIFCLVFADYKDDDDK")
    updateTextInput(session, "input4", value = paste0("example-", format(Sys.time(), "%Y%m%d-%H%M%S")))
    updateSelectizeInput(session, "hla2", selected = "HLA-A*02:01")
    updateRadioButtons(session, "radio_mismatches", selected = "0")
    updateRadioButtons(session, "kmer", selected = "normal_seq")
    updateSelectizeInput(session, "input_pep", selected = "epitope (default)")
    updateSelectizeInput(session, "model", selected = "atlas_iedb")
  })
  output$input_feedback <- renderUI({
    val <- function(id, default = "") {
      x <- input[[id]]
      if (is.null(x) || !length(x) || identical(x, "")) default else x
    }
    error <- tryCatch({
      validate_prediction_job(val("input1"), val("hla2"),
        as.numeric(val("radio_mismatches", "2")), val("input4", "default"),
        match(val("input_pep", "epitope (default)"), c("epitope (default)",
          "constitutive proteasomal (gbm)", "immunoproteasomal (gbm)",
          "constitutive proteasomal (nn)", "immunoproteasomal (nn)")),
        match(val("model", "atlas_iedb"), c("atlas_iedb", "atlas", "iedb")),
        val("kmer", "normal_seq"), val("input6"))
      NULL
    }, error = function(e) conditionMessage(e))
    tags$div(role = "status", `aria-live` = "polite",
      class = if (is.null(error)) "alert alert-success" else "alert alert-info",
      if (is.null(error)) "Inputs are valid. Submit when ready." else error)
  })
  output$results_overview <- renderUI({
    project <- input$file_selection_server
    if (is.null(project) || !nzchar(project)) return(helpText("Select a finished project to explore its results."))
    files <- list.files(file.path(config$results_dir, project), pattern = "scores_mlp[.]tsv$", full.names = TRUE)
    manifest_path <- file.path(config$results_dir, project, "manifest.json")
    provenance <- if (file.exists(manifest_path)) {
      record <- jsonlite::read_json(manifest_path, simplifyVector = TRUE)
      paste("Project:", record$project_label, "Input peptide:", record$parameters$peptide,
            "HLA:", record$parameters$hla, "Worker revision:", record$worker_revision)
    } else "Historical result: original run settings and software versions were not recorded."
    if (!length(files)) return(tags$div(class = "well", strong(project),
      p("No score summary is available for this project. Choose an available expression file below.")))
    counts <- lapply(files, function(path) {
      header <- names(data.table::fread(path, nrows = 0))
      cols <- intersect(c("Epitope", "HLA"), header)
      if (!length(cols)) return(NULL)
      data.table::fread(path, select = cols)
    })
    counts <- data.table::rbindlist(counts, fill = TRUE)
    tags$div(class = "well", h4(paste("Results:", project)),
      p(provenance),
      p(paste(nrow(counts), "score rows across", length(files), "score file(s).")),
      if ("HLA" %in% names(counts)) p(paste("HLA:", paste(unique(counts$HLA), collapse = ", "))),
      p("Start with tissue expression below, then compare tissues or inspect binding and BLOSUM scores."))
  })
  output$expression_selection_hint <- renderText({
    tissues <- input$tcga_tissues
    if (!length(tissues)) return("Select at least one tissue to begin; you can search by tissue name or TCGA code.")
    bodies <- tissue_groups$body[match(tissues, tissue_groups$tissue)]
    labels <- ifelse(is.na(bodies), tissues, paste0(tissues, " (", bodies, ")"))
    paste("Selected cohorts:", paste(labels, collapse = "; "))
  })
}


selection_controls <- function(prefix, selection, plot_id, input, output, session) {
  output[[paste0(prefix, "_count")]] <- renderText({
    paste(nrow(selection$table()), "rows selected. Use the lasso or click points.")
  })
  observeEvent(input[[paste0(prefix, "_clear")]], {
    selection$clear()
    plotly::plotlyProxyInvoke(plotly::plotlyProxy(plot_id, session), "restyle", list(selectedpoints = NULL))
  })
  output[[paste0(prefix, "_download")]] <- downloadHandler(
    filename = function() paste0("Expitope3-", prefix, "-selection.csv"),
    content = function(file) write.csv(selection$table(), file, row.names = FALSE, na = ""))
}
