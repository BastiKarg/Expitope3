source('R/plot_data.R')
local({
 root <- tempfile('references-'); dir.create(root); on.exit(unlink(root, recursive=TRUE))
 writeLines(c('id\tbrain\tliver','g1\t2\t3'),file.path(root,'PAX_v5.tsv'))
 ref <- resolve_reference(root,'PAX_v4','brain'); stopifnot(ref$name=='PAX_v5',grepl('fallback',ref$note))
 stopifnot(inherits(tryCatch(resolve_reference(root,'PAX_v4','plasma'),error=identity),'error'))
 writeLines(c('id\tbrain','g1\t1'),file.path(root,'PAX_v4.tsv'))
 stopifnot(resolve_reference(root,'PAX_v4','brain')$name=='PAX_v4')
 d <- as.data.frame(matrix(0,nrow=2,ncol=30)); names(d)[29:30]<-c('brain','liver')
 d[[1]]<-c('AAAA','BBBB');d[[2]]<-0;d[[4]]<-'strong';d[[28]]<-c('g1','g2');d$brain<-c(0,2);d$liver<-c(0,2)
 comparison<-tissue_comparison(d,d,'brain','liver');stopifnot(nrow(comparison)==2,all(comparison$Log2Ratio==0),all(is.finite(comparison$MeanLog2Expression)))
})
cat('PASS reference fallback, unsupported tissue rejection and constant-expression comparison\n')
app <- source('R/bootstrap.R', local=TRUE)$value
shiny::testServer(app$serverFuncSource(), {
 session$setInputs(toggle=FALSE,file_selection_server='publication_clinical_trials_test',subdir_selection_server='test_LLGPLLVLQA_EX_PAX_v4.tsv',tissue_select_server='brain',tissue_select_plot_server='brain', min_tpm_server=c(0,1000), subdir_selection_server_de1='test_LLGPLLVLQA_EX_PAX_v4.tsv',subdir_selection_server_de2='test_LLGPLLVLQA_EX_PAX_v4.tsv',tissue_select_df1_server='brain',tissue_select_df2_server='liver',icr_select_server='test_LLGPLLVLQA_ICR_PAX_v4.tsv',mlp_select_server='LLGPLLVLQA_A_02_01_epitope_search_scores_mlp.tsv',blosum_epitope='',blosum_radio='70',blosum_scale='no scale',x_axis='Presentation_score_flanks')
 for(id in c('distPlot_server_new','beeswarm_plot_gg_server','vulcano_plot_gg_server','blosum_server_plot2','icr_server_plot')) {
  stopifnot(nchar(output[[id]])>100);cat('PASS render',id,'\n')
 }
 archive <- output$download_figures
 entries <- utils::unzip(archive, list=TRUE)$Name
 stopifnot(sum(grepl("[.]html$",entries)) == 5L, any(grepl("SCORE_GUIDE.md",entries)))
 cat('PASS five-figure export with settings and score guide\n')
 session$setInputs(file_selection_server='wsl_smoke_20261027' ,mlp_select_server='Mutation_epitope_search_scores_mlp.tsv',blosum_scale='log2')
 stopifnot(nchar(output$blosum_server_plot2)>100,grepl('ALSYIFCLV',output$blosum_server_plot2,fixed=TRUE))
 cat('PASS custom-sequence result BLOSUM query and log2 plot\n')
 before_selection <- output$blosum_server_plot2
 session$setInputs(`plotly_selected-master` = '[{"key":"1","x":999,"y":999}]')
 stopifnot(identical(before_selection, output$blosum_server_plot2))
 export <- output$download_blos
 stopifnot(file.exists(export), file.info(export)$size > 0)
 folder <- tempfile(); dir.create(folder)
 utils::unzip(export, exdir=folder)
 strings <- readLines(file.path(folder, 'xl', 'worksheets', 'sheet1.xml'), warn=FALSE)
 stopifnot(any(grepl('ALSYIFCLV', strings, fixed=TRUE)))
 unlink(folder, recursive=TRUE)
 cat('PASS BLOSUM row-ID selection and export without plot rerender on log scale\n')

})
