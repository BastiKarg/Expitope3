.libPaths(c('.r-library', .libPaths()))
source('R/plot_data.R')
m <- as.matrix(data.table::fread('blosum/BLOSUM70.tsv'), rownames=1)
d <- data.table::fread('results/publication_clinical_trials_test/LLGPLLVLQA_A_02_01_epitope_search_scores_mlp.tsv')[[1]]
p <- unique(d)
old <- system.time(reference <- vapply(p, function(x) as.numeric(pwalign::pairwiseAlignment('LLGPLLVLQA', x, substitutionMatrix=m, gapOpening=-2, gapExtension=-8, scoreOnly=TRUE)), numeric(1)))['elapsed']
new <- system.time(actual <- peptide_alignment_scores('LLGPLLVLQA', d, m))['elapsed']
stopifnot(identical(unname(reference[match(d,p)]), actual))
cat('PASS identical scores;',length(d),'rows;',length(p),'unique peptides; old seconds',old,'batched seconds',new,'\n')
